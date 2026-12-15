"""Tiny Hyprland IPC client (talks to .socket.sock directly, no hyprctl subprocess)."""
import json
import os
import socket
import subprocess

import numpy as np
from PIL import Image
import io


def socket_path() -> str:
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not sig:
        raise RuntimeError("HYPRLAND_INSTANCE_SIGNATURE not set (not running under Hyprland?)")
    rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    return os.path.join(rt, "hypr", sig, ".socket.sock")


def request(cmd: str, timeout: float = 3.0) -> str:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        s.connect(socket_path())
        s.sendall(cmd.encode())
        chunks = []
        while True:
            b = s.recv(65536)
            if not b:
                break
            chunks.append(b)
    return b"".join(chunks).decode(errors="replace")


def j(cmd: str):
    return json.loads(request("j/" + cmd))


def plugin_config():
    """Returns the plugin's config dict, or None if the plugin isn't loaded."""
    try:
        txt = request("aiblock config")
        return json.loads(txt)
    except (OSError, ValueError):
        return None


def set_covers(covers):
    """covers: iterable of (addr_hex, x, y, w, h, '#rrggbb')"""
    payload = ";".join(f"{a} {x:.0f} {y:.0f} {w:.0f} {h:.0f} {c}" for a, x, y, w, h, c in covers)
    return request("aiblock set " + payload)


def capture():
    """Whole layout at scale 1 (1 image px = 1 logical px). Returns (np.uint8 HxWx3, (origin_x, origin_y))."""
    mons = [m for m in j("monitors") if not m.get("disabled")]
    ox = min(m["x"] for m in mons)
    oy = min(m["y"] for m in mons)
    raw = subprocess.run(["grim", "-s", "1", "-t", "ppm", "-"], check=True, capture_output=True, timeout=10).stdout
    img = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB"))
    return img, (ox, oy)


def visible_workspaces():
    ids = set()
    for m in j("monitors"):
        if m.get("disabled"):
            continue
        ids.add(m["activeWorkspace"]["id"])
        sw = m.get("specialWorkspace") or {}
        if sw.get("id"):
            ids.add(sw["id"])
    return ids
