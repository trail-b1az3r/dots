"""aiblock's picture finder (regions.propose) on made-up screenshots: a grid of pictures on a web page."""
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dots/.config/hypr/hyprland/halcyon/aiblock/helper"))
from aiblock import regions  # noqa: E402


def photo(w, h, seed):
    """Busy texture, like a photo."""
    rng = np.random.default_rng(seed)
    base = rng.integers(0, 256, (h // 8 + 1, w // 8 + 1, 3)).astype(np.float32)
    big = np.kron(base, np.ones((8, 8, 1)))[:h, :w]
    return (big * 0.7 + rng.integers(0, 77, (h, w, 3))).clip(0, 255).astype(np.uint8)


def airbrushed(w, h, a):
    """Smooth gradients with almost no local texture, like much AI-made art."""
    yy, xx = np.mgrid[0:h, 0:w]
    return np.stack([128 + 100 * np.sin(xx / 60 + a), 128 + 100 * np.cos(yy / 70 + a),
                     180 - xx / 8 + 20 * np.sin((xx + yy) / 90)], -1).clip(0, 255).astype(np.uint8)


def page(bg, fg, gap, card=None):
    img = np.empty((1305, 2530, 3), np.uint8)
    img[:] = bg
    for row in range(60):  # lines of "text": short dark strokes
        y = 30 + row * 20
        for x in range(40, 700, 9):
            img[y:y + 9, x:x + 2] = fg
            img[y + 4, x:x + 6] = fg
    if card is not None:
        img[20:960, 760:2520] = card
    boxes = []
    pictures = [photo(380, 300, i) for i in range(4)] + [airbrushed(380, 380, a) for a in range(4)]
    for j, pic in enumerate(pictures):
        h, w = pic.shape[:2]
        x, y = 800 + (j % 4) * (380 + gap), 40 + (j // 4) * (420 + gap)
        img[y:y + h, x:x + w] = pic
        boxes.append((x, y, w, h))
    return img, boxes


@pytest.mark.parametrize("bg, fg, gap, card", [
    ((255, 255, 255), (30, 30, 30), 10, None),
    ((255, 255, 255), (30, 30, 30), 4, None),
    ((24, 24, 32), (220, 220, 220), 12, None),
    ((255, 255, 255), (30, 30, 30), 12, (236, 239, 244)),
], ids=["light page", "4px gutters", "dark page", "pictures on a card"])
def test_each_picture_of_a_grid_is_found_on_its_own(bg, fg, gap, card):
    img, boxes = page(bg, fg, gap, card)
    found = regions.propose(img, 96)
    for box in boxes:
        assert any(regions.iou(box, f) > 0.8 for f in found), (box, found)
    assert len(found) == len(boxes)


def test_text_and_buttons_are_not_pictures():
    img, _ = page((255, 255, 255), (30, 30, 30), 10)
    img = img[:, :760].copy()
    img[1200:1260, 40:300] = (60, 120, 220)  # a flat button
    assert regions.propose(img, 96) == []


def test_a_window_that_is_all_picture_is_one_region():
    assert regions.propose(photo(900, 900, 7), 96) == [(0, 0, 900, 900)]


def test_covered_pictures_are_left_out():
    img, boxes = page((255, 255, 255), (30, 30, 30), 10)
    found = regions.propose(img, 96, covered=boxes[:4])
    assert len(found) == 4
    for box in boxes[4:]:
        assert any(regions.iou(box, f) > 0.8 for f in found)
