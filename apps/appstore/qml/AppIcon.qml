// Icona dell'app: icona reale se disponibile, altrimenti iniziale su sfondo colorato
import QtQuick
import org.horizon.ui

Rectangle {
    id: root
    property var app
    property int size: 64
    width: size; height: size
    radius: size * 0.24
    color: app && app.color ? app.color : Theme.card
    border.color: Qt.rgba(1.000, 1.000, 1.000, 0.08)
    clip: true
    Image {
        id: img
        anchors.fill: parent; anchors.margins: root.size * 0.12
        source: root.app ? "image://appicon/" + root.app.source + "/" + (root.app.source === "apt" ? (root.app.icon || root.app.pkg) : root.app.id) : ""
        sourceSize.width: root.size * 2; sourceSize.height: root.size * 2
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        visible: status === Image.Ready && implicitWidth > 1
    }
    Text {
        anchors.centerIn: parent
        visible: !img.visible
        text: root.app ? root.app.name.charAt(0).toUpperCase() : ""
        color: "#ffffff"; font.pixelSize: root.size * 0.45; font.bold: true
    }
}
