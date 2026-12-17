"""Find picture-like rectangles inside a screenshot of a window."""
import cv2
import numpy as np


def _flatness(patch: np.ndarray) -> float:
    q = (patch[::2, ::2] // 8).reshape(-1, 3).astype(np.int32)
    keys = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
    _, counts = np.unique(keys, return_counts=True)
    return counts.max() / keys.size, len(counts)


def _mode_color(rgb: np.ndarray) -> np.ndarray:
    """The most common colour (to 3 bits a channel), as RGB: a page's or a panel's background."""
    q = (rgb[::2, ::2] // 8).reshape(-1, 3).astype(np.int32)
    keys = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    k = int(vals[counts.argmax()])
    return np.array([(k >> 10) * 8 + 4, ((k >> 5) & 31) * 8 + 4, (k & 31) * 8 + 4], np.int16)


def _solid(small: np.ndarray, bg: np.ndarray, tol: int = 24) -> np.ndarray:
    """1 where a pixel is off the background and so is nearly all of its neighbourhood.

    A picture is a solid block of such pixels whatever its texture, smooth (airbrushed, AI-made) or busy (photos),
    while text and line art only dot the background.  A pixel on the background is 0, so the gutter between
    two pictures of a grid splits them.
    """
    off = (np.abs(small.astype(np.int16) - bg).max(axis=2) > tol).astype(np.float32)
    dense = cv2.blur(off, (7, 7))
    return ((off > 0) & (dense > 0.8)).astype(np.uint8)


def _boxes(small: np.ndarray, bg: np.ndarray, s: float, ox: int, oy: int, min_size: int, rgb: np.ndarray,
           depth: int, out: list) -> None:
    mask = _solid(small, bg)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    for i in range(1, n):
        x, y, w, h, area = (int(v) for v in stats[i])
        X, Y, W, H = ox + int(x / s), oy + int(y / s), int(w / s), int(h / s)
        if W < min_size or H < min_size:
            continue
        if W / H > 6 or H / W > 6:           # bars and rules
            continue
        if area < 0.5 * w * h:               # a frame or an outline, not a filled block
            continue
        top, ncol = _flatness(rgb[Y:Y + H, X:X + W])
        if top > 0.45 or ncol < 48:
            # One colour fills most of it: a card, a panel or a dark page section.  Pictures may sit inside it, on
            # its colour, so look again inside with that colour as the background (once: panels in panels are rare).
            if depth == 0:
                sub = small[y:y + h, x:x + w]
                _boxes(sub, _mode_color(sub), s, X, Y, min_size, rgb, 1, out)
            continue
        out.append((X, Y, W, H))


def propose(rgb: np.ndarray, min_size: int = 96, max_regions: int = 12, covered=None):
    """Return [(x, y, w, h)] in rgb's pixel space, largest first.

    Image-like = a solid rectangle-ish block off the background colour, with many colours in it (that rules out text,
    flat buttons and panels).  `covered` is a list of boxes to ignore.
    """
    H, W = rgb.shape[:2]
    if H < min_size or W < min_size:
        return []
    s = 0.5 if max(H, W) > 1400 else 1.0
    small = cv2.resize(rgb, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA) if s != 1.0 else rgb.copy()
    bg = _mode_color(rgb)
    if covered:
        # A cover is one flat colour: paint it as background so it is neither found again nor joins its neighbours.
        for (x, y, w, h) in covered:
            small[max(0, int(y * s)):int((y + h) * s), max(0, int(x * s)):int((x + w) * s)] = bg.astype(np.uint8)
    out: list = []
    _boxes(small, bg, s, 0, 0, min_size, rgb, 0, out)
    if not out:
        top, ncol = _flatness(rgb)
        if top < 0.2 and ncol >= 256:
            # No background to speak of: the window is the picture (an image viewer, a video, a full-window canvas).
            out.append((0, 0, W, H))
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
