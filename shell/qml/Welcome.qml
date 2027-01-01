// Prima accensione: si sceglie quanto deve muoversi il desktop. Ogni scelta si vede subito sul sole.
import QtQuick
import org.kde.layershell as LayerShell
import org.horizon.shell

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
        { id: "leggere", name: qsTr("Leggere"), text: qsTr("Movimenti brevi e sfondi pieni. Per PC meno recenti e per far durare la batteria.") },
        { id: "ricche", name: qsTr("Ricche"), text: qsTr("Finestre che sorgono e tramontano, vetro trasparente. Va bene per quasi tutti.") },
        { id: "spettacolari", name: qsTr("Spettacolari"), text: qsTr("Movimenti ampi e più lenti. Consigliate con una buona scheda video.") }
    ]
    function pane() { Desk.blur(w, Theme.glass && !Conf.welcomed ? [Qt.rect(card.x, card.y, card.width, card.height)] : [], 24) }
    readonly property bool isGlass: Theme.glass
    onIsGlassChanged: pane()
    onVisibleChanged: if (visible) pane()
    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(720, w.width - 32); height: 400; radius: 24
        color: Theme.pane; border.width: 1; border.color: Theme.edge
        opacity: Conf.welcomed ? 0 : 1
        onXChanged: w.pane(); onYChanged: w.pane()
        Behavior on opacity { NumberAnimation { duration: Theme.ms } }
        Txt { x: 32; y: 28; text: qsTr("Quanto deve muoversi Horizon?"); font.pixelSize: 26; font.weight: Font.Bold }
        Txt { x: 32; y: 68; width: parent.width - 64; text: qsTr("Puoi cambiare idea quando vuoi dalle Impostazioni."); color: Theme.sub }
        Row {
            x: 32; y: 110; spacing: 12
            Repeater {
                model: w.levels
                Press {
                    id: c
                    required property var modelData
                    readonly property bool mine: Conf.motion === modelData.id
                    width: (card.width - 64 - 24) / 3; height: 196; radius: 18; on: mine; name: modelData.name
                    border.width: mine || activeFocus ? 2 : 1; border.color: mine ? Theme.sun : Theme.edge
                    onClicked: { Conf.motion = modelData.id; up.restart() }
                    Item {
                        width: parent.width; height: 74; clip: true
                        Rectangle { id: sun; width: 34; height: 34; radius: 17; color: Theme.sun; x: (parent.width - width) / 2; y: 32 }
                        NumberAnimation { id: up; target: sun; property: "y"; from: 76; to: 32; duration: Theme.ms * 1.5; easing.type: Theme.springy; easing.overshoot: Theme.big ? 2.4 : 1.2 }
                    }
                    Rectangle { x: 20; y: 74; width: parent.width - 40; height: 2; radius: 1; color: Theme.ink }
                    Txt { x: 16; y: 88; text: c.modelData.name; font.pixelSize: 16; font.weight: Font.Bold }
                    Txt { x: 16; y: 114; width: parent.width - 32; text: c.modelData.text; color: Theme.sub; font.pixelSize: 12; wrapMode: Text.Wrap; maximumLineCount: 4 }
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
