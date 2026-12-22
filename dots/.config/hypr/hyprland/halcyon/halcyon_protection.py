#!/usr/bin/env python3
"""Protection: `sudo halcyon protection` turns the AI-image and nudity blocker (aiblock) on or off.

While it is on, the aiblock Hyprland plugin covers AI-generated images and nudity in every window with a solid
colour taken from around them. Discord and Hugging Face are never scanned. The plugin starts a helper that, on its
first run, installs NudeNet, PyTorch (CPU wheels) and an AI-image classifier (Ateeqq/ai-vs-human-image-detector)
into ~/.local/share/aiblock. The plugin, its helper and the Firefox extension are in aiblock/ next to this file.

    sudo halcyon protection            turn it on if it is off, off if it is on
    sudo halcyon protection on|off
    halcyon protection status [--json] what is on, built and running (no sudo needed)
    halcyon protection apply           make the session match the saved choice (login does this; no sudo)
    halcyon protection install         put `halcyon` in /usr/local/bin so `sudo halcyon` finds it (asks for sudo)

The choice lives in /etc/halcyon/protection, which only root can change: that is why turning it on or off takes
sudo. It is a switch, not a lock: anyone in the session can still `hyprctl aiblock suspend` or unload the plugin.

Run as root, this file only writes that choice and then runs `apply` as the user who ran sudo, so nothing in your
home is touched as root. `halcyon protection install` copies it to /usr/local/lib/halcyon, so root never runs a
file you can edit. hyprland/halcyon/protection.lua loads the plugin at every config load while the choice is on.
"""

from __future__ import annotations

import hashlib
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
from pathlib import Path

STATE = Path(os.environ.get("HALCYON_PROTECTION_FILE") or "/etc/halcyon/protection")
ROOT_COPY = Path("/usr/local/lib/halcyon/halcyon_protection.py")
ROOT_LAUNCHER = Path("/usr/local/bin/halcyon")
HERE = Path(__file__).resolve().parent
SOURCE = HERE / "aiblock"
LAUNCHER_SOURCE = HERE / "halcyon-root"
HOME = Path.home()
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache")
STATE_HOME = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state")
AIBLOCK = DATA / "aiblock"
PLUGIN = AIBLOCK / "aiblock.so"
STAMP = AIBLOCK / "aiblock.so.stamp"
LOG = STATE_HOME / "halcyon/protection.log"
NATIVE_HOSTS = HOME / ".mozilla/native-messaging-hosts"
NATIVE_MANIFEST = NATIVE_HOSTS / "aiblock.json"
EXTENSION_ID = "aiblock@blazeindustries.local"
SYSTEM_PKGCONFIG = [Path(p) for p in ("/usr/share/pkgconfig", "/usr/lib/pkgconfig", "/usr/lib64/pkgconfig",
                                       "/usr/local/share/pkgconfig", "/usr/local/lib/pkgconfig", "/usr/local/lib64/pkgconfig")]
USAGE = "usage: sudo halcyon protection [on|off] | halcyon protection status [--json] | apply | install"


def run(argv: list[str], timeout: float = 30, **kwargs) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False,
                              stdin=subprocess.DEVNULL, **kwargs)
    except (OSError, subprocess.SubprocessError) as error:
        return subprocess.CompletedProcess(argv, 127, "", str(error))


def wanted() -> bool:
    try:
        return STATE.read_text(encoding="utf-8").split()[:1] == ["on"]
    except OSError:
        return False


# ---------------------------------------------------------------------------------------------------- as root

def save(on: bool) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(STATE.parent, 0o755)
    tmp = STATE.with_name(STATE.name + ".tmp")
    tmp.write_text("on\n" if on else "off\n", encoding="utf-8")
    os.chmod(tmp, 0o644)
    os.replace(tmp, STATE)


def hyprland_signature(runtime: Path) -> str | None:
    """The newest Hyprland instance with a live socket (sudo drops HYPRLAND_INSTANCE_SIGNATURE)."""
    found = []
    try:
        for entry in (runtime / "hypr").iterdir():
            sock = entry / ".socket.sock"
            if sock.exists():
                found.append((sock.stat().st_mtime, entry.name))
    except OSError:
        return None
    return max(found)[1] if found else None


def apply_as(user: str) -> int:
    """Run `apply` as USER, in their Hyprland session, from their own copy of Halcyon."""
    try:
        account = pwd.getpwnam(user)
    except KeyError:
        print(f"no user called {user}", file=sys.stderr)
        return 1
    home = Path(account.pw_dir)
    config = home / ".config"
    tool = config / "hypr/hyprland/halcyon/halcyon_protection.py"
    if not tool.is_file():
        print(f"saved; {user} has no Halcyon in {tool.parent}, so nothing else changed", file=sys.stderr)
        return 0
    runtime = Path(f"/run/user/{account.pw_uid}")
    env = {
        "HOME": str(home), "USER": user, "LOGNAME": user, "XDG_RUNTIME_DIR": str(runtime),
        "PATH": f"{home}/.local/bin:/usr/local/bin:/usr/bin:/bin",
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={runtime}/bus", "LANG": os.environ.get("LANG", "C.UTF-8"),
    }
    signature = hyprland_signature(runtime)
    if signature:
        env["HYPRLAND_INSTANCE_SIGNATURE"] = signature
    pairs = [f"{key}={value}" for key, value in env.items()]
    if shutil.which("runuser"):
        argv = ["runuser", "-u", user, "--", "env", "-i", *pairs, "python3", str(tool), "apply"]
    else:
        argv = ["sudo", "-u", user, "--", "env", "-i", *pairs, "python3", str(tool), "apply"]
    # Not captured: the build (first time) prints its progress.
    return subprocess.run(argv, check=False, stdin=subprocess.DEVNULL, cwd="/").returncode


def as_root(action: str) -> int:
    if action == "toggle":
        action = "off" if wanted() else "on"
    save(action == "on")
    print(f"protection {action} (saved in {STATE})")
    user = os.environ.get("SUDO_USER")
    if not user or user == "root":
        print("run `halcyon protection apply` as your own user to change the running session")
        return 0
    return apply_as(user)


# ------------------------------------------------------------------------------------------------- as the user

def log(line: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as out:
        out.write(line.rstrip() + "\n")


def notify(summary: str, body: str) -> None:
    if shutil.which("notify-send"):
        run(["notify-send", "-a", "Halcyon", "-i", "security-high", summary, body])


def hyprctl(*args: str, json_out: bool = False) -> subprocess.CompletedProcess:
    argv = ["hyprctl", *(["-j"] if json_out else []), *args]
    return run(argv, timeout=10)


def hyprland_running() -> bool:
    return bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")) and hyprctl("version").returncode == 0


def plugin_loaded() -> bool:
    out = hyprctl("plugin", "list", json_out=True)
    try:
        return any(p.get("name") == "aiblock" for p in json.loads(out.stdout or "[]"))
    except ValueError:
        return False


def link(target: Path, at: Path) -> None:
    """Point AT at TARGET, moving a real file or folder that is in the way to AT.old."""
    if at.is_symlink():
        if Path(os.readlink(at)) == target:
            return
        at.unlink()
    elif at.exists():
        old = at.with_name(at.name + ".old")
        if old.is_dir() and not old.is_symlink():
            shutil.rmtree(old)
        elif old.exists() or old.is_symlink():
            old.unlink()
        at.rename(old)
    at.parent.mkdir(parents=True, exist_ok=True)
    at.symlink_to(target)


def install_helper() -> None:
    """~/.local/share/aiblock/helper follows Halcyon's copy, so an update reaches it; run.sh is what the plugin starts."""
    link(SOURCE / "helper", AIBLOCK / "helper")
    link(AIBLOCK / "helper/run.sh", AIBLOCK / "run.sh")


def hyprland_version() -> str:
    out = hyprctl("version", json_out=True)
    try:
        info = json.loads(out.stdout)
        return f"{info.get('tag', '')} {info.get('commit', '')}".strip()
    except ValueError:
        return ""


def source_digest() -> str:
    digest = hashlib.sha256()
    for name in ("main.cpp", "Makefile"):
        digest.update((SOURCE / "hyprland-plugin" / name).read_bytes())
    return digest.hexdigest()[:16]


def wanted_stamp() -> str:
    return f"{source_digest()} {hyprland_version()}"


def plugin_current() -> bool:
    try:
        return PLUGIN.is_file() and STAMP.read_text(encoding="utf-8").strip() == wanted_stamp()
    except OSError:
        return False


def running_hyprland() -> tuple[str, str]:
    """(x.y.z, commit) of the Hyprland in this session, or empty strings when hyprctl can't say."""
    try:
        info = json.loads(hyprctl("version", json_out=True).stdout or "{}")
    except ValueError:
        return "", ""
    found = re.search(r"\d+\.\d+\.\d+", str(info.get("tag", "")))
    return (found.group(0) if found else ""), str(info.get("commit", ""))


def header_dirs() -> list[Path]:
    """pkg-config dirs that may hold a hyprland.pc. The installed Hyprland (Hyprland Plus from the AUR goes to /usr,
    a hand install to /usr/local) comes before hyprpm's headersRoot, which keeps whatever Hyprland hyprpm last fetched."""
    env = [Path(p) for p in os.environ.get("PKG_CONFIG_PATH", "").split(":") if p]
    out: list[Path] = []
    for d in [*env, *SYSTEM_PKGCONFIG, DATA / "hyprpm/headersRoot/share/pkgconfig"]:
        if (d / "hyprland.pc").is_file() and d not in out:
            out.append(d)
    return out


def headers_info(pc_dir: Path) -> tuple[str, str]:
    """(version, commit) of the Hyprland headers that pc_dir/hyprland.pc points at."""
    version, include = "", None
    for line in (pc_dir / "hyprland.pc").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("prefix="):
            include = Path(line.split("=", 1)[1].strip())
        elif line.startswith("Version:"):
            version = line.split(":", 1)[1].strip()
    commit = ""
    try:
        found = re.search(r'GIT_COMMIT_HASH\s+"([0-9a-f]*)"', (include / "hyprland/src/version.h").read_text(encoding="utf-8"))
        commit = found.group(1) if found else ""
    except (OSError, TypeError):
        pass
    return version, commit


def path_hyprland_prefix() -> Path | None:
    """/usr/local for /usr/local/bin/Hyprland: the Hyprland first in PATH, the one a session starts."""
    found = shutil.which("Hyprland")
    return Path(found).resolve().parent.parent if found else None


def pick_headers() -> Path | None:
    """The hyprland.pc dir whose headers match the running Hyprland: same commit first, then the prefix of the
    Hyprland in PATH (Arch's hyprland in /usr and hyprland-plus in /usr/local both say 0.57.2), then same x.y.z, then
    the first in header_dirs() order. Only one set is ever used, because headers from two builds don't compile together."""
    running_version, running_commit = running_hyprland()
    prefix = path_hyprland_prefix()
    best, best_score = None, -1
    for d in header_dirs():
        version, commit = headers_info(d)
        if running_commit and commit and running_commit[:12] == commit[:12]:
            score = 3
        elif prefix and d.parent.parent.resolve() == prefix:
            score = 2
        elif running_version and version == running_version:
            score = 1
        else:
            score = 0
        if score > best_score:
            best, best_score = d, score
    return best


def pkg_config_path() -> str:
    chosen = pick_headers()
    paths = [str(chosen)] if chosen else []
    paths += [p for p in os.environ.get("PKG_CONFIG_PATH", "").split(":") if p and p not in paths]
    return ":".join(paths)


def build_plugin() -> bool:
    env = dict(os.environ, PKG_CONFIG_PATH=pkg_config_path())
    if run(["pkg-config", "--exists", "hyprland"], env=env).returncode != 0:
        print("can't build the aiblock plugin: Hyprland's headers aren't installed (pkg-config finds no hyprland)",
              file=sys.stderr)
        return False
    build = CACHE / "halcyon/aiblock-build"
    shutil.rmtree(build, ignore_errors=True)
    shutil.copytree(SOURCE / "hyprland-plugin", build)
    print("building the aiblock plugin for this Hyprland (once, and again after Hyprland updates)…")
    headers = [run(["pkg-config", flag, "hyprland"], env=env).stdout.strip() for flag in ("--modversion", "--variable=prefix")]
    chosen = pick_headers()
    done = run(["make", "-C", str(build), "all", *([f"HYPRLAND_PC_DIR={chosen}"] if chosen else [])], timeout=900, env=env)
    log(f"== build {wanted_stamp()} with Hyprland headers {' '.join(headers)}\n{done.stdout}{done.stderr}")
    if done.returncode != 0:
        print(f"the aiblock plugin did not build; the compiler's output is in {LOG}", file=sys.stderr)
        return False
    AIBLOCK.mkdir(parents=True, exist_ok=True)
    tmp = PLUGIN.with_name("aiblock.so.new")
    shutil.copy2(build / "aiblock.so", tmp)
    os.replace(tmp, PLUGIN)
    STAMP.write_text(wanted_stamp() + "\n", encoding="utf-8")
    shutil.rmtree(build, ignore_errors=True)
    return True


def native_manifest() -> dict:
    return {"name": "aiblock", "description": "aiblock AI-image and nudity detector (Halcyon protection)",
            "path": str(AIBLOCK / "helper/native-host.sh"), "type": "stdio", "allowed_extensions": [EXTENSION_ID]}


def install_firefox() -> None:
    """The extension's helper, and the extension itself built into ~/.local/share/aiblock/firefox."""
    NATIVE_HOSTS.mkdir(parents=True, exist_ok=True)
    NATIVE_MANIFEST.write_text(json.dumps(native_manifest(), indent=2) + "\n", encoding="utf-8")
    run(["sh", str(SOURCE / "firefox/build.sh"), str(AIBLOCK / "firefox")], timeout=60)


def remove_firefox() -> None:
    try:
        if json.loads(NATIVE_MANIFEST.read_text(encoding="utf-8")).get("name") == "aiblock":
            NATIVE_MANIFEST.unlink()
    except (OSError, ValueError):
        pass


def stop_helper() -> None:
    pid_file = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "aiblock.pid"
    try:
        os.kill(int(pid_file.read_text().split()[0]), 15)
    except (OSError, ValueError, IndexError):
        pass


def helper_running() -> bool:
    pid_file = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "aiblock.pid"
    try:
        os.kill(int(pid_file.read_text().split()[0]), 0)
        return True
    except (OSError, ValueError, IndexError):
        return False


def root_part_stale() -> bool:
    try:
        return ROOT_COPY.read_bytes() != Path(__file__).resolve().read_bytes()
    except OSError:
        return True


def apply(quiet: bool = False) -> int:
    on = wanted()
    live = hyprland_running()
    if on:
        install_helper()
        install_firefox()
        if not plugin_current() and not build_plugin():
            notify("Protection is on, but not running", f"The aiblock plugin did not build: {LOG}")
            return 1
        if live and not plugin_loaded():
            # protection.lua loads the plugin at every config load while protection is on.
            hyprctl("reload")
            if not plugin_loaded():
                hyprctl("plugin", "load", str(PLUGIN))
        if live:
            hyprctl("aiblock", "resume")
        if live and not plugin_loaded():
            print("protection is on, but Hyprland did not load the plugin (hyprctl plugin list)", file=sys.stderr)
            return 1
        if not quiet:
            first = not (AIBLOCK / "venv/.aiblock-ok").exists()
            notify("Protection on", "AI-made images and nudity are covered. Discord and Hugging Face are left alone."
                   + (" The first start installs the detectors, which takes a few minutes." if first else ""))
        print("protection on" + ("" if live else " (from the next Hyprland login)"))
    else:
        remove_firefox()
        if live and plugin_loaded():
            hyprctl("reload")
            if plugin_loaded():  # loaded by hand with hyprctl plugin load, which a reload keeps
                hyprctl("plugin", "unload", str(PLUGIN))
        stop_helper()
        if not quiet:
            notify("Protection off", "Images are no longer covered.")
        print("protection off")
    if ROOT_LAUNCHER.exists() and root_part_stale() and not quiet:
        print("note: the copy sudo runs is older than this Halcyon: halcyon protection install", file=sys.stderr)
    return 0


def status() -> dict:
    live = hyprland_running()
    return {
        "on": wanted(),
        "saved_in": str(STATE),
        "sudo_ready": ROOT_LAUNCHER.exists() and ROOT_COPY.exists(),
        "plugin_built": PLUGIN.is_file(),
        "plugin_current": plugin_current() if live else PLUGIN.is_file(),
        "plugin_loaded": plugin_loaded() if live else False,
        "helper_running": helper_running(),
        "detectors_installed": (AIBLOCK / "venv/.aiblock-ok").exists(),
        "firefox_host": NATIVE_MANIFEST.exists(),
        "firefox_extension": str(AIBLOCK / "firefox/aiblock-mv2.xpi"),
    }


def print_status(info: dict) -> None:
    print(f"protection {'on' if info['on'] else 'off'}  ({info['saved_in']}; change it with sudo halcyon protection)")
    rows = [
        ("plugin", "loaded" if info["plugin_loaded"] else ("built" if info["plugin_built"] else "not built")),
        ("helper", "running" if info["helper_running"] else "not running"),
        ("detectors", "installed" if info["detectors_installed"] else "not installed yet (the helper does it on its first start)"),
        ("firefox", (f"helper registered; extension: {info['firefox_extension']}" if info["firefox_host"] else "off")),
        ("sudo", "ready" if info["sudo_ready"] else "`sudo halcyon` isn't set up yet: halcyon protection install"),
    ]
    for name, value in rows:
        print(f"  {name:<10} {value}")
    if info["on"] and info["plugin_built"] and not info["plugin_current"]:
        print("  the plugin was built for another Hyprland: halcyon protection apply rebuilds it")


def install_root_part() -> int:
    """Put the launcher in /usr/local/bin and a root-owned copy of this file in /usr/local/lib/halcyon."""
    sudo = shutil.which("sudo")
    if not sudo:
        print("sudo isn't installed: copy halcyon-root to /usr/local/bin/halcyon and this file to "
              f"{ROOT_COPY} as root", file=sys.stderr)
        return 1
    me = Path(__file__).resolve()
    script = (
        f'install -Dm755 "{LAUNCHER_SOURCE}" "{ROOT_LAUNCHER}" && '
        f'install -Dm644 "{me}" "{ROOT_COPY}" && '
        f'install -dm755 "{STATE.parent}" && '
        f'{{ [ -e "{STATE}" ] || {{ printf "off\\n" > "{STATE}" && chmod 644 "{STATE}"; }}; }}'
    )
    done = subprocess.run([sudo, "sh", "-c", script], check=False)
    if done.returncode == 0:
        print(f"`sudo halcyon protection` works now ({ROOT_LAUNCHER})")
    return done.returncode


def main(argv: list[str]) -> int:
    action = argv[0] if argv else "toggle"
    as_json = "--json" in argv
    quiet = "--quiet" in argv
    if action not in ("toggle", "on", "off", "status", "apply", "install"):
        print(USAGE, file=sys.stderr)
        return 2
    if os.geteuid() == 0:
        if action == "status":
            print(f"protection {'on' if wanted() else 'off'} ({STATE}); `halcyon protection status` without sudo says more")
            return 0
        if action in ("apply", "install"):
            print(f"run `halcyon protection {action}` without sudo", file=sys.stderr)
            return 2
        return as_root(action)
    if action == "status":
        info = status()
        if as_json:
            print(json.dumps(info))
        else:
            print_status(info)
        return 0
    if action == "apply":
        return apply(quiet)
    if action == "install":
        return install_root_part()
    # on, off or a toggle, typed without sudo: hand over to the root copy, setting it up first if it isn't there.
    if not (ROOT_LAUNCHER.exists() and ROOT_COPY.exists()):
        print("`sudo halcyon` isn't set up yet; setting it up (asks for sudo)…")
        if install_root_part() != 0:
            return 1
    sudo = shutil.which("sudo")
    if not sudo:
        print("turning protection on or off needs root: run it with sudo", file=sys.stderr)
        return 1
    return subprocess.run([sudo, str(ROOT_LAUNCHER), "protection", *argv], check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
