import QtQuick
Rectangle {
    property string text
    property bool show: false
    property bool late: false
    anchors { top: parent.bottom; topMargin: 6; horizontalCenter: parent.horizontalCenter }
    width: t.implicitWidth + 16; height: 24; radius: 7; z: 90
    color: Theme.solid; border.width: 1; border.color: Theme.edge
    visible: show && late && text !== ""
    onShowChanged: late = false
    Timer { interval: 600; running: parent.show; onTriggered: parent.late = true }
    Txt { id: t; anchors.centerIn: parent; text: parent.text; font.pixelSize: 12 }
}
