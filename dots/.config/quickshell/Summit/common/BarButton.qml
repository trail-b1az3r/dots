import QtQuick
import qs.common

// A button on a bar: an icon, an optional label, a soft highlight under the pointer.
Rectangle {
    id: root
    property string icon
    property string label
    property bool active: false
    property color tint: Theme.text
    signal clicked
    signal rightClicked
    // One per notch of a mouse wheel, or per notch's worth of a touchpad or smooth wheel (sideways too): +120 up, -120 down.
    signal scrolled(int delta)
    property real wheelRest: 0

    implicitWidth: Math.max(implicitHeight, content.implicitWidth + 18)
    implicitHeight: Theme.barHeight - 10
    radius: Theme.radius - 4
    color: active ? Theme.alpha(Theme.accent, 0.22) : area.containsMouse ? Theme.alpha(Theme.text, 0.08) : "transparent"
    Behavior on color { ColorAnimation { duration: Theme.animMs } }
    // Pressed in a little, and springs back.
    scale: area.pressed ? 0.9 : 1
    Behavior on scale { SpringAnimation { spring: Theme.springStiffness * 1.6; damping: Theme.springDamping; epsilon: 0.002 } }

    Row {
        id: content
        anchors.centerIn: parent
        spacing: 6
        Symbol {
            visible: root.icon !== ""
            name: root.icon
            fill: root.active ? 1 : 0
            color: root.active ? Theme.accent : root.tint
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            visible: root.label !== ""
            text: root.label
            color: root.tint
            font.family: Theme.font
            font.pixelSize: Theme.fontSize
            font.weight: Font.Medium
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onClicked: mouse => mouse.button === Qt.RightButton ? root.rightClicked() : root.clicked()
        onWheel: wheel => {
            // Smooth wheels and touchpads send many small steps (and a sideways swipe has no y at all): add them up and
            // step once per notch's worth, instead of 5% for every event, or down for a sideways one.
            const d = wheel.angleDelta.y !== 0 ? wheel.angleDelta.y : wheel.angleDelta.x !== 0 ? -wheel.angleDelta.x
                : wheel.pixelDelta.y * 4;
            root.wheelRest += d;
            while (Math.abs(root.wheelRest) >= 120) {
                const step = root.wheelRest > 0 ? 120 : -120;
                root.wheelRest -= step;
                root.scrolled(step);
            }
            wheel.accepted = true;
        }
    }
}
