pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Services.SystemTray
import Quickshell.Widgets
import qs.common
import qs.services

// Tray icons, monochrome-calm: click to open the app, right-click for its menu (Summit's own, TrayMenu.qml). An icon
// that is only a menu opens it on a click too. Wayscriber's pencil has no click of its own (its tray answers only
// with a menu), so a click shows or hides the drawing overlay, as Super+Shift+D does.
Row {
    id: root
    spacing: 2
    visible: SystemTray.items.values.length > 0

    TrayMenu {
        id: menu
    }

    Repeater {
        model: SystemTray.items
        delegate: Rectangle {
            id: slot
            required property SystemTrayItem modelData
            width: Theme.barHeight - 10
            height: width
            radius: Theme.radius - 4
            color: area.containsMouse ? Theme.alpha(Theme.text, 0.08) : "transparent"
            IconImage {
                anchors.centerIn: parent
                implicitSize: 16
                source: slot.modelData.icon
            }
            MouseArea {
                id: area
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onClicked: mouse => {
                    if (mouse.button === Qt.LeftButton && slot.modelData.id === "wayscriber") {
                        Quickshell.execDetached([Actions.halcyon + "/halcyon-theme", "annotate", "toggle"]);
                    } else if (mouse.button === Qt.LeftButton && !slot.modelData.onlyMenu) {
                        slot.modelData.activate();
                    } else if (slot.modelData.hasMenu) {
                        // Under the icon, its right edge with the icon's, kept on the screen.
                        const p = slot.mapToItem(null, slot.width - menu.implicitWidth, slot.height + 8);
                        menu.openFor(slot.modelData, slot.QsWindow.window, Math.max(8, p.x), p.y);
                    }
                }
            }
        }
    }
}
