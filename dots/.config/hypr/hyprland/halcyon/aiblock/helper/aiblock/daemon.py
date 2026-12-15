"""Hyprland side: capture the screen, detect, and hand covers to the aiblock plugin."""
import logging
import os
import signal
import sys
import time

from . import hypr
from .config import Config
from .detect import Models
from .scan import Win, Cover, scan_window, is_stale

log = logging.getLogger("aiblock")
PIDFILE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "aiblock.pid")
REVALIDATE_EVERY = 8   # cycles: force a clean re-check of every cover now and then


def windows(cfg: Config, origin):
    ws = hypr.visible_workspaces()
    out = []
    for c in hypr.j("clients"):
        if not c.get("mapped", True) or c.get("hidden"):
            continue
        if c.get("workspace", {}).get("id") not in ws:
            continue
        if cfg.excluded(c.get("class", "") + " " + c.get("initialClass", ""), c.get("title", "")):
            continue
        (x, y), (w, h) = c["at"], c["size"]
        out.append(Win(c["address"], x - origin[0], y - origin[1], w, h, c.get("class", ""), c.get("title", "")))
    return out


def push(covers):
    hypr.set_covers([(c.addr, c.rx, c.ry, c.w, c.h, c.color) for c in covers])


def main():
    logging.basicConfig(level=os.environ.get("AIBLOCK_LOG", "INFO"), format="%(asctime)s aiblock %(levelname)s %(message)s")
    with open(PIDFILE, "w") as f:
        f.write(str(os.getpid()))
    stop = False

    def _term(*_):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGTERM, _term)
    signal.signal(signal.SIGINT, _term)

    models = None
    covers: list[Cover] = []
    misses = 0
    cycle = 0
    while not stop:
        raw = hypr.plugin_config()
        if raw is None:
            misses += 1
            if misses > 5:
                log.info("plugin not answering, exiting")
                break
            time.sleep(1)
            continue
        misses = 0
        cfg = Config.from_dict(raw)
        if not cfg.enabled or not (cfg.block_ai or cfg.block_nsfw):
            if covers:
                covers = []
                push(covers)
            time.sleep(cfg.interval_ms / 1000)
            continue
        if models is None or models.ai_model_id != cfg.ai_model or models.device_pref != cfg.device:
            models = Models(cfg.ai_model, cfg.device)
            log.info("loading models (%s, device=%s)", cfg.ai_model, cfg.device)
            models.warmup(cfg.block_ai, cfg.block_nsfw)

        t0 = time.monotonic()
        try:
            img, origin = hypr.capture()
            wins = {w.addr: w for w in windows(cfg, origin)}
            cycle += 1
            good, stale = [], []
            for c in covers:
                w = wins.get(c.addr)
                if w is None:
                    continue  # window gone, hidden or now excluded: drop its covers
                (stale if (cycle % REVALIDATE_EVERY == 0 or is_stale(img, c, w)) else good).append(c)

            if stale:
                # Briefly lift only the stale covers, grab a clean frame, then put them straight back
                # while we re-check; the user sees those regions for ~1-2 frames at most.
                push(good)
                time.sleep(0.035)
                img, origin = hypr.capture()
                push(good + stale)

            new = []
            for w in wins.values():
                taken = [c.abs_box(w) for c in good if c.addr == w.addr]
                new += scan_window(img, w, cfg, models, taken)
            covers = good + new
            push(covers)
            log.debug("cycle %d: %d windows, %d covers (%d new, %d rechecked) in %.0f ms",
                      cycle, len(wins), len(covers), len(new), len(stale), (time.monotonic() - t0) * 1000)
        except Exception as e:  # keep running through transient IPC/capture errors
            log.warning("cycle failed: %s", e)
            time.sleep(1)
        time.sleep(max(0.05, cfg.interval_ms / 1000 - (time.monotonic() - t0)))

    try:
        hypr.request("aiblock clear")
    except OSError:
        pass
    try:
        os.unlink(PIDFILE)
    except OSError:
        pass


if __name__ == "__main__":
    sys.exit(main())
