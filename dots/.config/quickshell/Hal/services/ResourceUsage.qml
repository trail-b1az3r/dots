pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import qs.services
import QtQuick
import Quickshell
import Quickshell.Io

/**
 * Simple polled resource usage service with RAM, Swap, CPU and GPU usage.
 */
Singleton {
    id: root
    property real memoryTotal: 1
    property real memoryFree: 0
    property real memoryUsed: memoryTotal - memoryFree
    property real memoryUsedPercentage: memoryUsed / memoryTotal
    property real swapTotal: 1
    property real swapFree: 0
    property real swapUsed: swapTotal - swapFree
    property real swapUsedPercentage: swapTotal > 0 ? (swapUsed / swapTotal) : 0
    property real cpuUsage: 0
    property var previousCpuStats

    // GPU: how busy the first GPU that can be read is. AMD says so itself (gpu_busy_percent). Intel's i915 and xe
    // say how long the GPU was idle (RC6), so busy is the rest of the interval. NVIDIA's nvidia-smi is used only when
    // no other GPU can be read, so a hybrid laptop's sleeping NVIDIA card is not woken every few seconds.
    // gpuAvailable is false when there is none: the bar and its popup leave the GPU out.
    property string gpuKind: ""          // "busy", "idle" or "nvidia"
    property string gpuPath: ""
    readonly property bool gpuAvailable: gpuKind !== ""
    property real gpuUsage: 0
    property var previousGpuIdle

    property string maxAvailableMemoryString: kbToGbString(ResourceUsage.memoryTotal)
    property string maxAvailableSwapString: kbToGbString(ResourceUsage.swapTotal)
    property string maxAvailableCpuString: "--"

    readonly property int historyLength: Config?.options.resources.historyLength ?? 60
    readonly property int sampleInterval: SuperSaver.active
        ? 15000
        : (Config.options?.resources?.updateInterval ?? 3000)
    property list<real> cpuUsageHistory: []
    property list<real> memoryUsageHistory: []
    property list<real> swapUsageHistory: []
    property list<real> gpuUsageHistory: []

    function kbToGbString(kb) {
        return (kb / (1024 * 1024)).toFixed(1) + " GB";
    }

    function updateMemoryUsageHistory() {
        memoryUsageHistory = [...memoryUsageHistory, memoryUsedPercentage]
        if (memoryUsageHistory.length > historyLength) {
            memoryUsageHistory.shift()
        }
    }
    function updateSwapUsageHistory() {
        swapUsageHistory = [...swapUsageHistory, swapUsedPercentage]
        if (swapUsageHistory.length > historyLength) {
            swapUsageHistory.shift()
        }
    }
    function updateCpuUsageHistory() {
        cpuUsageHistory = [...cpuUsageHistory, cpuUsage]
        if (cpuUsageHistory.length > historyLength) {
            cpuUsageHistory.shift()
        }
    }
    function updateGpuUsageHistory() {
        gpuUsageHistory = [...gpuUsageHistory, gpuUsage]
        if (gpuUsageHistory.length > historyLength) {
            gpuUsageHistory.shift()
        }
    }
    function updateHistories() {
        updateMemoryUsageHistory()
        updateSwapUsageHistory()
        updateCpuUsageHistory()
        if (gpuAvailable)
            updateGpuUsageHistory()
    }

    function sampleGpu() {
        if (gpuKind !== "busy" && gpuKind !== "idle")
            return // nvidia-smi reports on its own (gpuNvidiaProc)
        fileGpu.reload()
        const text = fileGpu.text().trim()
        const value = Number(text)
        if (text === "" || !isFinite(value))
            return // a failed read (a dGPU asleep): this sample is skipped, the last reading stays
        if (gpuKind === "busy") {
            gpuUsage = Math.max(0, Math.min(1, value / 100))
            return
        }
        const now = Date.now()
        if (previousGpuIdle) {
            const wall = now - previousGpuIdle.at
            const idle = value - previousGpuIdle.idle
            // The counter can wrap (i915's is 32-bit) or jump at a resume: that interval is skipped, and the
            // counting starts again from here.
            if (wall > 0 && idle >= 0)
                gpuUsage = Math.max(0, Math.min(1, 1 - idle / wall))
        }
        previousGpuIdle = { at: now, idle: value }
    }

    Timer {
        id: sampleTimer
        interval: root.sampleInterval
        running: true
        repeat: true
        onTriggered: {
            fileMeminfo.reload()
            fileStat.reload()

            const textMeminfo = fileMeminfo.text()
            memoryTotal = Number(textMeminfo.match(/MemTotal: *(\d+)/)?.[1] ?? 1)
            memoryFree = Number(textMeminfo.match(/MemAvailable: *(\d+)/)?.[1] ?? 0)
            swapTotal = Number(textMeminfo.match(/SwapTotal: *(\d+)/)?.[1] ?? 1)
            swapFree = Number(textMeminfo.match(/SwapFree: *(\d+)/)?.[1] ?? 0)

            const textStat = fileStat.text()
            const cpuLine = textStat.match(/^cpu\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)/)
            if (cpuLine) {
                const stats = cpuLine.slice(1).map(Number)
                const total = stats.reduce((a, b) => a + b, 0)
                const idle = stats[3]

                if (previousCpuStats) {
                    const totalDiff = total - previousCpuStats.total
                    const idleDiff = idle - previousCpuStats.idle
                    cpuUsage = totalDiff > 0 ? (1 - idleDiff / totalDiff) : 0
                }

                previousCpuStats = { total, idle }
            }

            root.sampleGpu()
            root.updateHistories()
        }
    }

    FileView { id: fileMeminfo; path: "/proc/meminfo" }
    FileView { id: fileStat; path: "/proc/stat" }
    FileView {
        id: fileGpu
        path: root.gpuKind === "busy" || root.gpuKind === "idle" ? root.gpuPath : ""
        printErrors: false // a dGPU asleep refuses reads: that sample is skipped
    }

    // Which GPU to read, once at start (cards only: connector folders such as card0-eDP-1 are skipped).
    Process {
        id: findGpuProc
        running: true
        command: ["sh", "-c", 'for c in /sys/class/drm/card*; do case "$c" in *-*) continue ;; esac; '
            + 'f="$c/device/gpu_busy_percent"; [ -r "$f" ] && cat "$f" >/dev/null 2>&1 && { echo "busy $f"; exit 0; }; done; '
            + 'for c in /sys/class/drm/card*; do case "$c" in *-*) continue ;; esac; '
            + 'for f in "$c/gt/gt0/rc6_residency_ms" "$c/power/rc6_residency_ms" "$c/device/tile0/gt0/gtidle/idle_residency_ms"; do '
            + '[ -r "$f" ] || continue; e="${f%/*}/rc6_enable"; [ -r "$e" ] && [ "$(cat "$e")" = 0 ] && continue; '
            + 'echo "idle $f"; exit 0; done; done; '
            + 'command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits >/dev/null 2>&1 && echo nvidia']
        stdout: StdioCollector {
            onStreamFinished: {
                const [kind, ...path] = text.trim().split(" ")
                root.gpuPath = path.join(" ")
                root.gpuKind = ["busy", "idle", "nvidia"].includes(kind) ? kind : ""
            }
        }
    }
    // nvidia-smi samples on its own clock: restarted when the interval changes (Super Saver) or if it exits.
    onSampleIntervalChanged: if (gpuNvidiaProc.running) { gpuNvidiaProc.running = false; gpuNvidiaProc.running = true; }
    Timer {
        id: gpuNvidiaRestart
        interval: 10000
        onTriggered: if (root.gpuKind === "nvidia") gpuNvidiaProc.running = true
    }
    Process {
        id: gpuNvidiaProc
        running: root.gpuKind === "nvidia"
        onExited: gpuNvidiaRestart.restart()
        command: ["nvidia-smi", "-i", "0", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits",
            "-lms", String(root.sampleInterval)]
        stdout: SplitParser {
            onRead: data => {
                const value = parseFloat(data)
                if (isFinite(value))
                    root.gpuUsage = Math.max(0, Math.min(1, value / 100))
            }
        }
    }

    Process {
        id: findCpuMaxFreqProc
        environment: ({
            LANG: "C",
            LC_ALL: "C"
        })
        command: ["bash", "-c", "lscpu | grep 'CPU max MHz' | awk '{print $4}'"]
        running: true
        stdout: StdioCollector {
            id: outputCollector
            onStreamFinished: {
                root.maxAvailableCpuString = (parseFloat(outputCollector.text) / 1000).toFixed(0) + " GHz"
            }
        }
    }
}
