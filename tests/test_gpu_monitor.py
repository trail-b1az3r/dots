"""The bar's GPU monitor: which GPU it reads, and that it sits beside RAM, swap and CPU.
Run: python3 -m unittest discover -s tests"""

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HAL = ROOT / "dots/.config/quickshell/Hal"
SERVICE = (HAL / "services/ResourceUsage.qml").read_text(encoding="utf-8")


def detect_script():
    """findGpuProc's sh -c script, as QML joins its string pieces."""
    block = SERVICE[SERVICE.index("id: findGpuProc"):]
    block = block[block.index('command: ["sh", "-c", ') + len('command: ["sh", "-c", '):block.index("]\n")]
    return "".join(re.findall(r"'((?:[^'\\]|\\.)*)'", block))


def detect(files, nvidia=False):
    with tempfile.TemporaryDirectory() as tmp:
        drm = Path(tmp, "drm")
        drm.mkdir()
        for rel, text in files.items():
            path = drm / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        bin_dir = Path(tmp, "bin")
        bin_dir.mkdir()
        if nvidia:
            (bin_dir / "nvidia-smi").write_text("#!/bin/sh\necho 7\n")
            (bin_dir / "nvidia-smi").chmod(0o755)
        script = detect_script().replace("/sys/class/drm", str(drm))
        done = subprocess.run(["sh", "-c", script], capture_output=True, text=True,
                              env={"PATH": f"{bin_dir}:/usr/bin:/bin"}, check=False)
        return done.stdout.strip().replace(str(drm), "")


class GpuDetectionTest(unittest.TestCase):
    def test_amd_reports_busy_itself(self):
        self.assertEqual(detect({"card1/device/gpu_busy_percent": "12\n"}), "busy /card1/device/gpu_busy_percent")

    def test_intel_i915_is_read_from_its_idle_time(self):
        self.assertEqual(detect({"card0/gt/gt0/rc6_residency_ms": "100\n", "card0/power/rc6_residency_ms": "100\n"}),
                         "idle /card0/gt/gt0/rc6_residency_ms")
        self.assertEqual(detect({"card0/power/rc6_residency_ms": "100\n"}), "idle /card0/power/rc6_residency_ms")

    def test_intel_with_rc6_off_is_not_read(self):
        # RC6 off: the idle counter never moves, which would read as 100% busy for ever.
        self.assertEqual(detect({"card0/gt/gt0/rc6_residency_ms": "0\n", "card0/gt/gt0/rc6_enable": "0\n",
                                 "card0/power/rc6_residency_ms": "0\n", "card0/power/rc6_enable": "0\n"}), "")
        self.assertEqual(detect({"card0/power/rc6_residency_ms": "9\n", "card0/power/rc6_enable": "1\n"}),
                         "idle /card0/power/rc6_residency_ms")

    def test_intel_xe(self):
        self.assertEqual(detect({"card0/device/tile0/gt0/gtidle/idle_residency_ms": "5\n"}),
                         "idle /card0/device/tile0/gt0/gtidle/idle_residency_ms")

    def test_amd_before_intel_and_connectors_skipped(self):
        self.assertEqual(detect({"card0-eDP-1/device/gpu_busy_percent": "1\n",
                                 "card0/power/rc6_residency_ms": "1\n",
                                 "card1/device/gpu_busy_percent": "3\n"}), "busy /card1/device/gpu_busy_percent")

    def test_nvidia_only_without_another_gpu(self):
        self.assertEqual(detect({}, nvidia=True), "nvidia")
        self.assertEqual(detect({"card0/power/rc6_residency_ms": "1\n"}, nvidia=True), "idle /card0/power/rc6_residency_ms")

    def test_nothing_to_read(self):
        self.assertEqual(detect({}), "")


# sampleGpu's own code, run with a fake clock and counter: (ms since the last sample, what the file says, expected).
SAMPLES = """
const src = require("fs").readFileSync(process.argv[1], "utf8");
const start = src.indexOf("function sampleGpu()");
let depth = 0, end = src.indexOf("{", start);
for (let i = end; i < src.length; i++) { if (src[i] === "{") depth++; if (src[i] === "}" && --depth === 0) { end = i + 1; break; } }
const body = src.slice(src.indexOf("{", start) + 1, end - 1);
const root = { gpuKind: process.argv[2], gpuUsage: 0, previousGpuIdle: undefined };
let clock = 0, value = "";
const sample = new Function("root", "fileGpu", "Date", `with (root) { ${body} }`);
const out = [];
for (const [ms, text] of JSON.parse(process.argv[3])) {
    clock += ms; value = text;
    sample(root, { reload() {}, text: () => value }, { now: () => clock });
    out.push(Math.round(root.gpuUsage * 100));
}
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "node runs the QML function's JavaScript")
class GpuSampleTest(unittest.TestCase):
    def run_samples(self, kind, steps):
        done = subprocess.run(["node", "-e", SAMPLES, str(HAL / "services/ResourceUsage.qml"), kind, json.dumps(steps)],
                              capture_output=True, text=True, check=True)
        return json.loads(done.stdout)

    def test_intel_busy_is_the_time_not_idle(self):
        # 2.4 s idle of 3 s is 20% busy; all idle is 0%; a failed read keeps the last reading and the baseline;
        # a wrapped counter is skipped and counting starts again from it.
        self.assertEqual(self.run_samples("idle", [[0, "1000"], [3000, "3400"], [3000, ""], [3000, "8200"],
                                                   [3000, "10"], [3000, "1510"]]),
                         [0, 20, 20, 20, 20, 50])

    def test_amd_reports_its_own_percentage(self):
        self.assertEqual(self.run_samples("busy", [[0, "37\n"], [3000, ""], [3000, "100"]]), [37, 37, 100])


class GpuMonitorPlacementTest(unittest.TestCase):
    def test_beside_ram_swap_and_cpu(self):
        bar = (HAL / "modules/ii/bar/Resources.qml").read_text()
        icons = re.findall(r'iconName: "(\w+)"', bar)
        self.assertEqual(icons, ["memory", "swap_horiz", "planner_review", "developer_board"])
        self.assertIn("ResourceUsage.gpuAvailable && (Config.options.bar.resources.alwaysShowGpu", bar)
        self.assertIn("warningThreshold: Config.options.bar.resources.gpuWarningThreshold", bar)

    def test_popup_and_options(self):
        popup = (HAL / "modules/ii/bar/ResourcesPopup.qml").read_text()
        self.assertIn("visible: ResourceUsage.gpuAvailable", popup)
        self.assertIn("ResourceUsage.gpuUsage * 100", popup)
        config = (HAL / "modules/common/Config.qml").read_text()
        self.assertIn("property bool alwaysShowGpu: true", config)
        self.assertIn("property int gpuWarningThreshold: 90", config)


if __name__ == "__main__":
    unittest.main()
