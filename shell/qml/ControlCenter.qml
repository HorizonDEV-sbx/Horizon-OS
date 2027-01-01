import QtQuick
import QtQml
import QtQuick.Controls.Basic as C
import org.kde.bluezqt as BluezQt
import org.kde.notificationmanager as Notif
import org.kde.plasma.networkmanagement as NM
import org.kde.plasma.private.brightnesscontrolplugin as Bright
import org.kde.kirigami as Kirigami
import org.kde.plasma.private.mpris as Mpris
import org.kde.plasma.private.volume as Vol
import org.horizon.shell

Pane {
    id: p
    required property var shell
    property real maxHeight: 600
    property string page: ""               // "wifi": elenco delle reti
    property string asking: ""             // rete di cui si chiede la password
    width: 372; height: Math.min(maxHeight, (page === "wifi" ? 430 : main.height + 32))
    Behavior on height { NumberAnimation { duration: Theme.ms; easing.type: Easing.OutCubic } }
    clip: true
    onShownChanged: if (shown) { page = ""; asking = "" }

    NM.EnabledConnections { id: en }
    NM.Handler { id: nm }
    NM.AvailableDevices { id: devs }
    NM.NetworkModel { id: nets }
    NM.AppletProxyModel { id: netlist; sourceModel: nets }
    // Nome della rete in uso
    property string online: ""
    readonly property Instantiator active: Instantiator {
        model: netlist
        delegate: QtObject {
            required property var model
            readonly property bool up: model.ConnectionState === NM.Enums.Activated
            readonly property string name: model.ItemUniqueName
            onUpChanged: p.findOnline()
            onNameChanged: p.findOnline()
        }
        onObjectAdded: p.findOnline()
        onObjectRemoved: p.findOnline()
    }
    function findOnline() { let n = ""; for (let i = 0; i < active.count && !n; i++) { const o = active.objectAt(i); if (o && o.up) n = o.name } online = n }
    Notif.Settings { id: ns }
    readonly property var bt: BluezQt.Manager
    readonly property bool dnd: ns.notificationsInhibitedUntil > new Date()
    readonly property var sink: Vol.PreferredDevice.sink
    Bright.ScreenBrightnessControl { id: lum; isSilent: true }

    Mpris.Mpris2Model { id: players }
    readonly property var player: players.currentPlayer

    Column {
        id: main
        visible: p.page === ""
        x: 16; y: 16; width: parent.width - 32; spacing: 8
        Grid {
            columns: 2; spacing: 8; width: parent.width
            Tile {
                width: (parent.width - 8) / 2; readonly property bool wifi: devs.wirelessDeviceAvailable
                title: wifi ? "Wi-Fi" : qsTr("Rete via cavo"); on: wifi ? en.wirelessEnabled : p.online !== ""; enabled: !wifi || en.wirelessHwEnabled; hasMore: wifi
                detail: wifi && !on ? qsTr("Spento") : p.online === "" ? qsTr("Non connesso") : wifi ? p.online : qsTr("Connessa")
                path: wifi ? "M4 10c5-4.500 11-4.500 16 0M7.500 14c3-2.500 6-2.500 9 0M12 18h.01" : "M9 4h6v6H9zM4 15h6v5H4zM14 15h6v5h-6zM12 10v2.500M7 15v-2.500h10V15"
                onToggled: if (wifi) nm.enableWireless(!on); onMore: { p.page = "wifi"; nm.requestScan() }
            }
            Tile {
                width: (parent.width - 8) / 2; title: "Bluetooth"; enabled: p.bt.adapters.length > 0; on: p.bt.bluetoothOperational
                path: "M7 8l10 8-5 4V4l5 4L7 16"
                onToggled: { const v = !on; p.bt.bluetoothBlocked = !v; p.bt.adapters.forEach(a => a.powered = v) }
            }
            Tile {
                width: (parent.width - 8) / 2; title: qsTr("Non disturbare"); on: p.dnd; path: "M19 14A8 8 0 0 1 10 5a8 8 0 1 0 9 9z"
                onToggled: { const d = new Date(); if (on) ns.notificationsInhibitedUntil = undefined; else { d.setFullYear(d.getFullYear() + 1); ns.notificationsInhibitedUntil = d } ns.save() }
            }
            Tile {
                width: (parent.width - 8) / 2; title: qsTr("Risparmio energia"); enabled: Desk.hasPowerProfiles; on: Desk.powerSaver; path: "M3 8h15v9H3zM21 11v3M7 12.500h4"
                onToggled: Desk.powerSaver = !on
            }
        }
        Rectangle {
            visible: p.player !== null && p.player !== undefined && p.player.track !== ""
            width: parent.width; height: 64; radius: 16; color: Theme.card
            Rectangle {
                x: 10; y: 10; width: 44; height: 44; radius: 10; color: Theme.solid; clip: true
                Glyph { anchors.centerIn: parent; path: "M9 17V6l9-2v11M6.500 17a2.500 2.500 0 1 0 5 0a2.500 2.500 0 1 0-5 0M13.500 15a2.500 2.500 0 1 0 5 0a2.500 2.500 0 1 0-5 0" }
                Image { anchors.fill: parent; source: p.player ? p.player.artUrl : ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize: Qt.size(88, 88) }
            }
            Column {
                x: 64; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 64 - 112
                Txt { width: parent.width; text: p.player ? p.player.track : ""; font.weight: Font.DemiBold }
                Txt { width: parent.width; text: p.player ? p.player.artist : ""; color: Theme.sub; font.pixelSize: 12; visible: text !== "" }
            }
            Row {
                anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                Press { width: 34; height: 34; name: qsTr("Indietro"); onClicked: p.player.Previous(); Glyph { anchors.centerIn: parent; path: "M18 6v12l-9-6zM6 6v12" } }
                Press { width: 34; height: 34; name: qsTr("Riproduci o metti in pausa"); onClicked: p.player.PlayPause(); Glyph { anchors.centerIn: parent; path: p.player && p.player.playbackStatus === Mpris.PlaybackStatus.Playing ? "M8 5v14M16 5v14" : "M8 5l11 7-11 7z" } }
                Press { width: 34; height: 34; name: qsTr("Avanti"); onClicked: p.player.Next(); Glyph { anchors.centerIn: parent; path: "M6 6v12l9-6zM18 6v12" } }
            }
        }
        Slide {
            width: parent.width; name: qsTr("Volume"); enabled: p.sink
            path: p.sink && p.sink.muted ? "M4 9.500v5h3.500L12 18V6L7.500 9.500zM16 10l5 5M21 10l-5 5" : "M4 9.500v5h3.500L12 18V6L7.500 9.500zM16 9c1.500 2 1.500 4 0 6"
            value: p.sink ? p.sink.volume / 65536 : 0
            onMoved: { p.sink.muted = value === 0; p.sink.volume = Math.round(value * 65536) }
        }
        Repeater {
            model: lum.displays
            Slide {
                required property var model
                width: main.width; name: qsTr("Luminosità") + " " + (model.label ?? ""); from: .05
                path: "M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0M12 3v2M12 19v2M3 12h2M19 12h2"
                value: model.brightness / model.maxBrightness
                onMoved: lum.setBrightness(model.displayName, Math.round(value * model.maxBrightness))
            }
        }
    }
    Item {
        visible: p.page === "wifi"
        anchors.fill: parent; anchors.margins: 12
        Press { id: back; width: 36; height: 36; name: qsTr("Indietro"); onClicked: p.page = ""; Glyph { anchors.centerIn: parent; path: "M15 5l-7 7 7 7" } }
        Txt { anchors.left: back.right; anchors.leftMargin: 6; anchors.verticalCenter: back.verticalCenter; text: qsTr("Reti Wi-Fi"); font.pixelSize: 17; font.weight: Font.Bold }
        ListView {
            id: list
            anchors { fill: parent; topMargin: 44 }
            clip: true; spacing: 2; model: netlist
            delegate: Column {
                id: net
                required property var model
                readonly property bool active: model.ConnectionState === NM.Enums.Activated
                readonly property bool connecting: model.ConnectionState === NM.Enums.Activating
                readonly property bool saved: model.Uuid !== ""
                readonly property bool secure: model.SecurityType > 0
                readonly property bool asked: p.asking === model.ItemUniqueName
                function send() { if (pw.text.length >= 8) { nm.addAndActivateConnection(model.DevicePath, model.SpecificPath, pw.text); pw.text = ""; p.asking = "" } }
                width: list.width
                Press {
                    width: parent.width; height: 46; radius: 12; name: net.model.ItemUniqueName
                    onClicked: {
                        if (net.active) nm.deactivateConnection(net.model.ConnectionPath, net.model.DevicePath);
                        else if (net.saved) nm.activateConnection(net.model.ConnectionPath, net.model.DevicePath, net.model.SpecificPath);
                        else if (net.secure) { p.asking = net.asked ? "" : net.model.ItemUniqueName; if (net.asked) pw.forceActiveFocus() }
                        else nm.addAndActivateConnection(net.model.DevicePath, net.model.SpecificPath, "");
                    }
                    Txt { x: 12; y: net.active || net.connecting ? 5 : 13; width: parent.width - 60; text: net.model.ItemUniqueName; font.weight: net.active ? Font.Bold : Font.Normal }
                    Txt { x: 12; y: 25; visible: net.active || net.connecting; font.pixelSize: 12; color: Theme.sub; text: net.active ? qsTr("Connesso, tocca per scollegarti") : qsTr("Mi collego…") }
                    Row {
                        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        spacing: 2
                        Repeater { model: 4; Rectangle { required property int index; width: 4; height: 5 + index * 4; y: 17 - height; radius: 2; color: net.model.Signal > index * 25 ? Theme.ink : Theme.edge } }
                    }
                }
                C.TextField {
                    id: pw
                    visible: net.asked
                    x: 10; width: parent.width - 20; height: 42; echoMode: TextInput.Password; leftPadding: 14
                    color: Theme.ink; placeholderText: qsTr("Password, poi Invio"); placeholderTextColor: Theme.sub; font.family: Theme.font; font.pixelSize: 14
                    background: Rectangle { radius: 12; color: Theme.card; border.width: 1; border.color: Theme.accent }
                    onAccepted: net.send()
                }
            }
            Txt { visible: list.count === 0; anchors.centerIn: parent; color: Theme.sub; text: en.wirelessEnabled ? qsTr("Cerco le reti…") : qsTr("Il Wi-Fi è spento.") }
        }
    }
}
