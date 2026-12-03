pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Widgets
import qs.common

// This monitor's workspaces. An empty one is a dot; one with windows shows the icons of the apps in it, each app once
// however many windows it has open there (a small count says how many), and several apps combined into one
// overlapping stack (three at most, then "+N"). The active one is a pill in the accent. Click to go, scroll to step.
Row {
    id: root
    required property var screen
    readonly property HyprlandMonitor monitor: Hyprland.monitorFor(root.screen)
    readonly property int activeId: monitor?.activeWorkspace?.id ?? 1
    // Workspaces 1..max(5, highest in use on this monitor), so empty ones are there to click.
    readonly property var ids: {
        const used = Hyprland.workspaces.values.filter(w => w.id > 0 && w.monitor?.name === root.monitor?.name).map(w => w.id);
        const top = Math.max(5, root.activeId, ...used);
        return Array.from({ length: top }, (_, i) => i + 1);
    }
    spacing: 5
    leftPadding: 6
    rightPadding: 6

    // The app a window belongs to: its Wayland app id, or Hyprland's class for it.
    function appOf(toplevel) {
        return (toplevel?.wayland?.appId || toplevel?.lastIpcObject?.class || "").toString();
    }
    // A workspace's apps, in the order their windows opened, each once: [{ id, count }].
    function appsIn(workspaceId) {
        const ws = Hyprland.workspaces.values.find(w => w.id === workspaceId);
        const apps = [];
        for (const t of ws?.toplevels?.values ?? []) {
            const id = root.appOf(t);
            const known = apps.find(a => a.id.toLowerCase() === id.toLowerCase());
            if (known)
                known.count += 1;
            else
                apps.push({ id: id, count: 1 });
        }
        return apps;
    }
    function iconFor(appId) {
        const entry = appId !== "" ? DesktopEntries.heuristicLookup(appId) : null;
        return Quickshell.iconPath(entry?.icon ?? appId.toLowerCase(), "application-x-executable");
    }

    // The windows' classes come from Hyprland's client list; ask for it when windows come and go.
    Component.onCompleted: Hyprland.refreshToplevels()
    Connections {
        target: Hyprland
        function onRawEvent(event) {
            if (["openwindow", "closewindow", "movewindow", "movewindowv2", "windowtitle"].includes(event.name))
                Hyprland.refreshToplevels();
        }
    }

    Repeater {
        model: root.ids
        delegate: Rectangle {
            id: slot
            required property int modelData
            readonly property bool active: modelData === root.activeId
            readonly property var apps: root.appsIn(modelData)
            readonly property int shown: Math.min(3, apps.length)
            readonly property int iconSize: 16
            readonly property int overlap: 6
            anchors.verticalCenter: parent.verticalCenter
            height: apps.length > 0 ? 24 : 8
            width: apps.length > 0
                ? icons.width + 14 + (more.visible ? more.implicitWidth + 4 : 0)
                : (active ? 26 : 8)
            radius: height / 2
            color: active ? Theme.alpha(Theme.accent, apps.length > 0 ? 0.42 : 1)
                : apps.length > 0 ? (hover.containsMouse ? Theme.alpha(Theme.text, 0.14) : Theme.alpha(Theme.text, 0.07))
                : Theme.alpha(Theme.text, hover.containsMouse ? 0.4 : 0.2)
            border.width: active && apps.length > 0 ? 1.5 : 0
            border.color: Theme.accent
            Behavior on width { SpringAnimation { spring: Theme.springStiffness; damping: Theme.springDamping; epsilon: 0.2 } }
            Behavior on height { NumberAnimation { duration: Theme.animMs; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: Theme.animMs } }
            scale: hover.containsMouse && !active && apps.length === 0 ? 1.35 : 1
            Behavior on scale { NumberAnimation { duration: Theme.animMs; easing.type: Easing.OutBack } }

            // The apps, overlapping: the first on top, each later one tucked under the one before.
            Item {
                id: icons
                x: 7
                anchors.verticalCenter: parent.verticalCenter
                width: slot.shown > 0 ? slot.iconSize + (slot.shown - 1) * (slot.iconSize - slot.overlap) : 0
                height: slot.iconSize
                Repeater {
                    model: slot.apps.slice(0, 3)
                    delegate: Item {
                        id: app
                        required property var modelData
                        required property int index
                        x: index * (slot.iconSize - slot.overlap)
                        z: 10 - index
                        width: slot.iconSize
                        height: slot.iconSize
                        // A ring in the pill's colour, so overlapping icons stay apart.
                        Rectangle {
                            visible: slot.shown > 1
                            anchors.centerIn: parent
                            width: parent.width + 3
                            height: width
                            radius: width / 2
                            color: slot.active ? Qt.tint(Theme.glass, Theme.alpha(Theme.accent, 0.42)) : Qt.tint(Theme.glass, Theme.alpha(Theme.text, 0.07))
                        }
                        IconImage {
                            anchors.fill: parent
                            source: root.iconFor(app.modelData.id)
                            asynchronous: true
                        }
                        // More than one window of this app here.
                        Rectangle {
                            visible: app.modelData.count > 1
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            anchors.rightMargin: -4
                            anchors.bottomMargin: -3
                            width: Math.max(11, countText.implicitWidth + 4)
                            height: 11
                            radius: 5.5
                            color: Theme.accent
                            Text {
                                id: countText
                                anchors.centerIn: parent
                                text: app.modelData.count
                                color: Theme.accentText
                                font.family: Theme.font
                                font.pixelSize: 8
                                font.weight: Font.Bold
                            }
                        }
                    }
                }
            }
            Text {
                id: more
                visible: slot.apps.length > 3
                anchors.left: icons.right
                anchors.leftMargin: 4
                anchors.verticalCenter: parent.verticalCenter
                text: "+" + (slot.apps.length - 3)
                color: Theme.text
                font.family: Theme.font
                font.pixelSize: 11
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: hover
                anchors.fill: parent
                anchors.margins: slot.apps.length > 0 ? -2 : -6
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: Hyprland.dispatch(`hl.dsp.focus({ workspace = ${slot.modelData} })`)
            }
        }
    }

    WheelHandler {
        onWheel: event => Hyprland.dispatch(`hl.dsp.focus({ workspace = "r${event.angleDelta.y > 0 ? "-" : "+"}1" })`)
    }
}
