"""Protection (`sudo halcyon protection`): the aiblock plugin is built, loaded and unloaded to match a choice only root
can change, against a stand-in hyprctl, make and pkg-config. Run: python3 -m unittest discover -s tests"""

import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HALCYON = ROOT / "dots/.config/hypr/hyprland/halcyon"
spec = importlib.util.spec_from_file_location("halcyon_protection", HALCYON / "halcyon_protection.py")
protection = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protection)
LUA = shutil.which("lua") or shutil.which("lua5.4")


class ProtectionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root / "etc/halcyon/protection"
        self.data = self.root / "share"
        self.log = self.root / "calls"
        self.loaded = self.root / "loaded"
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        # Hyprland: a reload loads the plugin when protection.lua would (the choice is on and the plugin is built).
        (bin_dir / "hyprctl").write_text(f"""#!/bin/sh
echo "hyprctl $*" >> {self.log}
case "$*" in
  "-j version") echo '{{"tag": "v0.57.0", "commit": "abc123"}}' ;;
  "-j plugin list") if [ -f {self.loaded} ]; then echo '[{{"name": "aiblock"}}]'; else echo '[]'; fi ;;
  reload) [ -f {self.root}/by-hand ] && exit 0; if grep -qx on {self.state} 2>/dev/null && [ -f {self.data}/aiblock/aiblock.so ]; then touch {self.loaded};
          else rm -f {self.loaded}; fi ;;
  "plugin load"*) touch {self.loaded} ;;
  "plugin unload"*) rm -f {self.loaded} ;;
esac
""")
        (bin_dir / "make").write_text(f"""#!/bin/sh
echo "make $*" >> {self.log}
touch "$2/aiblock.so"
""")
        (bin_dir / "pkg-config").write_text("#!/bin/sh\nexit 0\n")
        for tool in bin_dir.iterdir():
            tool.chmod(0o755)
        home = self.root / "home"
        patches = [
            unittest.mock.patch.dict(os.environ, {"PATH": f"{bin_dir}:/usr/bin:/bin", "HYPRLAND_INSTANCE_SIGNATURE": "sig",
                                                  "XDG_RUNTIME_DIR": str(self.root / "run")}),
            unittest.mock.patch.object(protection, "STATE", self.state),
            unittest.mock.patch.object(protection, "DATA", self.data),
            unittest.mock.patch.object(protection, "CACHE", self.root / "cache"),
            unittest.mock.patch.object(protection, "AIBLOCK", self.data / "aiblock"),
            unittest.mock.patch.object(protection, "PLUGIN", self.data / "aiblock/aiblock.so"),
            unittest.mock.patch.object(protection, "STAMP", self.data / "aiblock/aiblock.so.stamp"),
            unittest.mock.patch.object(protection, "LOG", self.root / "state/protection.log"),
            unittest.mock.patch.object(protection, "NATIVE_HOSTS", home / ".mozilla/native-messaging-hosts"),
            unittest.mock.patch.object(protection, "NATIVE_MANIFEST", home / ".mozilla/native-messaging-hosts/aiblock.json"),
            unittest.mock.patch.object(protection, "ROOT_LAUNCHER", self.root / "usr/local/bin/halcyon"),
            unittest.mock.patch.object(protection, "ROOT_COPY", self.root / "usr/local/lib/halcyon/halcyon_protection.py"),
            unittest.mock.patch.object(protection, "notify", lambda *a: None),
            unittest.mock.patch.object(protection, "SYSTEM_PKGCONFIG", [self.root / "usr/share/pkgconfig"]),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def as_root(self, *argv, user=None):
        env = {"SUDO_USER": user} if user else {}
        with unittest.mock.patch.object(protection.os, "geteuid", return_value=0), \
                unittest.mock.patch.dict(os.environ, env), unittest.mock.patch.object(protection, "apply_as") as apply_as:
            if not user:
                os.environ.pop("SUDO_USER", None)
            code = protection.main(list(argv))
        return code, apply_as

    def test_root_saves_the_choice_and_bare_switches_it(self):
        self.assertFalse(protection.wanted())
        code, _ = self.as_root()
        self.assertEqual(code, 0)
        self.assertEqual(self.state.read_text(), "on\n")
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o644)
        self.as_root()
        self.assertEqual(self.state.read_text(), "off\n")
        self.as_root("on")
        self.as_root("on")
        self.assertTrue(protection.wanted())

    def test_root_hands_the_session_to_the_user_who_ran_sudo(self):
        code, apply_as = self.as_root("on", user="rayla")
        apply_as.assert_called_once_with("rayla")

    def test_root_does_not_build_or_install(self):
        for action in ("apply", "install"):
            code, apply_as = self.as_root(action)
            self.assertEqual(code, 2)
            apply_as.assert_not_called()
        self.assertFalse(self.state.exists())

    def test_apply_as_runs_the_users_own_copy_as_that_user(self):
        home = self.root / "home"
        tool = home / ".config/hypr/hyprland/halcyon/halcyon_protection.py"
        tool.parent.mkdir(parents=True)
        tool.write_text("")
        account = unittest.mock.Mock(pw_dir=str(home), pw_uid=1000)
        with unittest.mock.patch.object(protection.pwd, "getpwnam", return_value=account), \
                unittest.mock.patch.object(protection, "hyprland_signature", return_value="abc_1_2"), \
                unittest.mock.patch.object(protection.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0)
            protection.apply_as("rayla")
        argv = run.call_args.args[0]
        self.assertIn("rayla", argv[:5])
        self.assertIn("HYPRLAND_INSTANCE_SIGNATURE=abc_1_2", argv)
        self.assertIn("XDG_RUNTIME_DIR=/run/user/1000", argv)
        self.assertEqual(argv[-2:], [str(tool), "apply"])

    def test_newest_hyprland_instance(self):
        runtime = self.root / "run"
        for name in ("old", "new"):
            (runtime / "hypr" / name).mkdir(parents=True)
            (runtime / "hypr" / name / ".socket.sock").touch()
        os.utime(runtime / "hypr/old/.socket.sock", (1, 1))
        self.assertEqual(protection.hyprland_signature(runtime), "new")
        self.assertIsNone(protection.hyprland_signature(self.root / "nowhere"))

    def test_on_builds_links_and_loads(self):
        self.state.parent.mkdir(parents=True)
        self.state.write_text("on\n")
        self.assertEqual(protection.apply(quiet=True), 0)
        aiblock = self.data / "aiblock"
        self.assertTrue((aiblock / "aiblock.so").is_file())
        self.assertIn("v0.57.0 abc123", (aiblock / "aiblock.so.stamp").read_text())
        self.assertEqual((aiblock / "helper").resolve(), (HALCYON / "aiblock/helper").resolve())
        self.assertTrue((aiblock / "run.sh").resolve().samefile(HALCYON / "aiblock/helper/run.sh"))
        manifest = json.loads(protection.NATIVE_MANIFEST.read_text())
        self.assertEqual(manifest["allowed_extensions"], ["aiblock@blazeindustries.local"])
        self.assertTrue(manifest["path"].endswith("aiblock/helper/native-host.sh"))
        self.assertTrue((aiblock / "firefox/aiblock-mv2.xpi").is_file())
        self.assertTrue((aiblock / "firefox/aiblock-mv3.xpi").is_file())
        self.assertIn("hyprctl reload", self.calls())
        self.assertTrue(self.loaded.exists())
        # Again, nothing to do: no second build and no reload.
        self.log.unlink()
        protection.apply(quiet=True)
        self.assertFalse([c for c in self.calls() if c.startswith("make") or c == "hyprctl reload"])

    def headers(self, pc_dir, include, version, commit):
        pc_dir.mkdir(parents=True, exist_ok=True)
        (pc_dir / "hyprland.pc").write_text(f"prefix={include}\n\nName: Hyprland\nVersion: {version}\n")
        (include / "hyprland/src").mkdir(parents=True, exist_ok=True)
        (include / "hyprland/src/version.h").write_text(f'#pragma once\n#define GIT_COMMIT_HASH    "{commit}"\n')
        return pc_dir

    def test_headers_of_the_running_hyprland_win_over_a_stale_hyprpm_copy(self):
        stale = self.headers(self.data / "hyprpm/headersRoot/share/pkgconfig", self.data / "hyprpm/headersRoot/include", "0.56.0", "0ld")
        system = self.headers(self.root / "usr/share/pkgconfig", self.root / "usr/include", "0.57.0", "abc123")
        with unittest.mock.patch.dict(os.environ, {"PKG_CONFIG_PATH": str(stale)}):
            self.assertEqual(protection.pick_headers(), system)
            self.assertEqual(protection.pkg_config_path().split(":")[0], str(system))

    def test_hyprpm_headers_used_when_they_are_the_running_build(self):
        hyprpm = self.headers(self.data / "hyprpm/headersRoot/share/pkgconfig", self.data / "hyprpm/headersRoot/include", "0.57.0", "abc123")
        self.headers(self.root / "usr/share/pkgconfig", self.root / "usr/include", "0.56.0", "0ld")
        self.assertEqual(protection.pick_headers(), hyprpm)

    def test_installed_headers_first_when_none_match(self):
        system = self.headers(self.root / "usr/share/pkgconfig", self.root / "usr/include", "0.58.0", "new")
        self.headers(self.data / "hyprpm/headersRoot/share/pkgconfig", self.data / "hyprpm/headersRoot/include", "0.56.0", "0ld")
        self.assertEqual(protection.pick_headers(), system)

    def test_hyprland_in_path_breaks_a_version_tie(self):
        # Arch's hyprland in /usr and hyprland-plus in /usr/local (hyprctl-lite) both say 0.57.0
        self.headers(self.root / "usr/share/pkgconfig", self.root / "usr/include", "0.57.0", "arch")
        local = self.headers(self.root / "usr/local/share/pkgconfig", self.root / "usr/local/include", "0.57.0", "plus")
        with unittest.mock.patch.object(protection, "SYSTEM_PKGCONFIG", [self.root / "usr/share/pkgconfig", local]), \
                unittest.mock.patch.object(protection, "path_hyprland_prefix", lambda: self.root / "usr/local"):
            self.assertEqual(protection.pick_headers(), local)

    def test_a_hyprland_update_rebuilds(self):
        self.state.parent.mkdir(parents=True)
        self.state.write_text("on\n")
        protection.apply(quiet=True)
        (self.data / "aiblock/aiblock.so.stamp").write_text("old v0.56.0\n")
        self.log.unlink()
        protection.apply(quiet=True)
        self.assertTrue(any(c.startswith("make") for c in self.calls()))

    def test_off_unloads_and_unregisters_firefox(self):
        self.state.parent.mkdir(parents=True)
        self.state.write_text("on\n")
        protection.apply(quiet=True)
        self.state.write_text("off\n")
        self.assertEqual(protection.apply(quiet=True), 0)
        self.assertFalse(self.loaded.exists())
        self.assertFalse(protection.NATIVE_MANIFEST.exists())

    def test_off_also_unloads_a_plugin_loaded_by_hand(self):
        # Loaded with `hyprctl plugin load`, which a config reload keeps.
        self.loaded.touch()
        (self.root / "by-hand").touch()
        self.assertEqual(protection.apply(quiet=True), 0)
        self.assertIn(f"hyprctl plugin unload {protection.PLUGIN}", self.calls())
        self.assertFalse(self.loaded.exists())

    def test_a_build_that_fails_says_so(self):
        self.state.parent.mkdir(parents=True)
        self.state.write_text("on\n")
        (Path(os.environ["PATH"].split(":")[0]) / "pkg-config").write_text("#!/bin/sh\nexit 1\n")
        self.assertEqual(protection.apply(quiet=True), 1)
        self.assertFalse(self.loaded.exists())

    def test_status(self):
        info = protection.status()
        self.assertFalse(info["on"])
        self.assertFalse(info["sudo_ready"])
        self.assertFalse(info["plugin_loaded"])
        self.assertEqual(set(info), {"on", "saved_in", "sudo_ready", "plugin_built", "plugin_current", "plugin_loaded",
                                     "helper_running", "detectors_installed", "firefox_host", "firefox_extension"})

    def test_typed_without_sudo_it_asks_for_sudo(self):
        protection.ROOT_LAUNCHER.parent.mkdir(parents=True)
        protection.ROOT_LAUNCHER.touch()
        protection.ROOT_COPY.parent.mkdir(parents=True)
        protection.ROOT_COPY.touch()
        with unittest.mock.patch.object(protection.os, "geteuid", return_value=1000), \
                unittest.mock.patch.object(protection.shutil, "which", return_value="/usr/bin/sudo"), \
                unittest.mock.patch.object(protection.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0)
            protection.main(["on"])
        self.assertEqual(run.call_args.args[0], ["/usr/bin/sudo", str(protection.ROOT_LAUNCHER), "protection", "on"])

    def test_unknown(self):
        self.assertEqual(protection.main(["maybe"]), 2)


class LauncherTest(unittest.TestCase):
    """halcyon-root, the /usr/local/bin/halcyon that `sudo halcyon` finds."""

    def run_launcher(self, uid, *argv):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bin").mkdir()
            (root / "bin/id").write_text(f"#!/bin/sh\necho {uid}\n")
            (root / "bin/id").chmod(0o755)
            theme = root / "config/hypr/hyprland/halcyon/halcyon-theme"
            theme.parent.mkdir(parents=True)
            theme.write_text('#!/bin/sh\necho "theme $*"\n')
            theme.chmod(0o755)
            env = dict(os.environ, PATH=f"{root}/bin:/usr/bin:/bin", XDG_CONFIG_HOME=str(root / "config"))
            return subprocess.run(["sh", str(HALCYON / "halcyon-root"), *argv], capture_output=True, text=True,
                                  env=env, check=False)

    def test_as_root_only_protection_runs(self):
        done = self.run_launcher(0, "wifi", "fix")
        self.assertEqual(done.returncode, 2)
        self.assertIn("only runs 'protection'", done.stderr)

    def test_as_root_protection_runs_the_root_copy_isolated(self):
        text = (HALCYON / "halcyon-root").read_text()
        self.assertIn("exec python3 -I /usr/local/lib/halcyon/halcyon_protection.py", text)

    def test_as_the_user_it_is_halcyon(self):
        done = self.run_launcher(1000, "list", "--json")
        self.assertEqual(done.stdout.strip(), "theme list --json")


@unittest.skipUnless(LUA, "no lua interpreter")
class LuaTest(unittest.TestCase):
    def loads(self, state):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            choice = root / "protection"
            if state is not None:
                choice.write_text(state)
            plugin = root / "share/aiblock/aiblock.so"
            plugin.parent.mkdir(parents=True)
            plugin.touch()
            script = f"""
HOME = {json.dumps(str(root))}
HALCYON_PROTECTION_FILE = {json.dumps(str(choice))}
loaded = {{}}
hl = {{ plugin = {{ load = function(p) loaded[#loaded + 1] = p end }}, on = function() end, exec_cmd = function() end }}
function is_file_exists(p) local f = io.open(p, "r") if f then f:close() return true end return false end
dofile({json.dumps(str(HALCYON / "protection.lua"))})
print(#loaded)
"""
            done = subprocess.run([LUA, "-"], input=script, capture_output=True, text=True, check=False,
                                  env=dict(os.environ, XDG_DATA_HOME=str(root / "share")))
            self.assertEqual(done.returncode, 0, done.stderr)
            return int(done.stdout.strip())

    def test_loaded_only_while_on(self):
        self.assertEqual(self.loads("on\n"), 1)
        self.assertEqual(self.loads("off\n"), 0)
        self.assertEqual(self.loads(None), 0)

    def test_required_from_init(self):
        self.assertIn('require("hyprland.halcyon.protection")', (HALCYON / "init.lua").read_text())


if __name__ == "__main__":
    unittest.main()
