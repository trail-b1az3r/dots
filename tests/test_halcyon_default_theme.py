"""The Default theme: illogical-impulse as it comes. Run: python3 -m unittest discover -s tests"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HALCYON = ROOT / "dots/.config/hypr/hyprland/halcyon"

_loader = importlib.machinery.SourceFileLoader("halcyon_theme_default", str(HALCYON / "halcyon-theme"))
_spec = importlib.util.spec_from_loader("halcyon_theme_default", _loader)
theme = importlib.util.module_from_spec(_spec)
_loader.exec_module(theme)


class DefaultThemeTests(unittest.TestCase):
    def test_it_is_a_valid_stock_theme(self):
        data = theme.load("default")
        self.assertTrue(data["stock"])
        self.assertEqual(data["shell_config"], {"appearance.transparency.enable": False})
        # Upstream's window style (dots/.config/hypr/hyprland/general.lua), for the picker.
        self.assertEqual((data["hyprland"]["rounding"], data["hyprland"]["gaps_in"], data["hyprland"]["gaps_out"]), (18, 4, 5))

    def test_applying_it_follows_the_wallpaper_and_writes_no_window_style(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            switchwall = tmp / "switchwall.sh"
            switchwall.write_text("#!/bin/sh\n")
            calls = []
            patches = {
                "SWITCHWALL": switchwall, "APPLY_LOG": tmp / "log", "ACTIVE_FILE": tmp / "active",
                "THEME_LUA": tmp / "theme.lua", "SCREEN_SHADER": tmp / "shader.frag",
                "run": lambda argv: calls.append(("run", argv)),
                "leave_theme": lambda: calls.append(("leave",)),
                "active": lambda: "hyperneo",
                "run_switch_rules": lambda *a: None, "theme_icons": lambda *a: calls.append(("icons", a)),
                "apply_shell_config": lambda t: calls.append(("shell_config", t["shell_config"])),
                "set_shell_value": lambda k, v: calls.append(("value", k, v)),
                "reload_hyprland": lambda: calls.append(("reload",)),
                "set_desktop_shell": lambda name, *a: calls.append(("shell", name)),
                "update_browsers": lambda: None, "notify": lambda *a: None,
            }
            (tmp / "theme.lua").write_text("-- an earlier theme's\n")
            with unittest.mock.patch.multiple(theme, **patches):
                self.assertEqual(theme.cmd_apply(["default"]), 0)
                # Re-rendering the window style (Settings, effects) never brings a theme.lua back for it.
                self.assertEqual(theme.write_window_style("default", theme.load("default")), ("off", False))
            self.assertIn(("leave",), calls)
            switch = [c for c in calls if c[0] == "run"]
            self.assertEqual(len(switch), 1)
            self.assertIn("clear", switch[0][1])          # colours from the wallpaper again
            self.assertNotIn("--image", switch[0][1])     # the wallpaper stays
            self.assertIn(("shell", "Hal"), calls)
            self.assertIn(("value", "halcyon.theme", "default"), calls)
            self.assertEqual((tmp / "active").read_text().strip(), "default")
            self.assertFalse((tmp / "theme.lua").exists())


if __name__ == "__main__":
    unittest.main()
