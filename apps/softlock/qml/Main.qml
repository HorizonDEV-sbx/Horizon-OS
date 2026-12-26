import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 820; height: 640; minimumWidth: 620; minimumHeight: 600
    visible: true
    title: "Horizon SoftLock"
    color: Theme.bg

    component Line: RowLayout {
        property alias text: t.text
        spacing: 12; Layout.fillWidth: true
        Rectangle { width: 8; height: 8; radius: 4; color: backend.locked ? Theme.accent : Theme.dim; Layout.alignment: Qt.AlignTop; Layout.topMargin: 7 }
        Text { id: t; color: Theme.text; font.pixelSize: 15; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    }

    ColumnLayout {
        anchors.fill: parent; anchors.margins: 32; spacing: 18
        RowLayout {
            spacing: 18
            Image { source: "file:///usr/share/icons/hicolor/scalable/apps/horizon-softlock.svg"; sourceSize: Qt.size(128, 128); Layout.preferredWidth: 64; Layout.preferredHeight: 64 }
            ColumnLayout {
                spacing: 2
                Text { text: "Horizon SoftLock"; color: Theme.text; font.pixelSize: 28; font.bold: true }
                Text { text: "Evita che un altro sistema venga installato sopra Horizon OS."; color: Theme.sub; font.pixelSize: 14 }
            }
        }
        HCard {
            Layout.fillWidth: true; implicitHeight: 92
            RowLayout {
                anchors.fill: parent; anchors.margins: 20; spacing: 16
                ColumnLayout {
                    spacing: 2; Layout.fillWidth: true
                    Text { text: backend.live ? "Non disponibile" : backend.locked ? "SoftLock è attivo" : "SoftLock è disattivato"; color: Theme.text; font.pixelSize: 19; font.bold: true }
                    Text { text: backend.live ? "Horizon OS non è ancora installato." : backend.locked ? "Per installare un altro sistema va disattivato prima." : "Puoi installare un altro sistema."; color: Theme.sub; font.pixelSize: 14 }
                }
                HButton { visible: !backend.live; enabled: !backend.busy; primary: !backend.locked; text: backend.locked ? "Disattiva" : "Attiva"; onClicked: backend.setLocked(!backend.locked) }
            }
        }
        Text { visible: backend.error !== ""; text: backend.error; color: Theme.bad; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        Text { text: "Quando è attivo"; color: Theme.text; font.pixelSize: 17; font.bold: true }
        Line { text: "Il PC avvia Horizon OS prima delle chiavette USB." }
        Line { text: "Le partizioni di Horizon OS sono segnate come protette." }
        Line { text: "Ti avvisa se colleghi una chiavetta di installazione." }
        Line { text: "Horizon Recovery non installa un altro sistema finché non lo disattivi, qui o nella Recovery." }
        Text {
            Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.sub; font.pixelSize: 14
            text: "Chi avvia una chiavetta dal menu di avvio del PC può aggirarlo. Per un blocco completo metti anche una password nel BIOS/UEFI."
        }
        Item { Layout.fillHeight: true }
        RowLayout {
            spacing: 12
            Text { text: "Sviluppato da Horizon"; color: Theme.dim; font.pixelSize: 12; Layout.fillWidth: true }
            HButton { visible: !backend.live; primary: false; text: "Disinstalla Horizon OS"; onClicked: backend.uninstall() }
            HButton { primary: false; text: "Chiudi"; onClicked: win.close() }
        }
    }
}
