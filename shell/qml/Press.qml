// Pulsante piano con evidenziazione; usabile anche da tastiera
import QtQuick
Rectangle {
    id: b
    signal clicked
    property bool on: false
    property alias hovered: m.containsMouse
    property string name
    radius: 10
    color: on || m.containsMouse || activeFocus ? Theme.hover : "transparent"
    border.width: activeFocus ? 2 : 0
    border.color: Theme.sun
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: name
    Accessible.onPressAction: clicked()
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    Behavior on color { ColorAnimation { duration: Theme.ms / 2 } }
    MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; onClicked: b.clicked() }
}
