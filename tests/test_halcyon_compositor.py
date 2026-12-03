"""Telling hyprland-plus from stock Hyprland, per build; and `halcyon crashes`."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HALCYON = ROOT / "dots/.config/hypr/hyprland/halcyon"
sys.path.insert(0, str(HALCYON))

import halcyon_compositor as hc  # noqa: E402
import halcyon_config_check as cc  # noqa: E402
import halcyon_crashes as cr  # noqa: E402

OLD_PLUS = "hyprland-plus 0.56.2.p1 built from branch halcyon-0.56.2 at commit 7dd6020 (Drag fix)."
NEW_PLUS = "hyprland-plus 0.57.0.p2 (Hyprland 0.57.0) built from branch main at commit 42102df (x)."
STOCK = "Hyprland 0.57.0 built from branch  at commit abcdef0 (version: bump)."
LUA = shutil.which("lua") or shutil.which("lua5.4")


class VersionTests(unittest.TestCase):
    def test_every_plus_build_is_plus(self):
        self.assertTrue(hc.is_plus_version(OLD_PLUS))
        self.assertTrue(hc.is_plus_version(NEW_PLUS))
        self.assertFalse(hc.is_plus_version(STOCK))
        self.assertFalse(hc.is_plus_version(None))

    def test_describe(self):
        self.assertIn("stock Hyprland", hc.describe({"running": True, "plus": False, "version": STOCK}))
        old = hc.describe({"running": True, "plus": True, "tiles": False, "version": OLD_PLUS})
        self.assertIn("before Plus Tiles", old)
        self.assertIn("hyprctl-lite", old)
        self.assertEqual(hc.describe({"running": True, "plus": True, "tiles": True, "version": NEW_PLUS}), f"hyprland-plus ({NEW_PLUS})")
        self.assertEqual(hc.describe({"running": False, "plus": False, "version": ""}), "Hyprland was not found")


class DetectTests(unittest.TestCase):
    """hyprland-plus's Lua config answers getoption for an on/off option under "bool"; that was read as missing, so
    Settings said the build was from before Plus Tiles."""

    def fake_run(self, answers):
        def run(argv, timeout=5):
            if argv[:2] == ["hyprctl", "version"]:
                return answers.get("version")
            if argv[:2] == ["hyprctl", "getoption"]:
                return answers.get(argv[2])
            return None
        return run

    def test_bool_option_counts(self):
        with unittest.mock.patch.object(hc, "_run", self.fake_run({"plus:enabled": '{"option": "plus:enabled", "bool": true, "set": false }'})):
            self.assertTrue(hc.has_option("plus:enabled"))
        with unittest.mock.patch.object(hc, "_run", self.fake_run({})):
            self.assertFalse(hc.has_option("plus:enabled"))

    def test_any_plus_build_has_tiles(self):
        with unittest.mock.patch.object(hc, "running", return_value=True), \
                unittest.mock.patch.object(hc, "_run", self.fake_run({"version": NEW_PLUS})):
            info = hc.detect()
        self.assertTrue(info["plus"] and info["tiles"])
        self.assertNotIn("before Plus Tiles", hc.describe(info))

    def test_plus_option_without_the_name(self):
        answers = {"version": "Hyprland 0.57.2 built from branch main", "plus:enabled": '{"option": "plus:enabled", "bool": true, "set": false }'}
        with unittest.mock.patch.object(hc, "running", return_value=True), unittest.mock.patch.object(hc, "_run", self.fake_run(answers)):
            self.assertTrue(hc.detect()["tiles"])


class ConfigErrorTests(unittest.TestCase):
    ERR = ['config option "plus:step" does not exist']

    def test_old_plus_build_is_told_to_update(self):
        found = cc.classify_config_errors(self.ERR, has_plus=True, tiles=False)
        self.assertEqual(found[0].area, "version")
        self.assertIn("newer than the running hyprland-plus", found[0].message)
        self.assertIn("hyprctl-lite", found[0].fix)

    def test_stock_and_typo_cases_unchanged(self):
        self.assertIn("needs hyprland-plus", cc.classify_config_errors(self.ERR, has_plus=False)[0].message)
        self.assertEqual(cc.classify_config_errors(self.ERR, has_plus=True)[0].area, "config")


@unittest.skipUnless(LUA, "no lua interpreter")
class LuaCapabilityTests(unittest.TestCase):
    """compositor.lua and rules.lua against mock hl tables for stock, old-plus and new-plus builds."""

    def run_lua(self, build: str) -> str:
        script = textwrap.dedent(f"""
            package.path = "{HALCYON.parent.parent}/?.lua;" .. package.path
            package.preload["hyprland.halcyon.compositor"] = function() return dofile("{HALCYON}/compositor.lua") end
            local build = "{build}"
            local window = {{}}
            local dsp = {{ window = window }}
            if build ~= "stock" then window.mini = function() end end
            if build == "old" or build == "new" or build == "newest" then window.fit_plustile = function() end end
            if build == "new" or build == "newest" then dsp.plus = {{}} end
            local rules_made, notified = {{}}, {{}}
            local config_calls = {{}}
            hl = {{ dsp = dsp, window_rule = function(r) rules_made[#rules_made + 1] = r end,
                   exec_cmd = function(c) notified[#notified + 1] = c end,
                   config = function(c) config_calls[#config_calls + 1] = c end }}
            -- A build with the later options answers for them; one without answers nil, as the real one does.
            if build == "newest" then
                local known = {{
                    ["binds:drag_fullscreen_edge"] = 0,
                    ["superposition:over_fullscreen"] = true,
                    ["decoration:motion_blur:enabled"] = false,
                    ["decoration:blur:variant"] = 0,
                    ["decoration:blur:proportional"] = false,
                    ["render:use_shader_blur_blend"] = false,
                    ["decoration:glow:enabled"] = false,
                    ["decoration:wobble:enabled"] = false,
                    ["input:tablettool:pressure_curve"] = "linear",
                    ["input:tablettool:pressure_speed"] = 0.0,
                    ["input:tablettool:pressure_tilt"] = 0.0,
                }}
                hl.get_config = function(key) return known[key] end
            elseif build == "new" then
                hl.get_config = function(key) return nil end
            end
            local caps = dofile("{HALCYON}/compositor.lua")
            dofile("{HALCYON}/general.lua")
            local renderer = {{ motion = false, glow = false, wobble = false, proportional = false, shader = false,
                pressureCurve = "none", pressureSpeed = -1, pressureTilt = -1 }}
            for _, call in ipairs(config_calls) do
                if call.decoration then
                    if call.decoration.motion_blur then renderer.motion = call.decoration.motion_blur.enabled end
                    if call.decoration.glow then renderer.glow = call.decoration.glow.enabled end
                    if call.decoration.wobble then renderer.wobble = call.decoration.wobble.enabled end
                    if call.decoration.blur and call.decoration.blur.proportional then renderer.proportional = true end
                end
                if call.render and call.render.use_shader_blur_blend then renderer.shader = true end
                if call.input and call.input.tablettool then
                    renderer.pressureCurve = call.input.tablettool.pressure_curve or renderer.pressureCurve
                    renderer.pressureSpeed = call.input.tablettool.pressure_speed or renderer.pressureSpeed
                    renderer.pressureTilt = call.input.tablettool.pressure_tilt or renderer.pressureTilt
                end
            end
            local rules = dofile("{HALCYON}/rules.lua")
            local report = rules.apply({{
                {{ class = "^(spotify)$", superposition = true }},
                {{ class = "^(mpv)$", plus = true, keep_size = true }},
                {{ class = "^(kitty)$", role = "plus" }},
            }}, caps)
            local spot = rules_made[1] or {{}}
            print("plus=" .. tostring(caps.plus) .. " strips=" .. tostring(caps.strips) .. " tiles=" .. tostring(caps.tiles))
            print("superposition=" .. tostring(spot.superposition))
            print("notified=" .. #notified .. " skipped=" .. #rules.skipped)
            for _, r in ipairs(rules_made) do if r.match.class == "^(kitty)$" then print("kitty_plustile=" .. tostring(r.plustile)) end end
            print("missing_tiles=" .. tostring(caps.missing("tiles")))
            print("dragEdge=" .. tostring(caps.dragEdge) .. " stripFullscreen=" .. tostring(caps.stripFullscreen))
            print("pressureCurveSupported=" .. tostring(caps.pressureCurve)
                .. " pressureSpeedSupported=" .. tostring(caps.pressureSpeed)
                .. " pressureTiltSupported=" .. tostring(caps.pressureTilt))
            print("renderer=motion:" .. tostring(renderer.motion) .. " glow:" .. tostring(renderer.glow)
                .. " wobble:" .. tostring(renderer.wobble) .. " proportional:" .. tostring(renderer.proportional)
                .. " shader:" .. tostring(renderer.shader) .. " pressureCurve:" .. tostring(renderer.pressureCurve)
                .. " pressureSpeed:" .. tostring(renderer.pressureSpeed) .. " pressureTilt:" .. tostring(renderer.pressureTilt))
        """)
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(script)
        try:
            out = subprocess.run([LUA, f.name], capture_output=True, text=True, check=False)
        finally:
            os.unlink(f.name)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def test_stock(self):
        out = self.run_lua("stock")
        self.assertIn("plus=false strips=false tiles=false", out)
        self.assertIn("superposition=nil", out)
        self.assertIn("notified=0", out)        # no warning on stock Hyprland for the shipped rules
        self.assertIn("missing_tiles=needs hyprland-plus", out)

    def test_old_plus_keeps_strips_and_plustile(self):
        out = self.run_lua("old")
        self.assertIn("plus=true strips=true tiles=false", out)
        self.assertIn("superposition=true", out)
        self.assertIn("kitty_plustile=true", out)
        self.assertIn("notified=0", out)
        self.assertIn("skipped=1", out)          # keep_size needs the newer build
        self.assertIn("missing_tiles=needs a newer hyprland-plus", out)

    def test_new_plus_has_everything(self):
        out = self.run_lua("new")
        self.assertIn("plus=true strips=true tiles=true", out)
        self.assertIn("skipped=0", out)
        self.assertIn("missing_tiles=nil", out)
        self.assertIn("dragEdge=false stripFullscreen=false", out)   # a build from before those options

    def test_newest_plus_has_the_fullscreen_options(self):
        out = self.run_lua("newest")
        self.assertIn("dragEdge=true stripFullscreen=true", out)

    def test_hyprland_057_renderer_features_are_enabled_when_supported(self):
        out = self.run_lua("newest")
        self.assertIn("renderer=motion:true glow:true wobble:true proportional:true shader:true pressureCurve:soft", out)
        self.assertIn("pressureSpeed:0.15 pressureTilt:0.1", out)
        self.assertIn("pressureCurveSupported=true pressureSpeedSupported=true pressureTiltSupported=true", out)

    def test_no_build_without_get_config_fails(self):
        for build in ("stock", "old"):
            self.assertIn("dragEdge=false stripFullscreen=false", self.run_lua(build))


class CrashTests(unittest.TestCase):
    def test_oom_lines(self):
        lines = ["Out of memory: Killed process 4242 (vesktop) total-vm:1kB",
                 "oom-kill:constraint=CONSTRAINT_NONE,nodemask=(null),task=spotify,pid=99", "unrelated"]
        self.assertEqual(cr.parse_oom(lines), ["vesktop", "spotify"])

    def test_coredumps(self):
        rows = cr.parse_coredumps('[{"time": 1, "pid": 5, "sig": 11, "exe": "/usr/lib/electron/electron"}]')
        self.assertEqual(rows[0]["signal"], 11)
        self.assertEqual(cr.parse_coredumps("not json"), [])

    def test_verdict_old_unit(self):
        notes = cr.verdict({"KillMode": "control-group", "OOMPolicy": "stop"}, [], [], ["Scheduled restart job, restart counter is at 3."], ["vesktop", "spotify"])
        joined = " ".join(notes)
        self.assertIn("closes every app it opened", joined)
        self.assertIn("vesktop", joined)
        self.assertIn("restarted 1 time", joined)

    def test_verdict_fixed_unit(self):
        notes = cr.verdict({"KillMode": "process", "OOMPolicy": "continue"}, [], [], [], [])
        self.assertEqual(notes, ["Nothing recorded: no core dumps, memory kills or shell restarts in this period."])

    def test_shipped_unit_is_fixed(self):
        unit = (ROOT / "dots/.config/systemd/user/halcyon-quickshell.service").read_text()
        self.assertIn("KillMode=process", unit)
        self.assertIn("OOMPolicy=continue", unit)


@unittest.skipUnless(shutil.which("bash"), "no bash")
class InstallerDetectionTests(unittest.TestCase):
    def detect(self, version_line: str) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "Hyprland"
            fake.write_text(f"#!/bin/sh\necho '{version_line}'\n")
            fake.chmod(0o755)
            script = (f'pacman(){{ return 1; }}; source "{ROOT}/sdata/lib/hyprland-plus-detect.sh"; '
                      'hyprland_plus_installed && hyprland_plus_commit && hyprland_plus_base_version')
            # Only the stand-in: not a hyprland-plus really installed on this machine.
            env = dict(os.environ, PATH=f"{d}:/usr/bin:/bin", HOME=d, HALCYON_HYPRLAND_PATHS="")
            return subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env, check=False)

    def test_old_and_new_builds_found(self):
        old = self.detect(OLD_PLUS)
        self.assertEqual(old.returncode, 0, old.stderr)
        self.assertIn("7dd6020", old.stdout)
        self.assertIn("0.56.2", old.stdout)
        new = self.detect(NEW_PLUS)
        self.assertIn("42102df", new.stdout)

    def test_stock_is_not_plus(self):
        self.assertNotEqual(self.detect(STOCK).returncode, 0)


if __name__ == "__main__":
    unittest.main()


class SlowShutdownTest(unittest.TestCase):
    """Shutting down and logging out took two minutes: processes left in Halcyon's units (KillMode=process) waited
    for user@.service's stop timeout. And every wake-up dropped the network up to three times."""

    HALCYON = HALCYON
    UNITS = ROOT / "dots/.config/systemd/user"

    def test_shell_apps_are_asked_to_quit_when_the_session_ends(self):
        unit = (self.UNITS / "halcyon-quickshell.service").read_text()
        self.assertIn("KillMode=process", unit, "a shell restart still keeps its apps")
        self.assertIn("ExecStopPost=%h/.config/hypr/hyprland/halcyon/session-end", unit)
        import subprocess, tempfile, time
        script = self.HALCYON / "session-end"
        with tempfile.TemporaryDirectory() as tmp:
            polite = subprocess.Popen(["sleep", "60"])
            stubborn = subprocess.Popen(["sh", "-c", "trap '' TERM; while :; do sleep 0.1; done"])
            procs = Path(tmp, "procs")

            def write():
                # Replaced whole, as a cgroup's list never reads empty halfway through a change.
                tmp_file = procs.with_suffix(".tmp")
                tmp_file.write_text("".join(f"{p.pid}\n" for p in (polite, stubborn) if p.poll() is None))
                tmp_file.replace(procs)
            write()
            env = {"PATH": "/usr/bin:/bin", "HALCYON_CGROUP_PROCS": str(procs)}
            subprocess.run(["sh", str(script)], env={**env, "HALCYON_SESSION_STATE": "running"}, check=True)
            self.assertIsNone(polite.poll(), "not when only the shell restarts")
            runner = subprocess.Popen(["sh", str(script)], env={**env, "HALCYON_SESSION_STATE": "stopping"})
            start = time.monotonic()
            while runner.poll() is None and time.monotonic() - start < 15:
                write()
                time.sleep(0.2)
            self.assertEqual(polite.wait(2), -15, "asked to quit (SIGTERM)")
            self.assertEqual(stubborn.wait(2), -9, "one that will not is stopped")
            self.assertLess(time.monotonic() - start, 8, "seconds, not systemd's two minutes")

    def test_resume_watcher_stops_whole(self):
        unit = (self.UNITS / "halcyon-resume.service").read_text()
        self.assertNotIn("\nKillMode=process", unit, "its dbus-monitor must not outlive it")
        resume = (self.HALCYON / "resume").read_text()
        self.assertIn("systemd-run --user", resume, "helpers that must outlive it get their own units")
        self.assertNotIn("setsid polychromatic-tray-applet", resume)

    def test_waking_up_does_not_drop_a_working_network(self):
        resume = (self.HALCYON / "resume").read_text()
        body = resume.split("restart_network_if_down() {")[1].split("\n}\n")[0]
        self.assertLess(body.index("network_up && return 0"), body.index("nmcli networking off"),
                        "cycled only when it did not come back by itself")
        hook = (self.HALCYON / "sleep-hook").read_text()
        self.assertIn('[ "$own_hook" = no ]', hook, "no second driver reload where the distribution has its own hook")
