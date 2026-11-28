// Campo di ricerca arrotondato
import QtQuick
import QtQuick.Controls

TextField {
    id: f
    implicitHeight: 40
    leftPadding: 40
    color: Theme.text
    placeholderTextColor: Theme.dim
    font.pixelSize: 14
    background: Rectangle {
        radius: height / 2
        color: Theme.card
        border.color: f.activeFocus ? Theme.accent : Theme.border
        border.width: 1
        Text { text: "⌕"; color: Theme.sub; font.pixelSize: 20; anchors.left: parent.left; anchors.leftMargin: 14; anchors.verticalCenter: parent.verticalCenter }
    }
}
