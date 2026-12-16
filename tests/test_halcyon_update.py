"""The Halcyon updater (halcyon/update) against a real git "upstream" in a temporary folder, from each way an install
can be: a clone on main, on another branch, a detached checkout, one with no upstream set, one with local edits, and a
release archive (no git at all). notify-send is a stand-in that logs what it was asked to show.
Run: python3 -m unittest discover -s tests"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPDATE = ROOT / "dots/.config/hypr/hyprland/halcyon/update"
THEME = ROOT / "dots/.config/hypr/hyprland/halcyon/halcyon-theme"

# A stand-in hyprctl-lite: `install update --check` answers as PLUS_RC and PLUS_SAYS say; anything else is logged.
LITE = """#!/bin/bash
if [[ "$*" == "install update --check" ]]; then
    echo "$PLUS_SAYS"
    exit "$PLUS_RC"
fi
echo "$*" >> "$PLUS_LOG"
"""

NOTIFY = """#!/bin/sh
# Logs each notification as one JSON line; answers "apply" to an "Update now" action when ANSWER_APPLY is set.
python3 - "$@" <<'EOF' >> "$NOTIFY_LOG"
import json, sys
print(json.dumps(sys.argv[1:]))
EOF
case "$*" in *--wait*) [ -n "${ANSWER_APPLY:-}" ] && echo apply ;; esac
exit 0
"""


def git(cwd, *args, check=True):
    done = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=False,
                          env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                               "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": "/dev/null"})
    if check and done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout.strip()


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "needs git and bash")
class UpdaterTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.home = self.tmp / "home"
        self.state = self.home / ".local/state/halcyon"
        self.state.mkdir(parents=True)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        (self.bin / "notify-send").write_text(NOTIFY)
        (self.bin / "notify-send").chmod(0o755)
        for name in ("systemctl", "hyprctl", "pgrep"):   # nothing to reload in a test
            (self.bin / name).write_text("#!/bin/sh\nexit 1\n")
            (self.bin / name).chmod(0o755)
        self.notify_log = self.tmp / "notify.log"
        # sudo, setsid and a terminal that just run what they are given, so the hyprland-plus step can be followed.
        for name, body in (("sudo", 'exec "$@"'), ("setsid", '[ "$1" = -f ] && shift; exec "$@"'),
                           ("kitty", 'exec "$@" </dev/null')):
            (self.bin / name).write_text(f"#!/bin/sh\n{body}\n")
            (self.bin / name).chmod(0o755)
        self.lite = self.tmp / "hyprctl-lite"     # not there unless a test writes it: hyprland-plus not installed
        self.plus_log = self.tmp / "plus.log"
        self.plus = {"PLUS_RC": "0", "PLUS_SAYS": "hyprland-plus is up to date (abc123456)."}

        # The upstream: a work tree we commit to, pushed to a bare repository the installs clone.
        self.upstream = self.tmp / "upstream.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.upstream))
        self.work = self.tmp / "work"
        git(self.tmp, "clone", "-q", str(self.upstream), str(self.work))
        git(self.work, "checkout", "-q", "-b", "main")
        self.commit({"dots/.config/halcyon-test/a.txt": "one\n", "README.md": "hi\n"}, "first")
        self.first = git(self.work, "rev-parse", "HEAD")

    # --- helpers --------------------------------------------------------------------------------------------------

    def commit(self, files, message):
        for rel, text in files.items():
            path = self.work / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        git(self.work, "add", "-A")
        git(self.work, "commit", "-q", "-m", message)
        git(self.work, "push", "-q", "origin", "HEAD:main")

    def clone(self, name="halcyon"):
        repo = self.tmp / name
        git(self.tmp, "clone", "-q", str(self.upstream), str(repo))
        (self.state / "repo").write_text(f"{repo}\n")
        # Match ./setup install: this checkout and its current files are registered.
        (self.state / "installed").write_text(git(repo, "rev-parse", "HEAD") + "\n")
        # As ./setup install leaves it: the files are in $HOME too.
        dest = self.home / ".config/halcyon-test/a.txt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(repo / "dots/.config/halcyon-test/a.txt", dest)
        return repo

    def run_update(self, *args, answer_apply=False):
        env = {**os.environ, "HOME": str(self.home), "XDG_STATE_HOME": str(self.home / ".local/state"), "XDG_CACHE_HOME": str(self.home / ".cache"),
               "PATH": f"{self.bin}:{os.environ['PATH']}", "NOTIFY_LOG": str(self.notify_log),
               "HALCYON_REMOTE": str(self.upstream), "GIT_CONFIG_GLOBAL": "/dev/null",
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        env.update({"HALCYON_HYPRCTL_LITE": str(self.lite), "PLUS_LOG": str(self.plus_log), "TERMINAL": "kitty",
                    **self.plus})
        if answer_apply:
            env["ANSWER_APPLY"] = "1"
        return subprocess.run(["bash", str(UPDATE), *args], capture_output=True, text=True, env=env, timeout=60,
                              stdin=subprocess.DEVNULL)

    def plus_waiting(self):
        self.lite.write_text(LITE)
        self.plus = {"PLUS_RC": "10", "PLUS_SAYS": "An update is waiting: installed abc123456, main is at def456789."}

    def notifications(self):
        if not self.notify_log.exists():
            return []
        return [json.loads(line) for line in self.notify_log.read_text().splitlines()]

    def titles(self):
        """Each notification's title: the first argument that isn't an option or an option's value."""
        titles = []
        for argv in self.notifications():
            rest = list(argv)
            while rest and rest[0].startswith("-"):
                option = rest.pop(0)
                if option in ("-a", "-i", "-A", "-u", "-t", "-c", "-h") and rest:
                    rest.pop(0)
            titles.append(rest[0] if rest else "")
        return titles

    def home_file(self):
        return (self.home / ".config/halcyon-test/a.txt").read_text()

    def waiting(self):
        path = self.state / "update-available"
        return path.read_text().strip() if path.exists() else None

    # --- check ----------------------------------------------------------------------------------------------------

    def test_on_main_a_new_commit_is_announced_once(self):
        self.clone()
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        self.assertEqual(self.run_update("check").returncode, 0)
        self.assertEqual(self.waiting(), "1")
        self.assertEqual(self.titles(), ["Halcyon update available"])
        self.run_update("check")
        self.assertEqual(len(self.notifications()), 1, "the same commits are announced once")

    def test_another_branch_still_hears_about_main(self):
        repo = self.clone()
        git(repo, "checkout", "-q", "-b", "trying-something")
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        self.run_update("check")
        self.assertEqual(self.waiting(), "1")
        self.assertEqual(self.titles(), ["Halcyon update available"])

    def test_a_detached_checkout_and_no_upstream_still_hear_about_main(self):
        repo2 = self.clone("halcyon2")
        git(repo2, "branch", "-q", "--unset-upstream")
        repo = self.clone()
        git(repo, "checkout", "-q", "--detach")
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        self.run_update("check")
        self.assertEqual(self.waiting(), "1")
        (self.state / "repo").write_text(f"{repo2}\n")
        (self.state / "update-seen").unlink(missing_ok=True)
        (self.state / "update-available").unlink(missing_ok=True)
        done = self.run_update("check")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.waiting(), "1")

    def test_up_to_date_says_nothing(self):
        self.clone()
        self.run_update("check")
        self.assertIsNone(self.waiting())
        self.assertEqual(self.notifications(), [])

    def test_update_now_on_the_notification_applies_it(self):
        self.clone()
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        self.run_update("check", answer_apply=True)
        self.assertEqual(self.home_file(), "two\n")
        self.assertIn("Halcyon updated", self.titles())

    # --- apply ----------------------------------------------------------------------------------------------------

    def test_apply_reloads_hyprland_and_restarts_quickshell(self):
        self.clone()
        reload_log = self.tmp / "reload.log"
        (self.bin / "pgrep").write_text("#!/bin/sh\nexit 0\n")
        (self.bin / "hyprctl").write_text(f"#!/bin/sh\necho hyprland-reload >> '{reload_log}'\n")
        (self.bin / "systemctl").write_text(
            f"""#!/bin/sh
if [ "$3" = is-active ]; then exit 0; fi
echo "$*" >> '{reload_log}'
"""
        )
        for name in ("pgrep", "hyprctl", "systemctl"):
            (self.bin / name).chmod(0o755)
        self.commit({
            "dots/.config/hypr/halcyon-test.conf": "hyprland config\\n",
            "dots/.config/quickshell/halcyon-test.qml": "quickshell config\\n",
        }, "Desktop config update")
        done = self.run_update("apply", "halcyon")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        actions = reload_log.read_text()
        self.assertIn("hyprland-reload", actions)
        self.assertIn("--user restart halcyon-quickshell.service", actions)

    def test_apply_replaces_files_instead_of_rewriting_them(self):
        # A running script (the updater itself) must keep its old copy: rewriting it in place makes bash read new
        # bytes at its old offset and fail with a syntax error.
        self.clone()
        dest = self.home / ".config/halcyon-test/a.txt"
        before = dest.stat().st_ino
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        done = self.run_update("apply", "halcyon")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(dest.read_text(), "two\n")
        self.assertNotEqual(dest.stat().st_ino, before)
        self.assertEqual(list(dest.parent.glob("*.halcyon-new")), [])

    def test_wifi_dialog_imports_qtquick_controls(self):
        dialog = ROOT / "dots/.config/quickshell/Hal/modules/ii/sidebarRight/wifiNetworks/WifiDialog.qml"
        source = dialog.read_text()
        self.assertIn("import QtQuick.Controls", source)
        self.assertIn("Flickable {", source)
        self.assertIn("TextEdit {", source)

    def test_apply_copies_the_changed_files(self):
        self.clone()
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n", "dots/.config/halcyon-test/new.txt": "new\n"}, "Two")
        done = self.run_update("apply")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.home_file(), "two\n")
        self.assertEqual((self.home / ".config/halcyon-test/new.txt").read_text(), "new\n")
        self.assertIsNone(self.waiting())

    def test_apply_from_another_branch_goes_back_to_main(self):
        repo = self.clone()
        git(repo, "checkout", "-q", "-b", "trying-something")
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        done = self.run_update("apply")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(git(repo, "branch", "--show-current"), "main")
        self.assertEqual(self.home_file(), "two\n")

    def test_apply_keeps_local_edits_in_the_repository(self):
        repo = self.clone()
        (repo / "README.md").write_text("my notes\n")
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        done = self.run_update("apply")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.home_file(), "two\n")
        self.assertEqual((repo / "README.md").read_text(), "my notes\n")

    def test_a_failure_is_shown_not_just_printed(self):
        repo = self.clone()
        # main has a commit upstream doesn't, and upstream moved on: no fast-forward.
        (repo / "README.md").write_text("mine\n")
        git(repo, "commit", "-q", "-am", "mine")
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        done = self.run_update("apply")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("Halcyon update failed", self.titles())
        self.assertTrue((self.state / "update-error").read_text().strip())

    def test_a_release_archive_install_updates_too(self):
        # An archive is the tree without .git: what was released, here the first commit.
        archive = self.tmp / "halcyon-1.0.0"
        git(self.tmp, "clone", "-q", str(self.upstream), str(archive))
        shutil.rmtree(archive / ".git")
        (self.state / "repo").write_text(f"{archive}\n")
        dest = self.home / ".config/halcyon-test/a.txt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("one\n")
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")

        done = self.run_update("check")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.titles(), ["Halcyon update available"])
        done = self.run_update("apply")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.home_file(), "two\n")
        self.assertEqual(git(archive, "branch", "--show-current"), "main", "it is a clone from now on")
        self.commit({"dots/.config/halcyon-test/a.txt": "three\n"}, "Three")
        self.assertEqual(self.run_update("apply").returncode, 0)
        self.assertEqual(self.home_file(), "three\n")

    def test_manual_install_bootstraps_and_first_syncs_without_setup(self):
        # Frontline/manual installs have no repo marker because ./setup install
        # was never run. The updater should initialize itself and offer a sync.
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        checked = self.run_update("check")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertTrue((self.state / "repo").is_file())
        self.assertEqual(self.waiting(), "1")
        self.assertIn("first updater sync", checked.stdout)
        applied = self.run_update("apply", "halcyon")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        self.assertEqual(self.home_file(), "two\n")
        self.assertTrue((self.state / "installed").is_file())
        self.assertIsNone(self.waiting())

    def test_status_only_reports(self):
        done = self.run_update("status")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("folder:", done.stdout)
        self.assertIn("updates waiting: initial sync required", done.stdout)
        self.assertEqual(self.notifications(), [])

    def test_status_says_where_it_stands(self):
        self.clone()
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        self.run_update("check")
        out = self.run_update("status").stdout
        self.assertIn("updates waiting: 1", out)
        self.assertIn("branch", out)


    # --- hyprland-plus ---------------------------------------------------------------------------------------------

    def test_apply_updates_hyprland_plus_in_a_terminal_when_its_branch_moved_on(self):
        self.clone()
        self.plus_waiting()
        done = self.run_update("apply")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.plus_log.read_text(), "install update\n", "built with hyprctl-lite, through sudo")
        self.assertIn("Updating hyprland-plus", self.titles())

    def test_apply_halcyon_leaves_hyprland_plus_alone(self):
        self.clone()
        self.plus_waiting()
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        self.assertEqual(self.run_update("apply", "halcyon").returncode, 0)
        self.assertEqual(self.home_file(), "two\n")
        self.assertFalse(self.plus_log.exists())

    def test_apply_hyprland_plus_alone(self):
        self.clone()
        self.plus_waiting()
        self.commit({"dots/.config/halcyon-test/a.txt": "two\n"}, "Two")
        self.assertEqual(self.run_update("apply", "hyprland-plus").returncode, 0)
        self.assertEqual(self.home_file(), "one\n", "Halcyon's files are not touched")
        self.assertEqual(self.plus_log.read_text(), "install update\n")

    def test_an_up_to_date_hyprland_plus_is_not_built(self):
        self.clone()
        self.lite.write_text(LITE)
        out = self.run_update("apply").stdout
        self.assertIn("hyprland-plus is up to date", out)
        self.assertFalse(self.plus_log.exists())

    def test_check_lights_the_button_for_a_hyprland_plus_update_once(self):
        self.clone()
        self.plus_waiting()
        self.run_update("check")
        self.assertEqual(self.waiting(), "1")
        self.assertIn("hyprland-plus update available", self.titles())
        self.run_update("check")
        self.assertEqual(self.titles().count("hyprland-plus update available"), 1)

    # --- Quickshell and Qt ---------------------------------------------------------------------------------------

    def fake_quickshell(self, compatible):
        """quickshell's compat check, pacman (Qt 6.12.1, our quickshell package installed) and makepkg, logged."""
        self.qs_log = self.tmp / "qs.log"
        (self.bin / "quickshell").write_text(f"#!/bin/sh\n[ \"$1\" = --private-check-compat ] && exit {0 if compatible else 1}\nexit 0\n")
        (self.bin / "pacman").write_text("#!/bin/sh\ncase \"$2\" in qt6-base) echo 'qt6-base 6.12.1-1';; "
                                         "illogical-impulse-quickshell-git) echo 'illogical-impulse-quickshell-git 0.1.0.r1-11';; "
                                         "*) exit 1;; esac\n")
        (self.bin / "makepkg").write_text(f"#!/bin/sh\necho \"makepkg $* in $(pwd) TMPDIR=$TMPDIR\" >> {self.qs_log}\n"
                                          f"ls >> {self.qs_log}\n")
        for name in ("quickshell", "pacman", "makepkg"):
            (self.bin / name).chmod(0o755)

    def test_a_quickshell_built_for_another_qt_is_rebuilt(self):
        self.fake_quickshell(compatible=False)
        repo = self.clone()
        (repo / "sdata/dist-arch/illogical-impulse-quickshell-git").mkdir(parents=True)
        recipe = repo / "sdata/dist-arch/illogical-impulse-quickshell-git"
        (recipe / "PKGBUILD").write_text("pkgname=x\n")
        (recipe / "quickshell-check.hook").write_text("[Trigger]\n")
        # What ./setup's own build leaves beside the recipe: none of it may be copied.
        for leftover in ("src/debug", "pkg/x/usr/src/debug", "quickshell/.git"):
            (recipe / leftover).mkdir(parents=True)
        (recipe / "x-1-1-x86_64.pkg.tar.zst").write_text("old package\n")
        done = self.run_update("apply", "halcyon")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("rebuilding it for Qt 6.12.1-1", done.stdout)
        log = self.qs_log.read_text()
        work = self.home / ".cache/halcyon/quickshell-build"
        self.assertIn(f"makepkg -Afsic --noconfirm in {work} TMPDIR={work}/tmp", log)   # on disk, not in /tmp
        self.assertEqual(sorted(p.name for p in work.iterdir()), ["PKGBUILD", "quickshell-check.hook", "tmp"])

    def test_a_quickshell_that_matches_qt_is_left_alone(self):
        self.fake_quickshell(compatible=True)
        self.clone()
        done = self.run_update("apply", "halcyon")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(self.qs_log.exists())
        self.assertNotIn("Quickshell:", done.stdout)

    def test_status_names_hyprland_plus(self):
        self.clone()
        self.plus_waiting()
        self.assertIn("hyprland-plus:   An update is waiting", self.run_update("status").stdout)

    def test_halcyon_update_is_a_command(self):
        # `halcyon update apply` used to answer "unknown command 'update'".
        self.clone()
        env = {**os.environ, "HOME": str(self.home), "XDG_STATE_HOME": str(self.home / ".local/state"), "XDG_CACHE_HOME": str(self.home / ".cache"),
               "PATH": f"{self.bin}:{os.environ['PATH']}", "HALCYON_HYPRCTL_LITE": str(self.lite)}
        done = subprocess.run([sys.executable, str(THEME), "update"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("folder:", done.stdout)
        self.assertIn("hyprland-plus:   not installed", done.stdout)


class TimerTest(unittest.TestCase):
    def test_the_timer_can_run_it(self):
        # It was committed without its executable bit, so the timer's ExecStart failed with "Permission denied" and
        # no check ever ran. It is executable now, and run through bash anyway, for copies installed before.
        mode = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-s", str(UPDATE)], capture_output=True,
                              text=True, check=False).stdout.split(" ")[0]
        if mode:
            self.assertEqual(mode, "100755")
        unit = (ROOT / "dots/.config/systemd/user/halcyon-update.service").read_text()
        self.assertIn("ExecStart=/bin/bash %h/.config/hypr/hyprland/halcyon/update check", unit)

    def test_checks_hourly_and_login_turns_the_timer_on(self):
        timer = (ROOT / "dots/.config/systemd/user/halcyon-update.timer").read_text()
        self.assertIn("OnUnitActiveSec=1h", timer)
        init = (ROOT / "dots/.config/hypr/hyprland/halcyon/init.lua").read_text()
        self.assertIn("enable --now halcyon-update.timer", init)


if __name__ == "__main__":
    unittest.main()
