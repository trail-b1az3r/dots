"""Pure screen analysis, independent of Hyprland so it can be tested offline."""
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from . import regions
from .color import surround_color, ring_signature, parse_hex, hex_color
from .config import Config


@dataclass
class Win:
    addr: str        # "0x..." as printed by hyprctl
    x: int           # in image pixels (already minus layout origin)
    y: int
    w: int
    h: int
    wclass: str = ""
    title: str = ""


@dataclass
class Cover:
    addr: str
    rx: int          # relative to window top-left
    ry: int
    w: int
    h: int
    color: str
    kind: str        # "ai" | "nsfw"
    score: float
    win_size: tuple = (0, 0)
    sig: np.ndarray = field(default=None, repr=False)

    def abs_box(self, win: Win):
        return (win.x + self.rx, win.y + self.ry, self.w, self.h)


def pick_color(img, box, cfg: Config) -> str:
    if cfg.color_mode == "fixed":
        return cfg.fixed_color
    return surround_color(img, *box, fallback=cfg.fixed_color)


def scan_window(img: np.ndarray, win: Win, cfg: Config, models, covered_abs=()):
    """Return new Covers for one window. `covered_abs`: boxes already covered (image coords)."""
    H, W = img.shape[:2]
    x0, y0 = max(0, win.x), max(0, win.y)
    x1, y1 = min(W, win.x + win.w), min(H, win.y + win.h)
    if x1 - x0 < 32 or y1 - y0 < 32:
        return []
    crop = img[y0:y1, x0:x1]
    covered_local = [(bx - x0, by - y0, bw, bh) for bx, by, bw, bh in covered_abs]
    props = regions.propose(crop, cfg.min_region, covered=covered_local)
    found = []  # (local box, kind, score)

    if cfg.block_nsfw:
        pil = Image.fromarray(crop)
        for (bx, by, bw, bh, label, score) in models.nsfw_boxes(pil, cfg.nsfw_set(), cfg.nsfw_threshold):
            box = (bx, by, bw, bh)
            if cfg.nsfw_mode == "image":
                cx, cy = bx + bw / 2, by + bh / 2
                owner = next((p for p in props if regions.contains_point(p, cx, cy)), None)
                box = owner or box
            found.append((box, "nsfw", score))

    if cfg.block_ai and props:
        crops = [Image.fromarray(crop[py:py + ph, px:px + pw]) for (px, py, pw, ph) in props]
        for p, s in zip(props, models.ai_scores(crops)):
            if s >= cfg.ai_threshold:
                found.append((p, "ai", s))

    # drop duplicates / boxes already covered
    kept = []
    for box, kind, score in sorted(found, key=lambda f: f[1] != "nsfw"):
        if any(regions.iou(box, k[0]) > 0.5 for k in kept):
            continue
        if any(regions.iou(box, c) > 0.5 for c in covered_local):
            continue
        kept.append((box, kind, score))

    out = []
    for (bx, by, bw, bh), kind, score in kept:
        ab = (x0 + bx, y0 + by, bw, bh)
        out.append(Cover(win.addr, ab[0] - win.x, ab[1] - win.y, bw, bh, pick_color(img, ab, cfg), kind, score,
                         (win.w, win.h), ring_signature(img, *ab)))
    return out


def is_stale(img: np.ndarray, cover: Cover, win: Win, tol: float = 14.0) -> bool:
    """A cover goes stale when its window was resized or the pixels just around it changed (scroll)."""
    if (win.w, win.h) != cover.win_size:
        return True
    sig = ring_signature(img, *cover.abs_box(win))
    if cover.sig is None or sig.shape != cover.sig.shape:
        return True
    return float(np.abs(sig - cover.sig).mean()) > tol
