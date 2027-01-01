import QtQuick
Item {
    id: d
    default property alias content: tile.data
    property string name
    property bool running: false
    property bool current: false
    property bool attention: false
    property bool starting: false
    property real pointerX: -1e4
    signal clicked
    signal middleClicked
    signal rightClicked
    function jump() { if (!Theme.calm) hop.restart() }
    onAttentionChanged: if (attention) jump()
    width: Theme.icon; height: Theme.icon
    Accessible.role: Accessible.Button
    Accessible.name: name
    Accessible.onPressAction: clicked()
    Item {
        id: tile
        width: parent.width; height: parent.height
        transformOrigin: Item.Bottom
        scale: 1 + Math.max(0, 1 - Math.abs(d.pointerX - d.x - d.width / 2) / 120) * (Theme.big ? .5 : .28)
        Behavior on scale { NumberAnimation { duration: 110; easing.type: Easing.OutQuad } }
        opacity: m.pressed ? .75 : 1
    }
    SequentialAnimation {
        id: hop
        loops: d.starting || d.attention ? 3 : 1
        NumberAnimation { target: tile; property: "y"; to: Theme.big ? -26 : -14; duration: Theme.ms * .6; easing.type: Easing.OutQuad }
        NumberAnimation { target: tile; property: "y"; to: 0; duration: Theme.ms * .7; easing.type: Easing.InQuad }
    }
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height + Theme.dockPad - 4
        width: d.current ? 30 : d.running ? 12 : 0; height: 3; radius: 2
        color: d.attention ? "#ff8a5c" : Theme.sun
        Behavior on width { NumberAnimation { duration: Theme.ms; easing.type: Theme.springy } }
    }
    Rectangle {
        visible: opacity > 0
        opacity: m.containsMouse ? 1 : 0
        anchors.horizontalCenter: parent.horizontalCenter
        y: -height - (Theme.big ? 30 : 22)
        width: lab.implicitWidth + 22; height: 27; radius: 9; color: Theme.solid
        Behavior on opacity { NumberAnimation { duration: Theme.ms / 2 } }
        Txt { id: lab; anchors.centerIn: parent; text: d.name; font.pixelSize: 13; font.weight: Font.DemiBold }
    }
    MouseArea {
        id: m
        anchors.fill: parent; anchors.margins: -4; anchors.bottomMargin: -Theme.dockPad
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        onClicked: e => e.button === Qt.LeftButton ? d.clicked() : e.button === Qt.MiddleButton ? d.middleClicked() : d.rightClicked()
    }
}
