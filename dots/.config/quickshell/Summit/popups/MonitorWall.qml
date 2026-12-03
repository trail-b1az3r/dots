pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Shapes
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import qs.common
import qs.services

// The wall between monitors, seen from the other side (hyprland-plus's plus:monitor_wall), as the Halcyon shell draws
// it: while a dragged window is held against an edge another monitor shares, that monitor's edge bulges in where the
// window would come through, deeper the harder it is pushed. Let go and it springs back with a wobble; when it gives,
// it snaps and ripples. In Summit's accent. Settings > Summit > Windows turns it off (summit.json windows.wall_bulge).
//
// Driven by hyprland-plus's monitorwall event: MONITOR,EDGE,START,LENGTH,STRENGTH (EDGE none when the push ends), and
// monitorwallbreak. A window that crosses onto another monitor (dragged, or sent there by a key) also gives that
// monitor's edge a little bulge where it came in, on stock Hyprland too. Clicks go straight through.
Scope {
    id: root

    readonly property real maxDepth: 64
    readonly property real arrivalDepth: 0.55
    readonly property int arrivalHold: 240

    // Which monitor each window was on (Hyprland's client list), to see when one changes monitor.
    property var monitorOf: ({})

    // The edge of monitor `to` that touches monitor `from` (hyprctl monitors entries), or "".
    function sharedEdge(from, to) {
        const box = m => ({ x: m.x, y: m.y, w: m.width / (m.scale || 1), h: m.height / (m.scale || 1) });
        const a = box(from), b = box(to);
        const near = (p, q) => Math.abs(p - q) < 2;
        const overlapY = a.y < b.y + b.h && a.y + a.h > b.y, overlapX = a.x < b.x + b.w && a.x + a.w > b.x;
        if (overlapY && near(a.x + a.w, b.x)) return "left";
        if (overlapY && near(b.x + b.w, a.x)) return "right";
        if (overlapX && near(a.y + a.h, b.y)) return "top";
        if (overlapX && near(b.y + b.h, a.y)) return "bottom";
        return "";
    }

    signal arrived(string monitorName, string edge, real start, real length)

    function checkArrivals() {
        const monitors = Hyprland.monitors.values.map(m => m.lastIpcObject).filter(m => m && m.name);
        const seen = {};
        for (const t of Hyprland.toplevels.values) {
            const w = t.lastIpcObject;
            if (!w || !w.address)
                continue;
            seen[w.address] = w.monitor;
            const before = root.monitorOf[w.address];
            if (before === undefined || before === w.monitor || w.monitor < 0 || before < 0 || (w.workspace?.id ?? 0) < 0)
                continue;
            const from = monitors.find(m => m.id === before);
            const to = monitors.find(m => m.id === w.monitor);
            if (!from || !to)
                continue;
            const edge = root.sharedEdge(from, to);
            if (edge === "")
                continue;
            const along = edge === "left" || edge === "right";
            const start = along ? w.at[1] - to.y : w.at[0] - to.x;
            root.arrived(to.name, edge, Math.max(0, start), along ? w.size[1] : w.size[0]);
        }
        root.monitorOf = seen;
    }

    Component.onCompleted: {
        Hyprland.refreshMonitors();
        Hyprland.refreshToplevels();
        settleList.restart();
    }
    // The client list a moment after a window moves (refreshToplevels answers asynchronously).
    Timer {
        id: settleList
        interval: 150
        onTriggered: root.checkArrivals()
    }
    Connections {
        target: Hyprland
        function onRawEvent(event) {
            if (["movewindow", "movewindowv2", "openwindow", "closewindow", "moveworkspace", "moveworkspacev2"].includes(event.name)) {
                Hyprland.refreshToplevels();
                settleList.restart();
            } else if (["monitoradded", "monitoraddedv2", "monitorremoved", "monitorremovedv2"].includes(event.name)) {
                Hyprland.refreshMonitors();
            }
        }
    }

    // The bulge, as an SVG path, on a monitor `w` x `h`: along `edge`, from `start` for `length`, `depth` deep.
    function bulgePath(edge, start, length, depth, w, h) {
        const map = (u, v) => {
            switch (edge) {
            case "left": return [v, u];
            case "right": return [w - v, u];
            case "top": return [u, v];
            default: return [u, h - v];
            }
        };
        const pt = (u, v) => map(u, v).map(n => Math.round(n * 10) / 10).join(" ");
        // A soft hump: flat where it meets the edge, round at the top, and a little wider than the window.
        const s = start - length * 0.12, e = start + length * 1.12, l = e - s;
        return `M ${pt(s, 0)} C ${pt(s + l * 0.18, 0)} ${pt(s + l * 0.2, depth)} ${pt(s + l * 0.5, depth)} `
             + `C ${pt(s + l * 0.8, depth)} ${pt(s + l * 0.82, 0)} ${pt(e, 0)} Z`;
    }

    Variants {
        model: Quickshell.screens

        delegate: Scope {
            id: perScreen
            required property var modelData
            property string edge: "left"
            property real start: 0
            property real length: 0
            property real target: 0
            // Springs after the target, so a release wobbles back instead of vanishing.
            property real depth: 0
            Behavior on depth {
                SpringAnimation { spring: 4; damping: 0.18; epsilon: 0.2 }
            }
            property real ripple: 0
            readonly property bool shown: depth > 0.5 || target > 0 || ripple > 0 || settle.running

            Connections {
                target: Hyprland
                function onRawEvent(event) {
                    if (!Prefs.wallBulge)
                        return;
                    if (event.name === "monitorwall") {
                        const f = event.data.split(",");
                        if (f[0] !== perScreen.modelData.name)
                            return;
                        if (f[1] === "none") {
                            perScreen.target = 0;
                            perScreen.depth = 0;
                            return;
                        }
                        perScreen.edge = f[1];
                        perScreen.start = Number(f[2]);
                        perScreen.length = Number(f[3]);
                        perScreen.target = Number(f[4]);
                        perScreen.depth = perScreen.target * root.maxDepth;
                    } else if (event.name === "monitorwallbreak" && event.data === perScreen.modelData.name) {
                        perScreen.target = 0;
                        perScreen.depth = 0;
                        rippleAnim.restart();
                    }
                }
            }

            Connections {
                target: root
                function onArrived(monitorName, edge, start, length) {
                    if (!Prefs.wallBulge || monitorName !== perScreen.modelData.name || perScreen.target > 0)
                        return;
                    perScreen.edge = edge;
                    perScreen.start = start;
                    perScreen.length = length;
                    perScreen.depth = root.arrivalDepth * root.maxDepth;
                    rippleAnim.restart();
                    settle.restart();
                }
            }
            Timer {
                id: settle
                interval: root.arrivalHold
                onTriggered: perScreen.depth = 0
            }

            NumberAnimation {
                id: rippleAnim
                target: perScreen
                property: "ripple"
                from: 1
                to: 0
                duration: 520
                easing.type: Easing.OutCubic
            }

            // Made once and mapped only while something shows: making it on demand took longer than a short bulge.
            Loader {
                active: Prefs.wallBulge
                sourceComponent: PanelWindow {
                    visible: perScreen.shown
                    screen: perScreen.modelData
                    color: "transparent"
                    WlrLayershell.namespace: "summit:monitorWall"
                    WlrLayershell.layer: WlrLayer.Overlay
                    exclusionMode: ExclusionMode.Ignore
                    mask: Region {}
                    anchors {
                        top: true
                        bottom: true
                        left: true
                        right: true
                    }

                    Shape {
                        id: shape
                        anchors.fill: parent
                        preferredRendererType: Shape.CurveRenderer
                        // The glow round it.
                        ShapePath {
                            strokeWidth: 10
                            strokeColor: Theme.alpha(Theme.accent, 0.2)
                            fillColor: "transparent"
                            joinStyle: ShapePath.RoundJoin
                            PathSvg { path: root.bulgePath(perScreen.edge, perScreen.start, perScreen.length, Math.max(0, perScreen.depth), shape.width, shape.height) }
                        }
                        // The membrane: frosted, in the accent, brighter the harder it is pushed.
                        ShapePath {
                            strokeWidth: 2
                            strokeColor: Theme.accent
                            fillColor: Theme.alpha(Theme.accent, 0.16 + 0.22 * perScreen.target)
                            joinStyle: ShapePath.RoundJoin
                            PathSvg { path: root.bulgePath(perScreen.edge, perScreen.start, perScreen.length, Math.max(0, perScreen.depth), shape.width, shape.height) }
                        }
                        // When it gives: a ring of light spreading out from where it broke.
                        ShapePath {
                            strokeWidth: 3 * perScreen.ripple
                            strokeColor: Theme.alpha(Theme.accent, perScreen.ripple)
                            fillColor: "transparent"
                            PathSvg { path: perScreen.ripple > 0 ? root.bulgePath(perScreen.edge, perScreen.start - 80 * (1 - perScreen.ripple), perScreen.length + 160 * (1 - perScreen.ripple), root.maxDepth * 1.6 * (1 - perScreen.ripple) + 6, shape.width, shape.height) : "" }
                        }
                    }
                }
            }
        }
    }
}
