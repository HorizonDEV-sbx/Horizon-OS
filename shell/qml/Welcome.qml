// Prima accensione: si sceglie quanto deve muoversi il desktop, guardando tre piccoli desktop in movimento.
import QtQuick
import org.kde.layershell as LayerShell
import org.horizon.shell
import org.horizon.sky as Sky

Window {
    id: w
    color: "transparent"
    visible: !Conf.welcomed || card.opacity > 0
    width: screen.width; height: screen.height
    LayerShell.Window.scope: "horizon-welcome"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: 0
    LayerShell.Window.keyboardInteractivity: Conf.welcomed ? LayerShell.Window.KeyboardInteractivityNone : LayerShell.Window.KeyboardInteractivityOnDemand
    readonly property var levels: [
        { id: "leggere", name: qsTr("Leggere"), text: qsTr("Le finestre compaiono e basta. Niente trasparenza."), best: qsTr("Per PC meno recenti e per risparmiare batteria") },
        { id: "ricche", name: qsTr("Ricche"), text: qsTr("Le finestre sorgono dal dock e tramontano nel mare."), best: qsTr("Consigliata: va bene per quasi tutti i PC") },
        { id: "spettacolari", name: qsTr("Spettacolari"), text: qsTr("Movimenti più ampi e lenti, le icone saltano."), best: qsTr("Per chi ha una buona scheda video") }
    ]
    function pane() { Desk.blur(w, Theme.glass && !Conf.welcomed ? [Qt.rect(card.x, card.y, card.width, card.height)] : [], 24) }
    readonly property bool isGlass: Theme.glass
    onIsGlassChanged: pane()
    onVisibleChanged: if (visible) pane()
    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(960, w.width - 32); height: 200 + row.height; radius: 24
        color: Theme.pane; border.width: 1; border.color: Theme.edge
        opacity: Conf.welcomed ? 0 : 1
        onXChanged: w.pane(); onYChanged: w.pane()
        Behavior on opacity { NumberAnimation { duration: Theme.ms } }
        Txt { x: 32; y: 28; text: qsTr("Scegli le animazioni"); font.pixelSize: 26; font.weight: Font.Bold }
        Txt { x: 32; y: 68; width: parent.width - 64; text: qsTr("Guarda come si muove la finestra e scegli quella che preferisci. Puoi cambiare idea nelle Impostazioni."); color: Theme.sub }
        Row {
            id: row
            x: 32; y: 104; spacing: 16
            readonly property real cardWidth: (card.width - 64 - spacing * 2) / 3
            Repeater {
                model: w.levels
                Press {
                    id: c
                    required property var modelData
                    readonly property bool mine: Conf.motion === modelData.id
                    width: row.cardWidth; height: pic.height + 140; radius: 20; on: mine; name: modelData.name
                    color: mine ? Theme.solid : Qt.tint(Theme.bg, Qt.rgba(1, 1, 1, .1))
                    border.width: mine ? 3 : activeFocus ? 2 : 1; border.color: mine ? Theme.sun : Theme.edge
                    onClicked: Conf.motion = modelData.id
                    Sky.MotionPreview {
                        id: pic
                        x: 10; y: 10; width: parent.width - 20; height: width * .68; radius: 12
                        level: c.modelData.id; tint: Theme.tint; corner: c.mine ? Theme.solid : Qt.tint(Theme.bg, Qt.rgba(1, 1, 1, .1)); playing: w.visible
                    }
                    Row {
                        x: 16; y: pic.height + 22; spacing: 9
                        Rectangle {
                            width: 20; height: 20; radius: 10; color: c.mine ? Theme.sun : "transparent"; border.width: 2; border.color: c.mine ? Theme.sun : Theme.sub
                            Glyph { visible: c.mine; anchors.centerIn: parent; size: 13; color: Theme.sunInk; path: "M5 12.500l4.500 4.500L19 7" }
                        }
                        Txt { text: c.modelData.name; font.pixelSize: 17; font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                    }
                    Column {
                        x: 16; y: pic.height + 52; width: parent.width - 32; spacing: 5
                        Txt { width: parent.width; text: c.modelData.text; color: Theme.ink; font.pixelSize: 13; wrapMode: Text.Wrap; maximumLineCount: 2 }
                        Txt { width: parent.width; text: c.modelData.best; color: Theme.sub; font.pixelSize: 12; wrapMode: Text.Wrap; maximumLineCount: 2 }
                    }
                }
            }
        }
        Rectangle {
            id: go
            anchors { right: parent.right; rightMargin: 32; bottom: parent.bottom; bottomMargin: 26 }
            width: gl.implicitWidth + 48; height: 44; radius: 22; color: Theme.accent
            activeFocusOnTab: true; focus: true
            border.width: activeFocus ? 2 : 0; border.color: Theme.sun
            Accessible.role: Accessible.Button; Accessible.name: gl.text; Accessible.onPressAction: done()
            function done() { Conf.welcomed = true }
            Keys.onReturnPressed: done()
            Keys.onSpacePressed: done()
            Txt { id: gl; anchors.centerIn: parent; text: qsTr("Inizia"); color: Theme.accentInk; font.weight: Font.Bold; font.pixelSize: 15 }
            MouseArea { anchors.fill: parent; onClicked: go.done() }
        }
    }
    Connections { target: Conf; function onChanged() { w.pane() } }
}
