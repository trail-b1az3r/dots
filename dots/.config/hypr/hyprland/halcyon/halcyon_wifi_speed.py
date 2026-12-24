#!/usr/bin/env python3
"""Why connected Wi-Fi is slow: `halcyon wifi speed` (asks for sudo; about three minutes).

It measures the Wi-Fi as it is, then with one suspect at a time out of the way, and says which made the difference:

  - Wi-Fi power saving: the card dozes between beacons
  - the PCIe link to the card, and the card itself, going to sleep (ASPM, runtime power management)
  - thermald holding the processor to a low power limit: a slow processor is a slow network
  - the processor's deep sleep states, which can make the card's interrupts late
  - Bluetooth, which shares the radio on cards such as the Surface's Marvell one (skipped when it is off)
  - the 2.4 GHz band, when the same network has a 5 GHz one in range
  - a card that has got stuck: its driver is loaded again (Marvell cards)

It also says how fast the processor really runs when asked to, and which programs keep it busy.

Every setting is put back after its measurement. The Wi-Fi drops for a few seconds for the last two. Each measurement
is pings to your router (how steady the radio is; the internet has no part in it) and a download. The results go to
~/halcyon-wifi-speed.txt, which has your network's name and no passwords. The file needs nothing but Python, so it can
be run by itself: sudo python3 halcyon_wifi_speed.py

    halcyon_wifi_speed.py restart    load the card's driver again now (halcyon wifi restart)
    halcyon_wifi_speed.py guard      do that by itself whenever a Marvell card gets stuck (halcyon-wifi-guard.service,
                                     which `steady` installs for these cards)
                                     It also keeps a slow network (under 4.9 Mbps) that has two bands to 5 GHz, unless
                                     5 GHz is extremely crowded and answers worse than 2.4, and gives both back when
                                     only 2.4 GHz reaches
    halcyon_wifi_speed.py steady     the lasting fix (halcyon wifi steady): that guard, and the network you are on kept
                                     to 5 GHz, so the card stops hopping between the router's two bands
    halcyon_wifi_speed.py steady -G 24|5
                                     the same, keeping it to 2.4 GHz (24) or 5 GHz (5, the default)
    halcyon_wifi_speed.py steady off undo both

`steady` writes nothing to NetworkManager's configuration, only the band of the one network, and takes that back
unless the network works with it.

Stuck: still connected, but pings to the router take a second and downloads crawl. On a Surface Pro 5 (88W8897) that
was 0.9 Mbps, and 60 Mbps right after its driver was loaded again. What gets the card there isn't known yet, so the
guard notes what went before (journalctl -u halcyon-wifi-guard).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

SYS = Path(os.environ.get("HALCYON_SYSFS", "/sys"))
PROC = Path(os.environ.get("HALCYON_PROC", "/proc"))
DOWNLOAD = os.environ.get("HALCYON_SPEED_URL", "https://geo.mirror.pkgbuild.com/iso/latest/arch/x86_64/airootfs.sfs")
SECONDS = float(os.environ.get("HALCYON_SPEED_SECONDS", 8))
SETTLE = float(os.environ.get("HALCYON_SPEED_SETTLE", 2))
RECONNECT = float(os.environ.get("HALCYON_SPEED_RECONNECT", 45))
OUT: list[str] = []


def say(text: str = "") -> None:
    print(text, flush=True)
    OUT.append(text)


def run(*cmd: str, timeout: float = 30) -> subprocess.CompletedProcess:
    env = {**os.environ, "LC_ALL": "C"}
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False, env=env)
    except (OSError, subprocess.TimeoutExpired) as error:
        return subprocess.CompletedProcess(cmd, 127, "", str(error))


def read(path: Path) -> str:
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def write(path: Path, value: str) -> bool:
    try:
        path.write_text(value)
        return True
    except OSError:
        return False


# --- what is there ---------------------------------------------------------------------------------------------------

def wifi_route() -> tuple[str, str]:
    """(interface, router) of the Wi-Fi connection in use, or empty."""
    try:
        routes = json.loads(run("ip", "-j", "-4", "route", "show", "default").stdout or "[]")
    except ValueError:
        routes = []
    for route in sorted(routes, key=lambda r: r.get("metric", 0)):
        if (SYS / "class/net" / route.get("dev", "") / "phy80211").exists() and route.get("gateway"):
            return route["dev"], route["gateway"]
    return "", ""


def driver(iface: str) -> str:
    link = SYS / "class/net" / iface / "device/driver"
    return link.resolve().name if link.exists() else ""


def link(iface: str) -> dict:
    text = run("iw", "dev", iface, "link").stdout
    def find(pattern: str) -> str:
        match = re.search(pattern, text, re.M)
        return match.group(1).strip() if match else ""
    return {"ssid": find(r"SSID: (.+)"), "freq": int(float(find(r"freq: ([\d.]+)") or 0)), "signal": find(r"signal: (.+)"),
            "rx": find(r"rx bitrate: (.+)"), "tx": find(r"tx bitrate: (.+)")}


def band(freq: int) -> str:
    return "2.4 GHz" if 0 < freq < 3000 else "5 GHz" if 3000 < freq < 5925 else "6 GHz" if freq else "unknown band"


def has_band(iface: str, ssid: str, high: bool) -> bool:
    """Whether the network is in range at 5 GHz (high) or 2.4 GHz, from the list the card already has."""
    where = ["ifname", iface] if iface else []
    for line in run("nmcli", "-t", "-f", "FREQ,SSID", "device", "wifi", "list", "--rescan", "auto", *where).stdout.splitlines():
        freq, _, name = line.partition(":")
        if re.sub(r"\\(.)", r"\1", name) == ssid and freq.split()[:1] and freq.split()[0].isdigit() and (int(freq.split()[0]) > 4900) == high:
            return True
    return False


def has_5ghz(iface: str, ssid: str) -> bool:
    return has_band(iface, ssid, True)


# --- the processor -----------------------------------------------------------------------------------------------------

def busiest(seconds: float) -> list[tuple[float, str]]:
    """(percent of one core, name) of the programs that used the most processor time, over a moment."""
    def times() -> dict[str, tuple[int, str]]:
        found = {}
        for stat in PROC.glob("[0-9]*/stat"):
            text = read(stat)
            if ")" in text:
                name, rest = text[text.index("(") + 1:text.rindex(")")], text[text.rindex(")") + 2:].split()
                found[stat.parent.name] = (int(rest[11]) + int(rest[12]), name)
        return found
    before, start = times(), time.monotonic()
    time.sleep(seconds)
    after, passed = times(), time.monotonic() - start
    tick = os.sysconf("SC_CLK_TCK")
    used = [(100 * (t - before[pid][0]) / tick / passed, name) for pid, (t, name) in after.items() if pid in before]
    return sorted((u for u in used if u[0] >= 10), reverse=True)[:6]


def top_speed(seconds: float) -> tuple[int, int]:
    """(MHz one core reaches when kept busy, MHz it should be able to keep up), 0 when unknown."""
    cpu = SYS / "devices/system/cpu/cpu0/cpufreq"
    allowed = os.sched_getaffinity(0)
    try:
        os.sched_setaffinity(0, {0})
    except OSError:
        pass
    seen, end = [], time.monotonic() + seconds
    try:
        while time.monotonic() < end:
            sum(range(200000))
            seen.append(int(read(cpu / "scaling_cur_freq") or 0) // 1000)
    finally:
        os.sched_setaffinity(0, allowed)
    base = int(read(cpu / "base_frequency") or 0) or int(read(cpu / "cpuinfo_max_freq") or 0) // 2
    return (int(statistics.median(seen)) if seen else 0), base // 1000


def processor() -> str | None:
    """Says what the processor is doing; returns what is wrong with it, if anything is."""
    hogs, (speed, base) = busiest(min(3, SECONDS)), top_speed(min(2, SECONDS))
    rapl = SYS / "class/powercap/intel-rapl:0"
    watts = [f"{int(w) / 1e6:.0f} W" for w in (read(rapl / f"constraint_{i}_power_limit_uw") for i in (0, 1)) if w.isdigit()]
    hot = [int(t) / 1000 for t in (read(z) for z in (SYS / "class/thermal").glob("thermal_zone*/temp")) if t.lstrip("-").isdigit()]
    profile = run("powerprofilesctl", "get").stdout.strip() if shutil.which("powerprofilesctl") else ""
    say(f"Processor: reaches {speed} MHz when busy (should keep {base}), power limit {' / '.join(watts) or 'unknown'}, "
        f"hottest sensor {max(hot, default=0):.0f} C, profile {profile or 'unknown'}")
    say("Busiest programs: " + (", ".join(f"{name} {use:.0f}%" for use, name in hogs) or "none") + "  (100% is one core)\n")
    if speed and base and speed < base * 0.6:
        return f"The processor is held back: {speed} MHz when busy, where it should keep {base}."
    if hogs and sum(use for use, _ in hogs) > 60 * (os.cpu_count() or 1):
        return "The processor has little time left: " + ", ".join(f"{name} uses {use:.0f}%" for use, name in hogs[:3]) + "."
    return None


@contextmanager
def thermald_off():
    """thermald stopped, and its power limit lifted to the processor's own rating (never above it)."""
    limit = SYS / "class/powercap/intel-rapl:0/constraint_0_power_limit_uw"
    rated, before = read(limit.with_name("constraint_0_max_power_uw")), read(limit)
    run("systemctl", "stop", "thermald.service")
    lifted = rated.isdigit() and before.isdigit() and int(before) < int(rated) and write(limit, rated)
    try:
        yield
    finally:
        if lifted:
            write(limit, before)
        run("systemctl", "start", "thermald.service")


# --- a measurement ---------------------------------------------------------------------------------------------------

def measure(iface: str, router: str) -> dict:
    count = max(5, int(SECONDS / 0.2))
    pings = run("ping", "-n", "-I", iface, "-i", "0.2", "-c", str(count), "-W", "2", router, timeout=SECONDS * 3 + 10).stdout
    times = [float(t) for t in re.findall(r"time=([\d.]+)", pings)]
    down = run("curl", "-sS", "--interface", iface, "-o", os.devnull, "-m", str(SECONDS), "-w", "%{speed_download}", DOWNLOAD,
               timeout=SECONDS + 10).stdout
    try:
        mbps = float(down.strip() or 0) * 8 / 1e6
    except ValueError:
        mbps = 0.0
    return {"mbps": mbps, "ping": statistics.median(times) if times else None,
            "worst": sorted(times)[int(len(times) * 0.95) - 1] if times else None,
            "lost": round(100 * (1 - len(times) / count)), "link": link(iface)}


def show(name: str, m: dict) -> None:
    ping = f"{m['ping']:.0f} ms, worst {m['worst']:.0f} ms" if m["ping"] is not None else "no answer"
    say(f"{name:<34} {m['mbps']:7.1f} Mbps   router: {ping}, {m['lost']}% lost   {band(m['link']['freq'])}, {m['link']['signal']}")


# --- the suspects: each takes one thing out of the way and puts it back -------------------------------------------------

@contextmanager
def power_save_off(iface: str):
    was_on = "on" in run("iw", "dev", iface, "get", "power_save").stdout.lower().split()
    run("iw", "dev", iface, "set", "power_save", "off")
    try:
        yield
    finally:
        if was_on:
            run("iw", "dev", iface, "set", "power_save", "on")


@contextmanager
def link_awake(iface: str):
    """The card and the PCIe bridge it sits behind stay awake."""
    device = (SYS / "class/net" / iface / "device").resolve()
    changed: list[tuple[Path, str]] = []
    try:
        for node in (device, device.parent):
            for path, value in [(node / "power/control", "on"), *[(p, "0") for p in sorted(node.glob("link/*")) if p.name != "clkpm"],
                                (node / "link/clkpm", "0")]:
                before = read(path)
                if before and before != value and write(path, value):
                    changed.append((path, before))
        yield
    finally:
        for path, before in reversed(changed):
            write(path, before)


@contextmanager
def cpu_awake():
    """No deep sleep states while this file is held open (the kernel's own interface for it)."""
    try:
        handle = os.open(os.environ.get("HALCYON_CPU_LATENCY", "/dev/cpu_dma_latency"), os.O_WRONLY)
    except OSError:
        yield
        return
    try:
        os.write(handle, (0).to_bytes(4, "little"))
        yield
    finally:
        os.close(handle)


def bluetooth_on() -> bool:
    return any(read(r / "type") == "bluetooth" and read(r / "soft") == "0" and read(r / "hard") == "0"
               for r in (SYS / "class/rfkill").glob("rfkill*"))


@contextmanager
def bluetooth_off():
    run("rfkill", "block", "bluetooth")
    try:
        yield
    finally:
        run("rfkill", "unblock", "bluetooth")


def wait_online(seconds: float) -> tuple[str, str]:
    end = time.monotonic() + seconds
    while True:
        iface, router = wifi_route()
        if iface or time.monotonic() >= end:
            return iface, router
        time.sleep(0.5)


@contextmanager
def on_5ghz(iface: str):
    """The same saved network, held to 5 GHz: a temporary change, never written to its file."""
    name = run("nmcli", "-g", "GENERAL.CON-UUID", "device", "show", iface).stdout.strip()
    before = run("nmcli", "-g", "802-11-wireless.band", "connection", "show", "uuid", name).stdout.strip()
    try:
        run("nmcli", "connection", "modify", "--temporary", "uuid", name, "802-11-wireless.band", "a")
        run("nmcli", "-w", str(int(RECONNECT)), "connection", "up", "uuid", name, timeout=RECONNECT + 10)
        wait_online(RECONNECT)
        yield
    finally:
        run("nmcli", "connection", "modify", "--temporary", "uuid", name, "802-11-wireless.band", before)
        run("nmcli", "-w", str(int(RECONNECT)), "connection", "up", "uuid", name, timeout=RECONNECT + 10)
        wait_online(RECONNECT)


def reload_driver(module: str) -> None:
    # NetworkManager first, as Frontline's sleep hook does: it must not hold the card while its driver goes.
    run("systemctl", "stop", "NetworkManager.service", timeout=60)
    try:
        run("modprobe", "-r", module, timeout=60)
        time.sleep(SETTLE)
        run("modprobe", module, timeout=60)
    finally:
        run("systemctl", "start", "NetworkManager.service", timeout=60)


# --- the guard -------------------------------------------------------------------------------------------------------

GUARD = "halcyon-wifi-guard.service"
STUCK_PING = 150          # ms to the router and back, the median: a working network takes a few
STUCK_LOST = 40           # percent of the pings
WORKING = 250_000         # bytes a second: this much coming through means it works, whatever the pings do under load
WEAK = -78                # dBm: slow for want of signal, which no restart helps
IN_A_ROW = 3              # bad checks before the card is restarted
EVERY, EVERY_BAD = 30.0, 5.0            # seconds between checks, and while they are bad
REST, LONG_REST = 600.0, 7200.0         # seconds after a restart, and after two that did not help


def check(iface: str, router: str) -> dict:
    counters = [SYS / "class/net" / iface / "statistics" / name for name in ("rx_bytes", "tx_bytes")]
    before, start = sum(int(read(c) or 0) for c in counters), time.monotonic()
    pings = run("ping", "-n", "-I", iface, "-i", "0.2", "-c", "8", "-W", "2", router, timeout=20).stdout
    return {"pings": pings, "rate": (sum(int(read(c) or 0) for c in counters) - before) / max(0.1, time.monotonic() - start)}


class Guard:
    """Decides when a card is stuck. Told of each check, it answers whether to restart the card now."""

    def __init__(self) -> None:
        self.answered = False     # this router has answered pings well: only then does its silence mean anything
        self.bad = 0
        self.useless = 0          # restarts in a row that did not help
        self.rest_until = 0.0

    def judge(self, now: float, ping: float | None, lost: float, rate: float, signal: int) -> bool:
        good = ping is not None and ping < STUCK_PING and lost < STUCK_LOST
        if good or rate >= WORKING:
            self.answered = self.answered or good
            self.bad = self.useless = 0
            return False
        if signal and signal < WEAK or (ping is None and not self.answered) or now < self.rest_until:
            self.bad = 0
            return False
        self.bad += 1
        if self.bad < IN_A_ROW:
            return False
        self.bad = 0
        self.useless += 1
        self.rest_until = now + (LONG_REST if self.useless > 2 else REST)
        return True


def before_it(module: str) -> str:
    """What happened to the card since start-up, for finding out what gets it stuck."""
    log = run("journalctl", "-k", "-b", "-q", "--no-pager", "-o", "cat", "-g", "mwifiex|PM: suspend entry").stdout.splitlines()
    count = lambda *words: sum(any(w in line for w in words) for line in log)
    return (f"since start-up: {count('associated to bssid')} times joined, {count('failed', 'timeout', 'TIMEOUT')} errors, "
            f"{count('PM: suspend entry')} suspends, {count('driver_version')} times {module} loaded; kernel {os.uname().release}")


SLOW = float(os.environ.get("HALCYON_WIFI_SLOW", 4.9))      # Mbps: under this the lower band goes
TEST_BYTES = 3_000_000    # a speed test: once on joining a network, then only when something looks wrong
CROWDED = 0.8             # of the channel's time in use, as the router says: extremely crowded
CROWD = 10                # or this many other networks on the channel, when the router does not say
TEST_REST, DECIDED_REST = 600.0, 6 * 3600.0     # seconds between tests, and after a decision to leave both bands on
AWAY = 60.0               # seconds without Wi-Fi before a network out of 5 GHz reach gets 2.4 GHz back


def quick_speed(iface: str) -> float | None:
    """Mbps of a small download, or None when there was no answer to measure."""
    out = run("curl", "-sS", "--interface", iface, "-o", os.devnull, "-m", "8", "-r", f"0-{TEST_BYTES - 1}",
              "-w", "%{size_download} %{time_starttransfer} %{time_total}", DOWNLOAD, timeout=15).stdout.split()
    try:
        size, begun, ended = map(float, out)
    except ValueError:
        return None
    return size * 8 / 1e6 / max(0.05, ended - begun) if size else None


def steadiness(iface: str, router: str) -> tuple[float, float]:
    """(latency, jitter) to the router, in ms; a silent one is as bad as can be."""
    out = run("ping", "-n", "-I", iface, "-i", "0.2", "-c", "15", "-W", "2", router, timeout=30).stdout
    times = [float(t) for t in re.findall(r"time=([\d.]+)", out)]
    if len(times) < 5:
        return 9999.0, 9999.0
    return statistics.median(times), statistics.mean(abs(b - a) for a, b in zip(times, times[1:]))


def is_crowded(iface: str, ssid: str) -> bool:
    """Whether the 5 GHz channel of this network is extremely crowded, from the scan the card already has."""
    ours, others, load = set(), [], None
    for block in re.split(r"^BSS ", run("iw", "dev", iface, "scan", "dump").stdout, flags=re.M)[1:]:
        freq, name = re.search(r"freq: (\d+)", block), re.search(r"^\s*SSID: (.*)$", block, re.M)
        if not freq or int(freq.group(1)) < 4900:
            continue
        if name and name.group(1).strip() == ssid:
            ours.add(freq.group(1))
            used = re.search(r"channel utilisation: (\d+)/255", block)
            load = max(load or 0, int(used.group(1)) / 255) if used else load
        else:
            others.append(freq.group(1))
    return load >= CROWDED if load is not None else sum(f in ours for f in others) >= CROWD


def connection(iface: str) -> tuple[str, str]:
    """(uuid, band it is held to) of the network in use."""
    uuid = run("nmcli", "-g", "GENERAL.CON-UUID", "device", "show", iface).stdout.strip()
    return uuid, run("nmcli", "-g", "802-11-wireless.band", "connection", "show", "uuid", uuid).stdout.strip() if uuid else ""


def can_rejoin(uuid: str) -> bool:
    """The guard has no one to ask for a password: only networks whose password the system has are touched."""
    flags = run("nmcli", "-g", "802-11-wireless-security.psk-flags,802-1x.password-flags", "connection", "show", "uuid", uuid).stdout
    return not [f for f in flags.split() if f[:1].isdigit() and f[0] != "0"]


def on_band(uuid: str, value: str) -> tuple[str, str]:
    set_band(uuid, value)
    join(uuid)
    return wait_online(RECONNECT)


def drop_lower_band(iface: str, router: str, uuid: str) -> bool:
    """Holds a slow network to 5 GHz. False, with both bands on again, when 5 GHz does not work here, or is extremely
    crowded and has the worse latency or jitter of the two."""
    now, kept_it = link(iface), False
    remember({**kept(ROOT_KEPT), uuid: ""}, ROOT_KEPT)
    try:
        low = None
        if is_crowded(iface, now["ssid"]):
            if band(now["freq"]) != "2.4 GHz":
                iface, router = on_band(uuid, "bg")
            low = steadiness(iface, router) if iface else None
        iface, router = on_band(uuid, "a")
        level = re.match(r"-?\d+", link(iface)["signal"]) if iface else None
        if not level or int(level.group()) <= TOO_WEAK or band(link(iface)["freq"]) != "5 GHz":
            print(f"{now['ssid']}: slow, but 5 GHz is too weak here; both bands stay on", flush=True)
            return False
        high = steadiness(iface, router)
        if high[0] >= 9999:
            print(f"{now['ssid']}: slow, but 5 GHz does not work here; both bands stay on", flush=True)
            return False
        if low and (high[0] > low[0] or high[1] > low[1]):
            print(f"{now['ssid']}: slow, but 5 GHz is extremely crowded and worse ({high[0]:.0f} ms, jitter {high[1]:.0f}; "
                  f"2.4 GHz {low[0]:.0f} ms, jitter {low[1]:.0f}); both bands stay on", flush=True)
            return False
        kept_it = True
        print(f"{now['ssid']}: slow, so 2.4 GHz is off for it now (5 GHz: {high[0]:.0f} ms, jitter {high[1]:.0f})", flush=True)
        return True
    finally:
        if not kept_it:
            on_band(uuid, "")
            remember({u: b for u, b in kept(ROOT_KEPT).items() if u != uuid}, ROOT_KEPT)


def give_back(uuid: str, ssid: str, why: str) -> None:
    print(f"{ssid}: {why}, so 2.4 GHz may be used until the next start-up", flush=True)
    run("nmcli", "connection", "modify", "--temporary", "uuid", uuid, "802-11-wireless.band", "")
    join(uuid)


class Bands:
    """Looks after the band of the network in use."""

    def __init__(self) -> None:
        self.joined = ""                          # the network last tested on joining
        self.next: dict[str, float] = {}          # uuid -> when it may be tested again
        self.away_since: float | None = None
        self.weak_since: float | None = None

    def online(self, now: float, iface: str, router: str, ping: float | None, jitter: float, rate: float) -> None:
        self.away_since = None
        uuid, held = connection(iface)
        level = re.match(r"-?\d+", link(iface)["signal"])
        if held == "a" and uuid in kept(ROOT_KEPT) and level and int(level.group()) <= TOO_WEAK:
            self.weak_since = self.weak_since if self.weak_since is not None else now
            if now - self.weak_since >= AWAY and has_band(iface, link(iface)["ssid"], False):
                self.weak_since = None
                self.next[uuid] = now + DECIDED_REST
                give_back(uuid, link(iface)["ssid"], "5 GHz is too weak here")
            return
        self.weak_since = None
        new = uuid != self.joined
        wrong = ping is None or ping > 30 or jitter > 30 or band(link(iface)["freq"]) == "2.4 GHz"
        if not uuid or held or rate * 8 / 1e6 >= SLOW or not (new or wrong) or now < self.next.get(uuid, 0):
            return
        self.joined = uuid
        self.next[uuid] = now + TEST_REST
        if run("nmcli", "-g", "GENERAL.METERED", "device", "show", iface).stdout.startswith("yes"):
            return
        current = link(iface)
        if current["freq"] >= 5925 or not (has_band(iface, current["ssid"], True) and has_band(iface, current["ssid"], False)):
            return
        for _ in range(2):                        # twice, so one slow moment decides nothing
            speed = quick_speed(iface)
            if speed is None or speed >= SLOW:
                return
        if not can_rejoin(uuid) or not drop_lower_band(iface, router, uuid):
            self.next[uuid] = now + DECIDED_REST

    def offline(self, now: float) -> None:
        """Out of 5 GHz reach: 2.4 GHz is given back, until the next start-up. Better a slow Wi-Fi than none."""
        self.away_since = self.away_since if self.away_since is not None else now
        if now - self.away_since < AWAY:
            return
        self.away_since = now
        for uuid in kept(ROOT_KEPT):
            ssid = run("nmcli", "-g", "802-11-wireless.ssid", "connection", "show", "uuid", uuid).stdout.strip()
            if ssid and has_band("", ssid, False) and not has_band("", ssid, True):
                give_back(uuid, ssid, "only 2.4 GHz reaches here")


def guard() -> int:
    state, bands = Guard(), Bands()
    print("watching", flush=True)
    while True:
        iface, router = wifi_route()
        module = driver(iface) if iface else ""
        if not iface:
            bands.offline(time.monotonic())
        if not module.startswith("mwifiex"):
            state.bad = 0
            time.sleep(EVERY)
            continue
        c = check(iface, router)
        times = [float(t) for t in re.findall(r"time=([\d.]+)", c["pings"])]
        now, ping, lost = link(iface), statistics.median(times) if times else None, 100 * (1 - len(times) / 8)
        level = re.match(r"-?\d+", now["signal"])
        if state.judge(time.monotonic(), ping, lost, c["rate"], int(level.group()) if level else 0):
            slow = f"{ping:.0f} ms to the router" if ping is not None else "the router does not answer"
            print(f"the card is stuck ({slow}, {lost:.0f}% lost; {band(now['freq'])}, {now['signal']}): loading its driver "
                  f"again. {before_it(module)}", flush=True)
            reload_driver(module)
            wait_online(RECONNECT)
        elif not state.bad:
            jitter = statistics.mean(abs(b - a) for a, b in zip(times, times[1:])) if len(times) > 1 else 0.0
            bands.online(time.monotonic(), iface, router, ping, jitter, c["rate"])
        time.sleep(EVERY_BAD if state.bad else EVERY)


def restart() -> int:
    names = [n.name for n in sorted((SYS / "class/net").glob("*")) if (n / "phy80211").exists()]
    module = next((m for m in map(driver, names) if m), "")
    if not module:
        print("There is no Wi-Fi card to restart.", file=sys.stderr)
        return 1
    print(f"Loading {module} again; the Wi-Fi is back in a few seconds...", flush=True)
    reload_driver(module)
    back = wait_online(RECONNECT)[0]
    print("The Wi-Fi is back." if back else "The Wi-Fi has not come back: restart the computer.")
    return 0 if back else 1


# --- steady: the lasting fix --------------------------------------------------------------------------------------------

UNIT = Path(os.environ.get("HALCYON_GUARD_UNIT", f"/etc/systemd/system/{GUARD}"))
# A copy only root can change: a service that runs as root must not run a file from the home folder.
TOOL = Path(os.environ.get("HALCYON_GUARD_TOOL", "/usr/local/lib/halcyon/halcyon_wifi_speed.py"))
UNIT_TEXT = f"""# Written by Halcyon (halcyon wifi steady). To undo: halcyon wifi steady off
[Unit]
Description=Restart the Marvell Wi-Fi card when it gets stuck (Halcyon)
After=NetworkManager.service

[Service]
ExecStart=/usr/bin/python3 -I {TOOL} guard
Restart=on-failure
RestartSec=30
Nice=5

[Install]
WantedBy=multi-user.target
"""
# The networks the guard keeps to 5 GHz, and those `steady` handed to it, so it can give 2.4 GHz back.
ROOT_KEPT = Path(os.environ.get("HALCYON_GUARD_STATE", "/var/lib/halcyon/wifi-5ghz.json"))
KEPT = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "halcyon/wifi-5ghz.json"
TOO_WEAK = -77            # dBm at 5 GHz: from here 2.4 GHz, which reaches further, is the better band


def install_guard() -> int:
    """As root: a card that is stuck now is started again, and the guard is put in place. No setting is changed."""
    iface, router = wifi_route()
    if iface:
        times = [float(t) for t in re.findall(r"time=([\d.]+)", check(iface, router)["pings"])]
        if times and statistics.median(times) >= STUCK_PING:
            print("The card is stuck now: starting it again...", flush=True)
            reload_driver(driver(iface))
            wait_online(RECONNECT)
    for path, text in ((TOOL, Path(__file__).read_text(encoding="utf-8")), (UNIT, UNIT_TEXT)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        path.chmod(0o644)
    for step in (["daemon-reload"], ["enable", GUARD], ["restart", GUARD]):
        done = run("systemctl", *step)
        if done.returncode != 0:
            print(f"systemctl {' '.join(step)} failed: {done.stderr.strip()}", file=sys.stderr)
            return 1
    return 0


def remove_guard() -> int:
    run("systemctl", "disable", "--now", GUARD)
    release(ROOT_KEPT)
    for path in (UNIT, TOOL):
        path.unlink(missing_ok=True)
    run("systemctl", "daemon-reload")
    return 0


def as_root(*what: str) -> bool:
    command = [sys.executable, str(Path(__file__).resolve()), *what]
    if os.geteuid() != 0 and not os.environ.get("HALCYON_SPEED_NO_ROOT"):
        command.insert(0, "sudo")
    return subprocess.run(command, check=False).returncode == 0


def kept(path: Path | None = None) -> dict:
    """The networks kept to 5 GHz, and the band each had before."""
    try:
        found = json.loads((path or KEPT).read_text())
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(networks: dict, path: Path | None = None) -> None:
    path = path or KEPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(networks))


def adopt() -> int:
    """As root: the guard looks after the networks named, which `steady` keeps to 5 GHz."""
    named = [u for u in sys.argv[2:] if re.fullmatch(r"[0-9A-Za-z-]{1,64}", u)]
    remember({**kept(ROOT_KEPT), **{u: "" for u in named}}, ROOT_KEPT)
    return 0


def set_band(uuid: str, value: str) -> bool:
    return run("nmcli", "connection", "modify", "uuid", uuid, "802-11-wireless.band", value).returncode == 0


def join(uuid: str) -> None:
    run("nmcli", "-w", str(int(RECONNECT)), "connection", "up", "uuid", uuid, timeout=RECONNECT + 10)


#: The band names `steady -G` takes, as NetworkManager writes them: 5 GHz is "a", 2.4 GHz is "bg".
BANDS = {"5": "a", "24": "bg", "2.4": "bg"}
BAND_NAME = {"a": "5 GHz", "bg": "2.4 GHz"}


def keep_to_band(target: str = "a", chosen: bool = False) -> bool:
    """Keep the network you are on to one band (`target`: "a" for 5 GHz, "bg" for 2.4 GHz), and put it back as it
    was unless the network works there. A network already kept to a band is left alone, unless the band was chosen
    (`steady -G`): then it is moved, and `steady off` still gives it the band it had before Halcyon first changed it."""
    name = BAND_NAME[target]
    iface, _ = wait_online(RECONNECT)
    if not iface:
        print("The Wi-Fi isn't connected: connect to it, then run this again.")
        return False
    now = link(iface)
    uuid = run("nmcli", "-g", "GENERAL.CON-UUID", "device", "show", iface).stdout.strip()
    if not uuid:
        print("NetworkManager doesn't run this Wi-Fi, so its band is left as it is.")
        return False
    current = run("nmcli", "-g", "802-11-wireless.band", "connection", "show", "uuid", uuid).stdout.strip()
    if current == target or (current and not chosen):
        print(f"{now['ssid']} is already kept to {BAND_NAME.get(current, current)}."
              + ("" if current == target else " `halcyon wifi steady -G 5` or `-G 24` picks the band."))
        return True
    if band(now["freq"]) != name and not has_band(iface, now["ssid"], target == "a"):
        print(f"{now['ssid']} has no {name} in range here, so there is nothing to move to.")
        return target == "a"    # nothing to fix on 5 GHz; asked for 2.4 GHz and it isn't there: say it didn't happen
    print(f"Keeping {now['ssid']} to {name} (the Wi-Fi reconnects)...", flush=True)
    works = False
    # The band it had before Halcyon changed it first, so that `steady off` can give that back whatever happens next.
    first = kept().get(uuid, current)
    remember({**kept(), uuid: first})
    try:
        if not set_band(uuid, target):
            print("NetworkManager didn't allow the change.")
            return False
        join(uuid)
        iface, router = wait_online(RECONNECT)
        now = link(iface) if iface else {"freq": 0, "signal": ""}
        level = re.match(r"-?\d+", now["signal"])
        # 5 GHz reaches less far: too weak there, and 2.4 GHz is the better band. 2.4 GHz only has to answer.
        near = target != "a" or (bool(level) and int(level.group()) > TOO_WEAK)
        works = band(now["freq"]) == name and near and "time=" in run(
            "ping", "-n", "-I", iface, "-i", "0.2", "-c", "10", "-W", "2", router, timeout=30).stdout
    finally:
        if not works:
            print("That didn't work well here, so it is put back as it was.", flush=True)
            set_band(uuid, current)
            join(uuid)
            wait_online(RECONNECT)
            if current == first:
                remember({u: b for u, b in kept().items() if u != uuid})
    if works:
        print(f"{now['ssid']} stays on {name} ({now['signal']}).")
    return works


def keep_to_5ghz() -> bool:
    return keep_to_band("a")


def release(path: Path | None = None, rejoin: bool = True) -> None:
    """Every network kept to 5 GHz may use both bands again."""
    networks = kept(path)
    iface = wifi_route()[0]
    active = run("nmcli", "-g", "GENERAL.CON-UUID", "device", "show", iface).stdout.strip() if iface else ""
    for uuid, before in networks.items():
        set_band(uuid, before)
        if rejoin and uuid == active:
            join(uuid)
    if networks:
        remember({}, path)


def steady(off: bool, target: str | None = None) -> int:
    if off:
        release()
        done = as_root("remove-guard")
        print("Undone: the network may use both bands again, and the guard is gone." if done else "The guard could not be removed.")
        return 0 if done else 1
    iface, _ = wifi_route()
    if not iface:
        print("The Wi-Fi isn't connected: connect to it, then run this again.", file=sys.stderr)
        return 1
    guarded = True
    if driver(iface).startswith("mwifiex"):
        print("Setting up the guard that starts a stuck card again (this part needs your password)...", flush=True)
        guarded = as_root("install-guard")
        print("The guard is on." if guarded else "The guard could not be set up.")
    held = keep_to_band(target or "a", chosen=target is not None)
    # The guard looks after networks kept to 5 GHz (it gives 2.4 GHz back out of their reach). One kept to 2.4 GHz
    # is the person's choice, which the guard already leaves alone.
    if guarded and target != "bg" and driver(iface).startswith("mwifiex") and kept() and as_root("adopt", *kept()):
        remember({})
    print("\nTo undo all of this: halcyon wifi steady off")
    return 0 if guarded and held else 1


# --- the verdict -----------------------------------------------------------------------------------------------------

FIXES = {
    "power saving off": "Wi-Fi power saving is on although it should be off for this card.",
    "PCIe link and card kept awake": "the PCIe link to the card, or the card, goes to sleep between packets.",
    "thermald off": "thermald was holding the processor back, and the network with it.",
    "processor kept awake": "the processor's deep sleep states delay the card's interrupts.",
    "Bluetooth off": "Bluetooth is taking the radio's time.",
    "5 GHz": "the 2.4 GHz band is too busy here; the network's 5 GHz band is much faster.",
    "driver loaded again": "the card had got stuck, and starting it again freed it.",
}


def verdict(baselines: list[dict], tries: dict[str, dict]) -> str | None:
    """The try that is clearly better than the Wi-Fi as it was, measured before and after: at least 2.5 times the
    download and 2 Mbps more. None when none is, so noise is never called a cause."""
    best = max(b["mbps"] for b in baselines)
    better = {name: m["mbps"] for name, m in tries.items() if m["mbps"] >= best * 2.5 and m["mbps"] >= best + 2}
    return max(better, key=better.get) if better else None


def save() -> None:
    user = os.environ.get("SUDO_USER", "")
    home = Path(os.path.expanduser(f"~{user}")) if user else Path.home()
    path = Path(os.environ.get("HALCYON_SPEED_REPORT", home / "halcyon-wifi-speed.txt"))
    path.write_text("\n".join(OUT) + "\n", encoding="utf-8")
    if user and user != "root":
        shutil.chown(path, user)
    print(f"\nSaved to {path}")


def details(iface: str) -> None:
    say("\n--- details")
    for cmd in (["uname", "-r"], ["iw", "dev", iface, "link"], ["iw", "dev", iface, "station", "dump"], ["iw", "reg", "get"],
                ["journalctl", "-k", "-b", "--no-pager", "-n", "40", "-g", "mwifiex|mlan|aspm|AER"]):
        if shutil.which(cmd[0]):
            say(f"$ {' '.join(cmd)}\n{run(*cmd).stdout.rstrip()}")


def main() -> int:
    if sys.argv[1:2] == ["steady"]:
        rest, target = sys.argv[2:], None
        if "-G" in rest:
            at = rest.index("-G")
            choice = rest[at + 1] if at + 1 < len(rest) else ""
            if choice not in BANDS:
                print("-G takes 24 (2.4 GHz) or 5 (5 GHz)", file=sys.stderr)
                return 2
            target, rest = BANDS[choice], rest[:at] + rest[at + 2:]
        for tool in ("iw", "ping", "ip", "nmcli"):
            if not shutil.which(tool):
                print(f"This needs {tool} (sudo pacman -S iw iputils iproute2 networkmanager).", file=sys.stderr)
                return 1
        return steady(off=rest == ["off"], target=target)
    if os.geteuid() != 0 and not os.environ.get("HALCYON_SPEED_NO_ROOT"):
        return subprocess.run(["sudo", sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]], check=False).returncode
    modes = {"guard": guard, "restart": restart, "install-guard": install_guard, "remove-guard": remove_guard,
             "adopt": adopt}
    if len(sys.argv) > 1:
        if sys.argv[1] not in modes:
            print(f"unknown: {sys.argv[1]}", file=sys.stderr)
            return 2
        return modes[sys.argv[1]]()
    missing = [tool for tool in ("iw", "ping", "curl", "ip", "nmcli") if not shutil.which(tool)]
    if missing:
        print("This needs: " + ", ".join(missing) + " (sudo pacman -S iw iputils curl iproute2 networkmanager)", file=sys.stderr)
        return 1
    # Ctrl+C or a closed terminal still puts every setting back (the `finally`s above).
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda *_: sys.exit(130))
    iface, router = wifi_route()
    if not iface:
        print("The internet doesn't go through Wi-Fi right now: connect to it first.", file=sys.stderr)
        return 1
    module, now = driver(iface), link(iface)
    say(f"{time.strftime('%Y-%m-%d %H:%M')}  {iface} ({module}) on {now['ssid']}, {band(now['freq'])}")
    say("Measuring; about three minutes. Please leave the Wi-Fi alone until it is done.\n")
    # The guard would restart the card in the middle of this.
    guarded = run("systemctl", "is-active", GUARD).stdout.strip() == "active"
    if guarded:
        run("systemctl", "stop", GUARD)
    baselines, tries = [], {}
    slowed = processor()

    def attempt(name: str, change) -> None:
        with change:
            time.sleep(SETTLE)
            dev, gateway = wifi_route()
            if dev:
                tries[name] = measure(dev, gateway)
                show(name, tries[name])
            else:
                say(f"{name:<34} the Wi-Fi did not come back for this one")

    try:
        baselines.append(measure(iface, router))
        show("as it is", baselines[0])
        attempt("power saving off", power_save_off(iface))
        attempt("PCIe link and card kept awake", link_awake(iface))
        if run("systemctl", "is-active", "thermald.service").stdout.strip() == "active":
            attempt("thermald off", thermald_off())
        attempt("processor kept awake", cpu_awake())
        if bluetooth_on():
            attempt("Bluetooth off", bluetooth_off())
        else:
            say(f"{'Bluetooth off':<34} skipped: it is off already")
        if band(now["freq"]) == "2.4 GHz":
            if has_5ghz(iface, now["ssid"]):
                attempt("5 GHz", on_5ghz(iface))
            else:
                say(f"{'5 GHz':<34} skipped: this network has none in range")
        dev, gateway = wait_online(RECONNECT)
        if dev:
            baselines.append(measure(dev, gateway))
            show("as it is, again", baselines[-1])
        if module.startswith("mwifiex"):
            reload_driver(module)
            dev, gateway = wait_online(RECONNECT)
            time.sleep(SETTLE)
            if dev:
                tries["driver loaded again"] = measure(dev, gateway)
                show("driver loaded again", tries["driver loaded again"])
            else:
                say("The Wi-Fi has not come back after its driver was loaded again: restart the computer.")
        cause = verdict(baselines, tries)
        say()
        if cause:
            say(f"Found it: \"{cause}\" made the Wi-Fi {tries[cause]['mbps'] / max(0.1, max(b['mbps'] for b in baselines)):.0f} times faster: {FIXES[cause]}")
        elif not slowed:
            say("None of these made a clear difference, so the cause is something else (the driver, its firmware or the kernel).")
        if slowed:
            say(slowed)
        details(wifi_route()[0] or iface)
    except KeyboardInterrupt:
        say("\nStopped; every setting was put back.")
        return 130
    finally:
        if guarded:
            run("systemctl", "start", GUARD)
        save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
