"""`halcyon wifi speed`: finds what makes connected Wi-Fi slow, and puts every setting back.
Run: python3 -m unittest discover -s tests"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HALCYON = Path(__file__).resolve().parent.parent / "dots/.config/hypr/hyprland/halcyon"
sys.path.insert(0, str(HALCYON))
import halcyon_wifi_speed as speed  # noqa: E402

# Every command the tool runs. Its state is a JSON file; the download is fast only once CAUSE is out of the way.
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
name, args = Path(sys.argv[0]).name, sys.argv[1:]
f = Path(os.environ["FAKE"]); s = json.loads(f.read_text()); sysfs = Path(os.environ["HALCYON_SYSFS"])
def keep(): f.write_text(json.dumps(s))
s["log"].append(" ".join([name, *args])); keep()
if name == "ip": print(json.dumps([{"dst": "default", "gateway": "192.0.2.1", "dev": "wlp1s0", "metric": 600}] if s["up"] else []))
elif name == "iw" and args[2:] == ["link"]:
    print(f"Connected to 00:11\n\tSSID: Home: Net\n\tfreq: {5180 if s['band'] == 'a' else 2437}.0\n\tsignal: -48 dBm\n\ttx bitrate: 6.5 MBit/s")
elif name == "iw" and args[2:4] == ["get", "power_save"]: print("Power save: " + s["ps"])
elif name == "iw" and args[2:4] == ["set", "power_save"]: s["ps"] = args[4]; keep()
elif name == "ping": print("\n".join(f"64 bytes: icmp_seq={i} ttl=64 time={5 + i % 3}.0 ms" for i in range(5)))
elif name == "curl":
    card = sysfs / "devices/bridge/card"
    ok = {"ps": s["ps"] == "off", "link": (card / "power/control").read_text() == "on" and (card / "link/l1_aspm").read_text() == "0",
          "band": s["band"] == "a", "stuck": s["reloaded"], "thermald": not s["thermald"], "none": False}[os.environ["CAUSE"]]
    print(2500000 if ok else 100000)
elif name == "nmcli" and "GENERAL.CON-UUID" in args: print("uuid-1")
elif name == "nmcli" and "FREQ,SSID" in args: print("2437 MHz:Home\\: Net\n5180 MHz:Home\\: Net")
elif name == "nmcli" and "modify" in args: s["band"] = args[-1]; keep()
elif name == "nmcli" and "up" in args: s["up"] = not (s["band"] == "a" and os.environ.get("NO5")); keep()
elif name == "nmcli" and "802-11-wireless.band" in args: print(s["band"])
elif name == "systemctl" and args[-1] == "thermald.service":
    if args[0] == "is-active": print("active" if s["thermald"] else "inactive")
    else: s["thermald"] = args[0] == "start"; keep()
elif name == "modprobe": s["up"] = args[0] != "-r"; s["reloaded"] = True; keep()
'''


class WifiSpeedTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        for name in ("ip", "iw", "ping", "curl", "nmcli", "rfkill", "modprobe", "systemctl", "journalctl"):
            (self.tmp / "bin").mkdir(exist_ok=True)
            (self.tmp / "bin" / name).write_text(FAKE)
            (self.tmp / "bin" / name).chmod(0o755)
        self.sys = self.tmp / "sys"
        self.card = self.sys / "devices/bridge/card"
        for path, text in {"power/control": "auto", "link/l1_aspm": "1", "link/clkpm": "1"}.items():
            (self.card / path).parent.mkdir(parents=True, exist_ok=True)
            (self.card / path).write_text(text)
        (self.sys / "drivers/mwifiex_pcie").mkdir(parents=True)
        (self.card / "driver").symlink_to(self.sys / "drivers/mwifiex_pcie")
        net = self.sys / "class/net/wlp1s0"
        (net / "phy80211").mkdir(parents=True)
        (net / "device").symlink_to(self.card)
        rf = self.sys / "class/rfkill/rfkill0"
        rf.mkdir(parents=True)
        for name, text in (("type", "bluetooth"), ("soft", "1"), ("hard", "0")):
            (rf / name).write_text(text)
        rapl = self.sys / "class/powercap/intel-rapl:0"
        rapl.mkdir(parents=True)
        self.limit = rapl / "constraint_0_power_limit_uw"
        self.limit.write_text("4000000")
        (rapl / "constraint_0_max_power_uw").write_text("15000000")
        self.freq = self.sys / "devices/system/cpu/cpu0/cpufreq"
        self.freq.mkdir(parents=True)
        (self.freq / "base_frequency").write_text("2600000")
        (self.freq / "scaling_cur_freq").write_text("3100000")
        self.fake = self.tmp / "fake.json"
        (self.tmp / "latency").write_text("")

    def run_tool(self, cause, ps="off"):
        self.fake.write_text(json.dumps({"ps": ps, "band": "", "up": True, "reloaded": False, "thermald": True, "log": []}))
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "FAKE": str(self.fake), "CAUSE": cause,
               "HALCYON_SYSFS": str(self.sys), "HALCYON_PROC": str(self.tmp / "proc"), "HALCYON_SPEED_SECONDS": "0.5", "HALCYON_SPEED_SETTLE": "0", "HALCYON_SPEED_RECONNECT": "1",
               "HALCYON_SPEED_NO_ROOT": "1", "HALCYON_CPU_LATENCY": str(self.tmp / "latency"),
               "HALCYON_SPEED_REPORT": str(self.tmp / "out.txt")}
        done = subprocess.run([sys.executable, str(HALCYON / "halcyon_wifi_speed.py")], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stderr, "")
        state = json.loads(self.fake.read_text())
        # Whatever the cause, everything is as it was.
        self.assertEqual((state["ps"], state["band"], state["up"], state["thermald"]), (ps, "", True, True))
        self.assertEqual(self.limit.read_text(), "4000000")
        self.assertEqual({p: (self.card / p).read_text() for p in ("power/control", "link/l1_aspm", "link/clkpm")},
                         {"power/control": "auto", "link/l1_aspm": "1", "link/clkpm": "1"})
        self.assertIn("as it is, again", (self.tmp / "out.txt").read_text())
        return done.stdout, state["log"]

    def test_it_names_each_cause(self):
        for cause, name in (("link", "PCIe link and card kept awake"), ("band", "5 GHz"), ("stuck", "driver loaded again"),
                            ("thermald", "thermald off")):
            with self.subTest(cause):
                self.assertIn(f'Found it: "{name}"', self.run_tool(cause)[0])

    def test_power_saving_that_was_left_on(self):
        out, _ = self.run_tool("ps", ps="on")
        self.assertIn('Found it: "power saving off"', out)

    def test_no_cause_is_not_guessed(self):
        self.assertIn("None of these made a clear difference", self.run_tool("none")[0])

    def test_a_processor_that_is_held_back_is_said(self):
        (self.freq / "scaling_cur_freq").write_text("400000")
        out, _ = self.run_tool("none")
        self.assertIn("held back: 400 MHz when busy, where it should keep 2600", out)
        self.assertIn("power limit 4 W", out)
        self.assertNotIn("None of these", out)

    def test_bluetooth_that_is_off_is_left_off(self):
        out, log = self.run_tool("none")
        self.assertIn("skipped: it is off already", out)
        self.assertFalse([line for line in log if line.startswith("rfkill")])

    def test_the_band_is_never_saved_to_the_network(self):
        modify = [line for line in self.run_tool("band")[1] if "connection modify" in line]
        self.assertTrue(modify)
        self.assertTrue(all("--temporary" in line for line in modify))

    def test_a_busy_program_is_named(self):
        burn = subprocess.Popen([sys.executable, "-c", "while True: pass"])
        try:
            self.assertGreater(max(use for use, name in speed.busiest(0.5) if "python" in name), 10)
        finally:
            burn.kill()
            burn.wait()

    def judge(self, guard, checks):
        """(seconds, ping, lost, bytes a second, signal) of each check -> when the card was restarted."""
        return [at for at, *rest in checks if guard.judge(at, *rest)]

    def test_the_guard_restarts_the_card_of_the_report(self):
        # What a stuck Surface Pro 5 measured, and what it did after a restart.
        stuck = [(1228, 5), (428, 10), (166, 0), (612, 35), (1052, 0)]
        guard = speed.Guard()
        self.assertEqual(self.judge(guard, [(i * 10, ping, lost, 9000, -70) for i, (ping, lost) in enumerate(stuck)]), [20])
        self.assertFalse(guard.judge(900, 2, 3, 9000, -67))
        self.assertEqual(guard.useless, 0)

    def test_the_guard_leaves_a_card_that_works_or_cannot_alone(self):
        for why, check in {"works": (3, 0, 9000, -60), "busy with a download": (900, 0, 3e6, -60), "far away": (900, 50, 9000, -84),
                           "a router that never answers": (None, 100, 9000, -60)}.items():
            with self.subTest(why):
                self.assertEqual(self.judge(speed.Guard(), [(i * 10, *check) for i in range(500)]), [])
        self.assertEqual(self.judge(speed.Guard(), [(i * 10, 900 if i % 3 else 3, 0, 9000, -60) for i in range(500)]), [], "short hiccups")

    def test_the_guard_does_not_keep_restarting_a_card_it_cannot_help(self):
        restarts = self.judge(speed.Guard(), [(i * 10, 900, 50, 9000, -60) for i in range(8640)])   # a day
        self.assertLessEqual(len(restarts), 15)
        self.assertGreaterEqual(min(b - a for a, b in zip(restarts, restarts[1:])), speed.REST)

    def test_restart_loads_the_driver_with_networkmanager_out_of_the_way(self):
        self.fake.write_text(json.dumps({"ps": "off", "band": "", "up": True, "reloaded": False, "thermald": True, "log": []}))
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "FAKE": str(self.fake), "CAUSE": "none",
               "HALCYON_SYSFS": str(self.sys), "HALCYON_SPEED_SETTLE": "0", "HALCYON_SPEED_RECONNECT": "1", "HALCYON_SPEED_NO_ROOT": "1"}
        done = subprocess.run([sys.executable, str(HALCYON / "halcyon_wifi_speed.py"), "restart"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual([line for line in json.loads(self.fake.read_text())["log"] if line.startswith(("systemctl", "modprobe"))],
                         ["systemctl stop NetworkManager.service", "modprobe -r mwifiex_pcie", "modprobe mwifiex_pcie",
                          "systemctl start NetworkManager.service"])

    def steady(self, *args, **more):
        if not self.fake.exists():
            self.fake.write_text(json.dumps({"ps": "off", "band": "", "up": True, "reloaded": False, "thermald": True, "log": []}))
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "FAKE": str(self.fake), "CAUSE": "none",
               "HALCYON_SYSFS": str(self.sys), "HALCYON_SPEED_SETTLE": "0", "HALCYON_SPEED_RECONNECT": "1", "HALCYON_SPEED_NO_ROOT": "1",
               "HALCYON_GUARD_UNIT": str(self.tmp / "etc/guard.service"), "HALCYON_GUARD_TOOL": str(self.tmp / "lib/tool.py"),
               "HALCYON_GUARD_STATE": str(self.tmp / "var/kept.json"), "XDG_STATE_HOME": str(self.tmp / "state"), **more}
        done = subprocess.run([sys.executable, str(HALCYON / "halcyon_wifi_speed.py"), "steady", *args], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(done.stderr, "")
        return done, json.loads(self.fake.read_text())

    def test_steady_sets_up_the_guard_and_stops_the_hopping(self):
        done, state = self.steady()
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual((state["band"], state["up"]), ("a", True))
        self.assertIn("Home: Net stays on 5 GHz", done.stdout)
        self.assertEqual((self.tmp / "lib/tool.py").read_text(), (HALCYON / "halcyon_wifi_speed.py").read_text())
        self.assertIn(f"{self.tmp / 'lib/tool.py'} guard", (self.tmp / "etc/guard.service").read_text())
        self.assertIn("systemctl enable halcyon-wifi-guard.service", state["log"])
        # NetworkManager is neither reconfigured nor restarted: only this network's band changes.
        self.assertFalse([line for line in state["log"] if "NetworkManager" in line])
        self.assertEqual([line for line in state["log"] if " modify " in line],
                         ["nmcli connection modify uuid uuid-1 802-11-wireless.band a"])
        # The guard looks after it from here, so it can give 2.4 GHz back out of 5 GHz reach.
        self.assertEqual(json.loads((self.tmp / "var/kept.json").read_text()), {"uuid-1": ""})
        done, state = self.steady("off")
        self.assertEqual((done.returncode, state["band"], state["up"]), (0, "", True))
        self.assertFalse((self.tmp / "etc/guard.service").exists() or (self.tmp / "lib/tool.py").exists())

    def test_steady_puts_the_network_back_when_5ghz_does_not_work(self):
        done, state = self.steady(NO5="1")
        self.assertEqual((done.returncode, state["band"], state["up"]), (1, "", True))
        self.assertIn("put back as it was", done.stdout)
        self.assertEqual(json.loads((self.tmp / "state/halcyon/wifi-5ghz.json").read_text()), {})

    def test_steady_g_24_keeps_the_network_to_2_4_ghz(self):
        done, state = self.steady("-G", "24")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual((state["band"], state["up"]), ("bg", True))
        self.assertIn("Home: Net stays on 2.4 GHz", done.stdout)
        # Not handed to the guard, which looks after 5 GHz only; steady off still knows the band it had.
        self.assertFalse((self.tmp / "var/kept.json").exists())
        self.assertEqual(json.loads((self.tmp / "state/halcyon/wifi-5ghz.json").read_text()), {"uuid-1": ""})
        done, state = self.steady("off")
        self.assertEqual((done.returncode, state["band"]), (0, ""))

    def test_steady_g_moves_a_network_already_kept_to_the_other_band(self):
        self.fake.write_text(json.dumps({"ps": "off", "band": "bg", "up": True, "reloaded": False, "thermald": True, "log": []}))
        done, state = self.steady("-G", "5")
        self.assertEqual((done.returncode, state["band"]), (0, "a"), done.stdout)
        self.assertIn("stays on 5 GHz", done.stdout)
        # Asking again for the band it is on changes nothing.
        done, state = self.steady("-G", "5")
        self.assertIn("already kept to 5 GHz", done.stdout)
        self.assertEqual([line for line in state["log"] if " modify " in line],
                         ["nmcli connection modify uuid uuid-1 802-11-wireless.band a"])

    def test_steady_without_g_leaves_a_band_already_chosen(self):
        self.fake.write_text(json.dumps({"ps": "off", "band": "bg", "up": True, "reloaded": False, "thermald": True, "log": []}))
        done, state = self.steady()
        self.assertEqual((done.returncode, state["band"]), (0, "bg"))
        self.assertIn("already kept to 2.4 GHz", done.stdout)
        self.assertIn("-G 5", done.stdout)

    def test_steady_g_takes_only_24_or_5(self):
        for bad in (["-G"], ["-G", "6"]):
            done = subprocess.run([sys.executable, str(HALCYON / "halcyon_wifi_speed.py"), "steady", *bad],
                                  capture_output=True, text=True, timeout=30)
            self.assertEqual(done.returncode, 2)
            self.assertIn("24 (2.4 GHz) or 5", done.stderr)

    def bands(self, on="2.4", speeds=(1.0,), low=(20, 10), high=(3, 1), crowded=False, signal5=-60, both=True, held="", rate=0,
              ping=3, metered="no", flags="0 (none)", passes=1):
        """One network, played through Bands.online. Returns (the band it is held to, the bands it was on, speed tests)."""
        net = {"held": held, "on": on, "went": [], "tests": 0}
        def pick():
            net["on"] = {"a": "5", "bg": "2.4"}.get(net["held"], net["on"])
        def set_band(uuid, value):
            net["held"] = value
            return True
        def join(uuid):
            pick()
            net["went"].append(net["on"])
        def quick(iface):
            net["tests"] += 1
            return speeds[min(net["tests"], len(speeds)) - 1]
        def run(*cmd, **_):
            out = ("uuid-1" if "GENERAL.CON-UUID" in cmd else net["held"] if "802-11-wireless.band" in cmd else metered
                   if "GENERAL.METERED" in cmd else flags)
            return subprocess.CompletedProcess(cmd, 0, out, "")
        patches = {"run": run, "set_band": set_band, "join": join, "quick_speed": quick, "is_crowded": lambda *_: crowded,
                   "wait_online": lambda _: ("wlp1s0", "192.0.2.1"), "ROOT_KEPT": self.tmp / "var/kept.json",
                   "has_band": lambda iface, ssid, is_high: both or is_high == (on == "5"),
                   "steadiness": lambda *_: low if net["on"] == "2.4" else high,
                   "link": lambda _: {"ssid": "Home", "freq": 2437 if net["on"] == "2.4" else 5220,
                                      "signal": "-55 dBm" if net["on"] == "2.4" else f"{signal5} dBm"}}
        with unittest.mock.patch.multiple(speed, **patches), contextlib.redirect_stdout(io.StringIO()):
            bands = speed.Bands()
            for i in range(passes):
                bands.online(1000 + 30 * i, "wlp1s0", "192.0.2.1", ping, 1, rate)
        self.assertEqual(list(speed.kept(self.tmp / "var/kept.json")), ["uuid-1"] if net["held"] == "a" and not held else [])
        return net["held"], net["went"], net["tests"]

    def test_a_slow_network_loses_its_lower_band(self):
        self.assertEqual(self.bands()[0], "a")
        self.assertEqual(self.bands(on="5")[0], "a", "it would hop back otherwise")
        self.assertEqual(self.bands(speeds=(4.8,))[0], "a")

    def test_a_network_that_is_fast_enough_keeps_both(self):
        self.assertEqual(self.bands(speeds=(4.9,)), ("", [], 1))
        self.assertEqual(self.bands(speeds=(1.0, 30.0)), ("", [], 2), "one slow moment decides nothing")
        self.assertEqual(self.bands(speeds=(None,))[0], "", "no answer says nothing about the Wi-Fi")
        self.assertEqual(self.bands(rate=2_000_000), ("", [], 0), "a download that runs well is test enough")

    def test_the_lower_band_stays_when_5ghz_is_crowded_and_worse(self):
        for why, high in (("latency", (40, 5)), ("jitter", (10, 60))):
            for on in ("2.4", "5"):
                with self.subTest(why, on=on):
                    self.assertEqual(self.bands(on=on, crowded=True, high=high)[0], "")
        self.assertEqual(self.bands(crowded=True, high=(3, 1))[0], "a", "crowded, but still the better one")
        self.assertEqual(self.bands(crowded=False, high=(40, 60))[0], "a", "worse, but not crowded")

    def test_the_lower_band_stays_when_5ghz_does_not_reach(self):
        self.assertEqual(self.bands(signal5=-82)[0], "")
        self.assertEqual(self.bands(high=(9999.0, 9999.0))[0], "")
        self.assertEqual(self.bands(both=False), ("", [], 0))

    def test_the_guard_leaves_alone_what_it_should(self):
        self.assertEqual(self.bands(held="a"), ("a", [], 0))
        self.assertEqual(self.bands(metered="yes"), ("", [], 0))
        self.assertEqual(self.bands(flags="1 (agent-owned)")[:2], ("", []), "it could not join again without the password")

    def test_it_does_not_keep_testing_or_reconnecting(self):
        self.assertEqual(self.bands(on="5", speeds=(50.0,), passes=2880)[2], 1, "a day on a good network: one test")
        self.assertLessEqual(self.bands(on="2.4", speeds=(50.0,), passes=2880)[2], 144)
        self.assertLessEqual(len(self.bands(signal5=-82, passes=2880)[1]), 8, "a day on one that 5 GHz can't help")

    def test_out_of_5ghz_reach_the_lower_band_comes_back(self):
        kept = self.tmp / "var/kept.json"
        speed.remember({"uuid-1": ""}, kept)
        for reach, calls in ((False, 1), (True, 0)):
            ran = []
            with unittest.mock.patch.multiple(speed, ROOT_KEPT=kept, join=lambda uuid: None, has_band=lambda i, s, high: reach or not high,
                                              run=lambda *cmd, **_: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0, "Home", "")), \
                    contextlib.redirect_stdout(io.StringIO()):
                bands = speed.Bands()
                bands.offline(0)
                self.assertEqual(ran, [], "not for a moment without Wi-Fi")
                bands.offline(61)
            modify = [cmd for cmd in ran if "modify" in cmd]
            self.assertEqual(len(modify), calls)
            self.assertTrue(all("--temporary" in cmd for cmd in modify))
        self.assertEqual(speed.kept(kept), {"uuid-1": ""})

    def test_a_weak_5ghz_gives_the_lower_band_back(self):
        kept = self.tmp / "var/kept.json"
        speed.remember({"uuid-1": ""}, kept)
        for signal, given in ((-82, 1), (-70, 0)):
            back = []
            with unittest.mock.patch.multiple(speed, ROOT_KEPT=kept, connection=lambda _: ("uuid-1", "a"), has_band=lambda *_: True,
                                              link=lambda _: {"ssid": "Home", "freq": 5220, "signal": f"{signal} dBm"},
                                              give_back=lambda *a: back.append(a)):
                bands = speed.Bands()
                for at in (0, 30, 60):
                    self.assertEqual(back, [])
                    bands.online(at, "wlp1s0", "192.0.2.1", 3, 1, 0)
            self.assertEqual(len(back), given)

    def test_crowding(self):
        def bss(freq, ssid, load=None):
            return f"BSS 00:11:22:33:44:55(on wlp1s0)\n\tfreq: {freq}.0\n\tSSID: {ssid}\n" + (f"\t\t * channel utilisation: {load}/255\n" if load is not None else "")
        for why, scan, crowded in (("the router says so", bss(5220, "Home", 230), True), ("the router says not", bss(5220, "Home", 90) + bss(5220, "x") * 20, False),
                                   ("many neighbours", bss(5220, "Home") + bss(5220, "x") * 10, True), ("elsewhere", bss(5220, "Home") + bss(5745, "x") * 30, False),
                                   ("only 2.4 GHz is", bss(2437, "Home", 250) + bss(5220, "Home", 20), False)):
            with self.subTest(why), unittest.mock.patch.object(speed, "run", return_value=subprocess.CompletedProcess([], 0, scan, "")):
                self.assertEqual(speed.is_crowded("wlp1s0", "Home"), crowded)

    def test_noise_is_not_a_cause(self):
        def m(mbps):
            return {"mbps": mbps}
        self.assertIsNone(speed.verdict([m(0.8), m(1.5)], {"power saving off": m(3.0)}))
        self.assertIsNone(speed.verdict([m(0.8), m(18)], {"5 GHz": m(20)}))
        self.assertEqual(speed.verdict([m(0.8), m(1.1)], {"power saving off": m(12), "5 GHz": m(20)}), "5 GHz")


if __name__ == "__main__":
    unittest.main()
