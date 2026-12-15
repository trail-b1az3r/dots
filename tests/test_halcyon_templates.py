"""Shattered Glass and Fractured Glass are templates now: not offered as themes, but their features stay (a theme of
your own made from one keeps its glass, shaders and look). Run: python3 -m unittest discover -s tests"""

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
II = ROOT / "dots/.config/quickshell/Hal"

_loader = importlib.machinery.SourceFileLoader("halcyon_theme_templates", str(HALCYON / "halcyon-theme"))
_spec = importlib.util.spec_from_loader("halcyon_theme_templates", _loader)
theme = importlib.util.module_from_spec(_spec)
_loader.exec_module(theme)


class TemplateTests(unittest.TestCase):
    def test_not_offered_but_still_there(self):
        self.assertNotIn("shattered-glass", theme.theme_ids())
        self.assertNotIn("fractured-glass", theme.theme_ids())
        self.assertEqual(theme.template_ids(), ["fractured-glass", "shattered-glass"])
        # Someone on one of them keeps it working.
        self.assertEqual(theme.load("shattered-glass")["name"], "Shattered Glass")
        # The features they used are all still shipped.
        for path in ("themes/shaders/shattered-glass.frag", "themes/shaders/liquid-glass.frag",
                     "themes/wallpapers/shattered-glass.jpg", "themes/wallpapers/fractured-glass.jpg"):
            self.assertTrue((HALCYON / path).is_file(), path)
        self.assertNotIn('"shattered-glass"', (II / "modules/settings/HalcyonConfig.qml").read_text())

    def test_a_theme_of_your_own_from_one_keeps_its_look(self):
        with tempfile.TemporaryDirectory() as tmp:
            with unittest.mock.patch.object(theme, "USER_THEMES_DIR", Path(tmp)), \
                    unittest.mock.patch.object(theme, "active", return_value=None):
                self.assertEqual(theme.cmd_custom(["new", "--from", "shattered-glass", "My", "glass"]), 0)
                made = json.loads((Path(tmp) / "custom-1.json").read_text())
                self.assertEqual(made["name"], "My glass")
                self.assertEqual(made["look"], "shattered-glass")
                self.assertTrue(made["effects"]["screen_shader"].endswith("shaders/shattered-glass.frag"))
                self.assertEqual(theme.validate("custom-1", made), [])
                # No base: the active theme, else HyperNeo.
                self.assertEqual(theme.cmd_custom(["new"]), 0)
                self.assertEqual(json.loads((Path(tmp) / "custom-2.json").read_text())["look"], "hyperneo")

    def test_the_shell_dresses_in_the_look(self):
        appearance = (II / "modules/common/Appearance.qml").read_text()
        self.assertIn("readonly property string halcyonLook:", appearance)
        self.assertIn('property string look: ""', (II / "modules/common/Config.qml").read_text())
        source = (HALCYON / "halcyon-theme").read_text()
        self.assertEqual(source.count('set_shell_value("halcyon.look", theme.get("look", ""))'), 2)
        self.assertIn('set_shell_value("halcyon.look", "")', source)
        for rel in ("modules/ii/dock/Dock.qml", "modules/ii/bar/BarGroup.qml", "modules/ii/background/widgets/ThemeLook.qml"):
            text = (II / rel).read_text()
            self.assertIn("Appearance.halcyonLook", text, rel)
            self.assertNotIn("halcyon.theme", text, rel)


if __name__ == "__main__":
    unittest.main()
