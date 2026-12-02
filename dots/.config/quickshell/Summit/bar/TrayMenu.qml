pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Widgets
import qs.common

// A tray icon's menu, drawn by Summit (frosted glass, under the icon): its entries with their icons, checkboxes and
// radio buttons, separators, and submenus (opened in place, with a way back). Summit draws it itself, as the Halcyon
// shell does: a tray item's own `display()` asks for a menu the compositor has nowhere to show, so nothing opened (a
// menu-only icon, as Wayscriber's, did nothing at all). A click outside or Esc closes it.
PopupWindow {
    id: root
    visible: false
    color: "transparent"
    implicitWidth: 280
    implicitHeight: body.implicitHeight + 8

    property var handle: null     // the item's menu
    property var stack: []        // the submenus opened from it, deepest last
    readonly property var current: stack.length ? stack[stack.length - 1] : handle

    function openFor(item, window, x, y) {
        root.handle = item.menu;
        root.stack = [];
        root.anchor.window = window;
        root.anchor.rect.x = x;
        root.anchor.rect.y = y;
        root.visible = true;
    }
    function close() {
        root.visible = false;
        root.stack = [];
    }

    onVisibleChanged: {
        if (!visible)
            return;
        body.opacity = 0;
        drop.y = -6;
        open.restart();
    }
    ParallelAnimation {
        id: open
        NumberAnimation { target: body; property: "opacity"; to: 1; duration: Theme.animMs; easing.type: Easing.OutCubic }
        NumberAnimation { target: drop; property: "y"; to: 0; duration: Theme.enterMs; easing.type: Easing.OutBack; easing.overshoot: 1.4 }
    }

    QsMenuOpener {
        id: opener
        menu: root.current
    }

    HyprlandFocusGrab {
        windows: [root]
        active: root.visible
        onCleared: root.close()
    }

    Glass {
        id: body
        transform: Translate { id: drop }
        width: parent.width
        implicitHeight: list.implicitHeight + 12
        radius: Theme.radius + 2
        tint: Theme.glassTint + 0.24
        focus: true
        Keys.onEscapePressed: root.stack.length ? root.stack = root.stack.slice(0, -1) : root.close()

        Column {
            id: list
            x: 6
            y: 6
            width: parent.width - 12

            // Back, inside a submenu.
            Entry {
                visible: root.stack.length > 0
                label: "Back"
                symbol: "chevron_left"
                onPicked: root.stack = root.stack.slice(0, -1)
            }

            Repeater {
                model: opener.children
                delegate: Item {
                    id: row
                    required property QsMenuEntry modelData
                    width: list.width
                    height: modelData.isSeparator ? 9 : entry.height
                    Rectangle {
                        visible: row.modelData.isSeparator
                        anchors.centerIn: parent
                        width: parent.width - 16
                        height: 1
                        color: Theme.alpha(Theme.text, 0.14)
                    }
                    Entry {
                        id: entry
                        visible: !row.modelData.isSeparator
                        width: parent.width
                        label: row.modelData.text.replace(/_(?=\w)/, "")   // the mnemonic's underscore
                        image: row.modelData.icon
                        enabledEntry: row.modelData.enabled
                        check: row.modelData.buttonType === QsMenuButtonType.CheckBox
                            ? (row.modelData.checkState === Qt.Checked ? "check_circle" : "radio_button_unchecked")
                            : row.modelData.buttonType === QsMenuButtonType.RadioButton
                            ? (row.modelData.checkState === Qt.Checked ? "radio_button_checked" : "radio_button_unchecked") : ""
                        submenu: row.modelData.hasChildren
                        onPicked: {
                            if (row.modelData.hasChildren) {
                                root.stack = [...root.stack, row.modelData];
                            } else {
                                row.modelData.triggered();
                                root.close();
                            }
                        }
                    }
                }
            }
        }
    }

    component Entry: Rectangle {
        id: e
        property string label
        property string image: ""
        property string symbol: ""
        property string check: ""
        property bool submenu: false
        property bool enabledEntry: true
        signal picked
        height: 34
        width: list.width
        radius: Theme.radius - 4
        color: area.containsMouse && e.enabledEntry ? Theme.alpha(Theme.accent, 0.18) : "transparent"
        opacity: e.enabledEntry ? 1 : 0.45
        Row {
            x: 10
            anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            Symbol {
                visible: e.check !== "" || e.symbol !== ""
                name: e.check !== "" ? e.check : e.symbol
                size: 18
                readonly property bool on: e.check === "check_circle" || e.check === "radio_button_checked"
                fill: on ? 1 : 0
                color: on ? Theme.accent : Theme.text
                anchors.verticalCenter: parent.verticalCenter
            }
            IconImage {
                visible: e.image !== "" && e.check === ""
                source: e.image
                implicitSize: 16
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: e.label
                color: Theme.text
                font.family: Theme.font
                font.pixelSize: 13
                elide: Text.ElideRight
                width: Math.min(implicitWidth, list.width - 80)
                anchors.verticalCenter: parent.verticalCenter
            }
        }
        Symbol {
            visible: e.submenu
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            name: "chevron_right"
            size: 18
            color: Theme.muted
        }
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            enabled: e.enabledEntry
            cursorShape: Qt.PointingHandCursor
            onClicked: e.picked()
        }
    }
}
