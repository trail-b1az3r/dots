import numpy as np


def hex_color(rgb) -> str:
    r, g, b = (int(max(0, min(255, round(float(v))))) for v in rgb[:3])
    return f"#{r:02x}{g:02x}{b:02x}"


def parse_hex(s: str):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def ring(img: np.ndarray, x: int, y: int, w: int, h: int, gap: int = 2, width: int = 6) -> np.ndarray:
    """Pixels in a band `width` px wide, `gap` px outside the box. Returns (N,3) uint8 (may be empty)."""
    H, W = img.shape[:2]
    x0, y0, x1, y1 = x - gap - width, y - gap - width, x + w + gap + width, y + h + gap + width
    parts = []
    def take(a0, b0, a1, b1):
        a0, b0, a1, b1 = max(0, a0), max(0, b0), min(W, a1), min(H, b1)
        if a1 > a0 and b1 > b0:
            parts.append(img[b0:b1, a0:a1, :3].reshape(-1, 3))
    take(x0, y0, x1, y - gap)            # top
    take(x0, y + h + gap, x1, y1)        # bottom
    take(x0, y - gap, x - gap, y + h + gap)       # left
    take(x + w + gap, y - gap, x1, y + h + gap)   # right
    return np.concatenate(parts) if parts else np.zeros((0, 3), np.uint8)


def surround_color(img: np.ndarray, x: int, y: int, w: int, h: int, fallback="#1e1e2e") -> str:
    """Dominant colour of the area around a box: the most common coarse colour bin, refined by the median."""
    px = ring(img, x, y, w, h)
    if len(px) == 0:
        # box touches every edge: use the box's own border
        px = ring(img, x + 8, y + 8, max(1, w - 16), max(1, h - 16), gap=-8, width=8)
    if len(px) == 0:
        return fallback
    q = (px // 16).astype(np.int32)
    keys = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    top = vals[counts.argmax()]
    sel = px[keys == top]
    return hex_color(np.median(sel, axis=0))


def ring_signature(img: np.ndarray, x: int, y: int, w: int, h: int) -> np.ndarray:
    """Small fixed-size vector describing the surroundings, used to notice scrolling/content change."""
    px = ring(img, x, y, w, h, gap=3, width=4).astype(np.float32)
    if len(px) == 0:
        return np.zeros(48, np.float32)
    idx = np.linspace(0, len(px) - 1, 16).astype(int)
    return px[idx].reshape(-1)


def edge_color_of_image(img: np.ndarray) -> str:
    """Colour of an image's own outer border (used by the browser path)."""
    h, w = img.shape[:2]
    b = max(1, min(h, w) // 40)
    px = np.concatenate([img[:b].reshape(-1, 3), img[-b:].reshape(-1, 3), img[:, :b].reshape(-1, 3), img[:, -b:].reshape(-1, 3)])
    q = (px // 16).astype(np.int32)
    keys = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    return hex_color(np.median(px[keys == vals[counts.argmax()]], axis=0))
