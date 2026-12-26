// Pulsante a pillola: primary = colore pieno, altrimenti contorno
import QtQuick
import QtQuick.Controls

Button {
    id: b
    property bool primary: true
    property color tint: Theme.accent
    implicitHeight: 38
    implicitWidth: Math.max(110, label.implicitWidth + 40)
    hoverEnabled: true
    contentItem: Text {
        id: label
        text: b.text
        color: b.enabled ? (b.primary ? "#ffffff" : Theme.text) : Theme.dim
        font.pixelSize: 14
        font.bold: b.primary
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
    background: Rectangle {
        radius: height / 2
        color: !b.enabled ? Theme.card
             : b.primary ? (b.hovered ? Theme.accentHover : b.tint)
             : (b.hovered ? Theme.cardHover : "transparent")
        border.width: b.primary ? 0 : 1
        border.color: Theme.border
        Behavior on color { ColorAnimation { duration: 150 } }
    }
    scale: b.down ? 0.96 : 1
    Behavior on scale { NumberAnimation { duration: 80 } }
}
