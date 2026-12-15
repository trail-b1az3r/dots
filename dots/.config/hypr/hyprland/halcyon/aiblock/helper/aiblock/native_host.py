"""Firefox native-messaging host. Protocol: 4-byte native-endian length + UTF-8 JSON, both ways.
stdout carries only protocol frames; logs go to $AIBLOCK_HOME/native-host.log."""
import base64
import io
import json
import logging
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from . import __version__
from .color import edge_color_of_image, surround_color
from .config import DATA_DIR, DEFAULT_NSFW
from .detect import Models

MAX_OUT = 1024 * 1024 - 1024   # Firefox drops host->extension messages over 1 MB
log = logging.getLogger("aiblock-host")


def read_msg(stream):
    hdr = stream.read(4)
    if len(hdr) < 4:
        return None
    (n,) = struct.unpack("@I", hdr)
    return json.loads(stream.read(n).decode("utf-8"))


def write_msg(stream, obj):
    data = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    stream.write(struct.pack("@I", len(data)) + data)
    stream.flush()


def decode_image(b64: str) -> Image.Image:
    im = Image.open(io.BytesIO(base64.b64decode(b64)))
    im.seek(0)                       # first frame of GIF/WebP animations
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    return im.convert("RGB")


def censor(im: Image.Image, boxes, pad: int = 4) -> str:
    """Fill each box with the colour that surrounds it inside the image; return a JPEG data URL under MAX_OUT."""
    arr = np.asarray(im)
    out = im.copy()
    d = ImageDraw.Draw(out)
    for (x, y, w, h) in boxes:
        c = surround_color(arr, x - pad, y - pad, w + 2 * pad, h + 2 * pad)
        d.rectangle((x - pad, y - pad, x + w + pad, y + h + pad), fill=c)
    side = 1600
    while True:
        o = out.copy()
        o.thumbnail((side, side))
        buf = io.BytesIO()
        o.save(buf, "JPEG", quality=85)
        url = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        if len(url) < MAX_OUT - 4096 or side <= 200:
            return url
        side = int(side * 0.7)


class Host:
    def __init__(self):
        self.models = None

    def get_models(self, ai_model):
        if self.models is None or self.models.ai_model_id != ai_model:
            self.models = Models(ai_model, os.environ.get("AIBLOCK_DEVICE", "auto"))
        return self.models

    def handle(self, msg):
        op = msg.get("op")
        mid = msg.get("id")
        if op == "ping":
            return {"id": mid, "ok": True, "version": __version__, "loaded": self.models is not None}
        if op == "warmup":
            self.get_models(msg.get("ai_model") or "Ateeqq/ai-vs-human-image-detector").warmup()
            return {"id": mid, "ok": True}
        if op != "scan":
            return {"id": mid, "ok": False, "error": f"unknown op {op}"}

        m = self.get_models(msg.get("ai_model") or "Ateeqq/ai-vs-human-image-detector")
        im = decode_image(msg["data"])
        W, H = im.size
        res = {"id": mid, "ok": True, "width": W, "height": H, "ai": None, "nsfw": [], "edge": edge_color_of_image(np.asarray(im))}
        if msg.get("want_ai", True):
            res["ai"] = m.ai_scores([im])[0]
        if msg.get("want_nsfw", True):
            classes = {c.strip().upper() for c in (msg.get("nsfw_classes") or DEFAULT_NSFW).split(",") if c.strip()}
            boxes = m.nsfw_boxes(im, classes, float(msg.get("nsfw_threshold", 0.45)))
            res["nsfw"] = [{"x": x / W, "y": y / H, "w": w / W, "h": h / H, "label": l, "score": s} for x, y, w, h, l, s in boxes]
            if boxes and msg.get("want_censored", True):
                res["censored"] = censor(im, [b[:4] for b in boxes])
        return res


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    logging.basicConfig(filename=os.path.join(DATA_DIR, "native-host.log"), level=os.environ.get("AIBLOCK_LOG", "INFO"),
                        format="%(asctime)s %(levelname)s %(message)s")
    sys.stdout = sys.stderr  # anything that prints must never corrupt the protocol stream
    inp, out = sys.stdin.buffer, sys.__stdout__.buffer
    host = Host()
    while True:
        try:
            msg = read_msg(inp)
        except Exception as e:
            log.error("bad frame: %s", e)
            return 1
        if msg is None:
            return 0
        try:
            reply = host.handle(msg)
        except Exception as e:
            log.exception("request failed")
            reply = {"id": msg.get("id"), "ok": False, "error": str(e)[:500]}
        write_msg(out, reply)


if __name__ == "__main__":
    sys.exit(main())
