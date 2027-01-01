import QtQuick
Press {
    id: s
    property string note
    width: parent ? parent.width : 300; height: txt.height + 20; radius: 12
    Accessible.role: Accessible.CheckBox
    Accessible.checked: on
    color: hovered ? Theme.hover : Theme.card
    Column {
        id: txt
        x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 76; spacing: 2
        Txt { width: parent.width; text: s.name; wrapMode: Text.Wrap; font.weight: Font.DemiBold; font.pixelSize: 13 }
        Txt { width: parent.width; visible: text !== ""; text: s.note; color: Theme.sub; wrapMode: Text.Wrap; font.pixelSize: 12 }
    }
    Rectangle {
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        width: 40; height: 24; radius: 12; color: s.on ? Theme.accent : Theme.edge
        Rectangle { y: 3; x: s.on ? 19 : 3; width: 18; height: 18; radius: 9; color: "white"; Behavior on x { NumberAnimation { duration: Theme.ms / 2 } } }
    }
}
