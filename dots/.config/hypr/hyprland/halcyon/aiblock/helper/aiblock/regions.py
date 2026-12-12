"""Find photo/illustration-like rectangles inside a screenshot of a window."""
import cv2
import numpy as np


def _flatness(patch: np.ndarray) -> float:
    q = (patch[::2, ::2] // 8).reshape(-1, 3).astype(np.int32)
    keys = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
    _, counts = np.unique(keys, return_counts=True)
    return counts.max() / keys.size, len(counts)


def propose(rgb: np.ndarray, min_size: int = 96, max_regions: int = 12, covered=None):
    """Return [(x, y, w, h)] in rgb's pixel space, largest first.

    Image-like = large connected area of local texture that is not dominated by one
    colour (that rules out text blocks and flat UI).  `covered` is a list of boxes to ignore.
    """
    H, W = rgb.shape[:2]
    if H < min_size or W < min_size:
        return []
    s = 0.5 if max(H, W) > 1400 else 1.0
    small = cv2.resize(rgb, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA) if s != 1.0 else rgb
    g = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY).astype(np.float32)
    mu = cv2.blur(g, (7, 7))
    sd = np.sqrt(np.maximum(cv2.blur(g * g, (7, 7)) - mu * mu, 0))
    mask = (sd > 6).astype(np.uint8)
    if covered:
        for (x, y, w, h) in covered:
            mask[int(y * s):int((y + h) * s), int(x * s):int((x + w) * s)] = 0
    k = max(3, int(11 * s))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        x, y, w, h = int(x / s), int(y / s), int(w / s), int(h / s)
        if w < min_size or h < min_size:
            continue
        if w / h > 6 or h / w > 6:          # thin bars, scroll areas
            continue
        if area / s / s < 0.55 * w * h:     # sparse texture (text paragraphs)
            continue
        if w * h > 0.98 * W * H and W * H > 4 * min_size * min_size:
            pass  # whole window is textured (image viewer / video): still a candidate
        patch = rgb[y:y + h, x:x + w]
        top, ncol = _flatness(patch)
        if top > 0.45 or ncol < 48:          # mostly one colour => UI/text, not an image
            continue
        out.append((x, y, w, h))
    out.sort(key=lambda b: b[2] * b[3], reverse=True)
    return out[:max_regions]


def iou(a, b) -> float:
    ax1, ay1, ax2, ay2 = a[0], a[1], a[0] + a[2], a[1] + a[3]
    bx1, by1, bx2, by2 = b[0], b[1], b[0] + b[2], b[1] + b[3]
    iw, ih = max(0, min(ax2, bx2) - max(ax1, bx1)), max(0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    u = a[2] * a[3] + b[2] * b[3] - inter
    return inter / u if u else 0.0


def contains_point(b, px, py) -> bool:
    return b[0] <= px <= b[0] + b[2] and b[1] <= py <= b[1] + b[3]
