"""Model wrappers. Both models load lazily and are kept in memory."""
import hashlib
import os
import threading
from collections import OrderedDict

import numpy as np
from PIL import Image

from .config import CACHE_DIR

AI_LABELS = {"ai", "artificial", "fake", "generated", "synthetic", "ai_generated", "ai-generated", "aigenerated", "ai generated"}


class _LRU(OrderedDict):
    def __init__(self, n=2048):
        super().__init__()
        self.n = n

    def get2(self, k):
        if k in self:
            self.move_to_end(k)
            return self[k]
        return None

    def put(self, k, v):
        self[k] = v
        self.move_to_end(k)
        while len(self) > self.n:
            self.popitem(last=False)


def image_key(img: Image.Image) -> str:
    """Perceptual-ish key: 16x16 grey thumbnail, quantised. Stable across tiny re-renders."""
    t = np.asarray(img.convert("L").resize((16, 16), Image.BILINEAR), dtype=np.uint8) // 16
    return hashlib.blake2b(t.tobytes() + bytes(str(img.size), "ascii"), digest_size=12).hexdigest()


class Models:
    def __init__(self, ai_model: str = "Ateeqq/ai-vs-human-image-detector", device: str = "auto"):
        self.ai_model_id = ai_model
        self.device_pref = device
        self._nude = None
        self._ai = None
        self._lock = threading.Lock()
        self._ai_cache = _LRU()
        self._nude_cache = _LRU(512)

    # ---------------- NudeNet ----------------
    def nude(self):
        if self._nude is None:
            from nudenet import NudeDetector
            self._nude = NudeDetector()
        return self._nude

    def nsfw_boxes(self, img: Image.Image, classes: set, threshold: float):
        """[(x, y, w, h, label, score)] in img pixels."""
        key = image_key(img)
        res = self._nude_cache.get2(key)
        if res is None:
            arr = np.ascontiguousarray(np.asarray(img.convert("RGB"))[:, :, ::-1])  # NudeNet/cv2 expects BGR
            with self._lock:
                res = self.nude().detect(arr)
            self._nude_cache.put(key, res)
        out = []
        for d in res:
            if d.get("class", "").upper() in classes and d.get("score", 0) >= threshold:
                x, y, w, h = (int(v) for v in d["box"])
                out.append((x, y, w, h, d["class"], float(d["score"])))
        return out

    # ---------------- AI-image classifier ----------------
    def _device(self):
        import torch
        if self.device_pref == "cpu":
            return "cpu"
        if self.device_pref in ("cuda", "auto") and torch.cuda.is_available():
            try:
                torch.zeros(1, device="cuda").sum().item()  # fails fast on unsupported GPUs
                return "cuda"
            except Exception:
                pass
        return "cpu"

    def ai(self):
        if self._ai is None:
            import torch
            from transformers import AutoImageProcessor, AutoModelForImageClassification
            proc = AutoImageProcessor.from_pretrained(self.ai_model_id, cache_dir=CACHE_DIR)
            model = AutoModelForImageClassification.from_pretrained(self.ai_model_id, cache_dir=CACHE_DIR)
            dev = self._device()
            model = model.to(dev).eval()
            labels = {int(i): str(l).strip().lower() for i, l in model.config.id2label.items()}
            ai_idx = [i for i, l in labels.items() if l in AI_LABELS or l.startswith("ai")]
            if not ai_idx:
                raise RuntimeError(f"can't tell which label means AI in {labels}; pick another ai_model")
            torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
            self._ai = (proc, model, dev, ai_idx)
        return self._ai

    def ai_scores(self, imgs):
        """Probability that each PIL image is AI-generated."""
        out = [None] * len(imgs)
        todo = []
        for i, im in enumerate(imgs):
            k = image_key(im)
            v = self._ai_cache.get2(k)
            if v is None:
                todo.append((i, k))
            else:
                out[i] = v
        if todo:
            import torch
            with self._lock:
                proc, model, dev, ai_idx = self.ai()
                batch = [imgs[i].convert("RGB") for i, _ in todo]
                inputs = proc(images=batch, return_tensors="pt").to(dev)
                with torch.inference_mode():
                    probs = model(**inputs).logits.float().softmax(-1).cpu().numpy()
            for (i, k), p in zip(todo, probs):
                v = float(p[ai_idx].sum())
                self._ai_cache.put(k, v)
                out[i] = v
        return out

    def warmup(self, ai=True, nsfw=True):
        blank = Image.new("RGB", (64, 64), (128, 128, 128))
        if nsfw:
            self.nude()
            self.nsfw_boxes(blank, set(), 1.0)
        if ai:
            self.ai_scores([blank])
