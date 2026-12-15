"""halcyon/shell-guard: one desktop shell at a time, and a frozen one is restarted; and the ii -> Hal rename. Run:
python3 -m unittest discover -s tests"""

import importlib.machinery
import importlib.util
import signal
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HALCYON = ROOT / "dots/.config/hypr/hyprland/halcyon"
UNITS = ROOT / "dots/.config/systemd/user"
QS = ROOT / "dots/.config/quickshell"


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


guard = load("halcyon_shell_guard", HALCYON / "shell-guard")
theme = load("halcyon_theme_guard", HALCYON / "halcyon-theme")


def instance(pid, name):
    return {"pid": pid, "config_path": f"/home/u/.config/quickshell/{name}/shell.qml"}


class TakeoverTest(unittest.TestCase):
    def takeover(self, me, folder, listed, main):
        stopped, ran, killed = [], [], []
        with unittest.mock.patch.object(guard, "instances", return_value=listed), \
                unittest.mock.patch.object(guard, "main_pid", return_value=main), \
                unittest.mock.patch.object(guard, "stop", side_effect=lambda pids: stopped.extend(pids)), \
                unittest.mock.patch.object(guard, "run", side_effect=lambda c, timeout=10: ran.append(c)), \
                unittest.mock.patch.object(guard.os, "kill", side_effect=lambda pid, sig: killed.append((pid, sig))):
            guard.takeover(me, folder)
        return stopped, ran, killed

    def test_the_units_shell_replaces_older_ones(self):
        stopped, ran, killed = self.takeover(20, "/c/quickshell/Hal", [instance(10, "Hal"), instance(20, "Hal")], 20)
        self.assertEqual((stopped, ran, killed), ([10], [], []))

    def test_the_old_name_ii_is_the_same_shell(self):
        stopped, _, _ = self.takeover(20, "/c/quickshell/Hal", [instance(10, "ii"), instance(20, "Hal")], 20)
        self.assertEqual(stopped, [10])

    def test_other_shells_are_left_alone(self):
        stopped, ran, killed = self.takeover(20, "/c/quickshell/Hal",
                                             [instance(10, "Summit"), instance(11, "MacShell"), instance(20, "Hal")], 20)
        self.assertEqual((stopped, ran, killed), ([], [], []))

    def test_started_by_hand_it_restarts_the_unit_and_quits(self):
        # `qs -c ii` typed while the unit's shell is frozen: no second shell, the unit's is restarted.
        stopped, ran, killed = self.takeover(30, "/c/quickshell/ii", [instance(10, "Hal"), instance(30, "ii")], 10)
        self.assertEqual(stopped, [])
        self.assertEqual(ran, [["systemctl", "--user", "restart", "--no-block", "halcyon-quickshell.service"]])
        self.assertEqual(killed, [(30, signal.SIGTERM)])

    def test_without_the_unit_the_newest_wins(self):
        stopped, ran, _ = self.takeover(30, "/c/quickshell/Summit", [instance(10, "Summit"), instance(30, "Summit")], 0)
        self.assertEqual((stopped, ran), ([10], []))


class WatchTest(unittest.TestCase):
    def watch(self, answers, runtime):
        killed = []
        with unittest.mock.patch.object(guard, "running_unit", return_value="halcyon-quickshell.service"), \
                unittest.mock.patch.object(guard, "main_pid", return_value=42), \
                unittest.mock.patch.object(guard, "answers", return_value=answers), \
                unittest.mock.patch.object(guard, "alive", return_value=False), \
                unittest.mock.patch.object(guard, "RUNTIME", runtime), \
                unittest.mock.patch.object(guard, "STATE", runtime / "state"), \
                unittest.mock.patch.object(guard.time, "sleep"), \
                unittest.mock.patch.object(guard.os, "kill", side_effect=lambda pid, sig: killed.append((pid, sig))):
            guard.watch()
        return killed

    def test_one_miss_is_forgiven_two_restart_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            self.assertEqual(self.watch(False, runtime), [])
            self.assertEqual(self.watch(False, runtime), [(42, signal.SIGABRT)])
            self.assertIn("pid 42 stopped answering", (runtime / "state/shell-hangs.log").read_text())

    def test_an_answer_resets_the_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            self.watch(False, runtime)
            self.watch(True, runtime)
            self.assertEqual(self.watch(False, runtime), [])


class UnitsTest(unittest.TestCase):
    def test_a_frozen_shell_is_killed_quickly_on_restart(self):
        for unit in ("halcyon-quickshell.service", "halcyon-summit.service", "halcyon-macshell.service"):
            self.assertIn("TimeoutStopSec=4", (UNITS / unit).read_text(), unit)

    def test_the_timer_runs_the_watch(self):
        self.assertIn("shell-guard watch", (UNITS / "halcyon-shell-guard.service").read_text())
        self.assertIn("OnUnitActiveSec=15s", (UNITS / "halcyon-shell-guard.timer").read_text())
        self.assertIn("halcyon-shell-guard.timer", (HALCYON / "init.lua").read_text())

    def test_the_shells_take_over_at_start(self):
        for shell in ("Hal", "Summit"):
            text = (QS / shell / "shell.qml").read_text()
            self.assertIn('exec "$g" takeover "$1" "$2"', text, shell)
            self.assertIn("String(Quickshell.processId), Quickshell.shellDir", text, shell)


class RenameTest(unittest.TestCase):
    def test_the_config_is_called_hal(self):
        self.assertTrue((QS / "Hal/shell.qml").is_file())
        self.assertFalse((QS / "ii/shell.qml").exists())  # an older checkout may keep the shapes folder
        self.assertIn("qs -c Hal", (UNITS / "halcyon-quickshell.service").read_text())
        self.assertIn('hl.env("qsConfig", "Hal")', (ROOT / "dots/.config/hypr/hyprland/variables.lua").read_text())

    def test_an_old_ii_copy_is_moved_aside_and_linked(self):
        with tempfile.TemporaryDirectory() as tmp:
            config, state = Path(tmp, "config"), Path(tmp, "state")
            (config / "quickshell/Hal").mkdir(parents=True)
            (config / "quickshell/Hal/shell.qml").write_text("// new")
            (config / "quickshell/ii").mkdir()
            (config / "quickshell/ii/shell.qml").write_text("// old")
            self.assertTrue(theme.migrate_quickshell_name(config, state))
            old = config / "quickshell/ii"
            self.assertTrue(old.is_symlink())
            self.assertEqual((old / "shell.qml").read_text(), "// new")
            self.assertEqual((state / "old-quickshell-ii/shell.qml").read_text(), "// old")
            self.assertFalse(theme.migrate_quickshell_name(config, state))  # once

    def test_nothing_happens_before_hal_is_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)
            (config / "quickshell/ii").mkdir(parents=True)
            self.assertFalse(theme.migrate_quickshell_name(config, Path(tmp, "state")))
            self.assertFalse((config / "quickshell/ii").is_symlink())


if __name__ == "__main__":
    unittest.main()
