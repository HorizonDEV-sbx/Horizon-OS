// Pulsante Ottieni / Apri con avanzamento integrato
import QtQuick
import QtQuick.Controls
import org.horizon.ui

Item {
    id: root
    property var app
    property bool installed: false
    property bool busy: false
    property int progress: 0
    signal getClicked(); signal openClicked()
    implicitWidth: 96; implicitHeight: 32

    HButton {
        anchors.fill: parent
        visible: !root.busy
        text: root.installed ? "Apri" : "Ottieni"
        primary: !root.installed
        onClicked: root.installed ? root.openClicked() : root.getClicked()
    }
    Rectangle {
        anchors.fill: parent
        visible: root.busy
        radius: height / 2; color: Theme.card; border.color: Theme.border
        Rectangle {
            width: parent.width * Math.max(root.progress, 4) / 100; height: parent.height; radius: height / 2
            color: Theme.accent
            Behavior on width { NumberAnimation { duration: 250 } }
        }
        Text { anchors.centerIn: parent; text: root.progress + "%"; color: "#fff"; font.pixelSize: 12; font.bold: true }
    }
}
