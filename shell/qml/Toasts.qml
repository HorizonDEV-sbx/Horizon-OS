// Notifiche a comparsa e indicatore di volume/luminosità
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell
import org.kde.notificationmanager as Notif
import org.horizon.shell

QtObject {
    id: t
    required property var screen
    readonly property bool server: Notif.Server.valid      // registra il servizio delle notifiche
    readonly property Notif.Settings settings: Notif.Settings { }
    readonly property Notif.Notifications popups: Notif.Notifications {
        limit: 4; showExpired: false; showDismissed: false; showJobs: false
        blacklistedDesktopEntries: t.settings.popupBlacklistedApplications
        sortMode: Notif.Notifications.SortByTypeAndUrgency; groupMode: Notif.Notifications.GroupDisabled
        showNotifications: !(t.settings.notificationsInhibitedUntil > Theme.now)
        urgencies: Notif.Notifications.CriticalUrgency | Notif.Notifications.NormalUrgency | (t.settings.lowPriorityPopups ? Notif.Notifications.LowUrgency : 0)
    }
    // La lista non si aggiorna finché la sua finestra è nascosta: il numero si legge dal modello
    property int waiting: 0
    function recount() { waiting = popups.rowCount() }
    readonly property Connections counter: Connections {
        target: t.popups
        function onRowsInserted() { Qt.callLater(t.recount) }
        function onRowsRemoved() { Qt.callLater(t.recount) }
        function onModelReset() { Qt.callLater(t.recount) }
    }
    readonly property Window notes: Window {
        id: w
        screen: t.screen
        color: "transparent"
        visible: t.waiting > 0 || linger.running
        width: 372; height: Math.max(1, Math.min(screen.height - 200, list.contentHeight + 16))
        LayerShell.Window.scope: "notification"
        LayerShell.Window.layer: LayerShell.Window.LayerOverlay
        LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorRight
        LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
        Timer { id: linger; interval: Theme.ms + 80 }
        function glass() { const r = []; if (Theme.glass) for (let i = 0; i < list.count; i++) { const it = list.itemAtIndex(i); if (it && it.opacity > .3) r.push(Qt.rect(it.x + list.x, it.y + list.y, it.width, it.height)) } Desk.blur(w, r, 16) }
        ListView {
            id: list
            x: 4; y: 8; width: parent.width - 12; height: parent.height; spacing: 8; interactive: false
            model: t.popups
            onCountChanged: linger.restart()
            delegate: Note {
                id: note
                popup: true; width: list.width
                onXChanged: w.glass(); onYChanged: w.glass(); onOpacityChanged: w.glass(); onHeightChanged: w.glass()
                readonly property var mi: t.popups.index(index, 0)
                readonly property int life: model.timeout === 0 || model.urgency === Notif.Notifications.CriticalUrgency ? 0 : model.timeout > 0 ? model.timeout : t.settings.popupTimeout
                Timer { interval: note.life; running: note.life > 0 && !note.hovered; onTriggered: t.popups.expire(note.mi) }
                onDismissed: t.popups.close(mi)
                onActivated: { if (model.hasDefaultAction) t.popups.invokeDefaultAction(mi, Notif.Notifications.Close); else t.popups.close(mi) }
                onAction: name => t.popups.invokeAction(mi, name, Notif.Notifications.Close)
            }
            add: Transition { NumberAnimation { property: "x"; from: Theme.calm ? 0 : 380; to: 0; duration: Theme.ms * 1.2; easing.type: Easing.OutCubic } NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.ms } }
            remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.ms * .7 } }
            displaced: Transition { NumberAnimation { property: "y"; duration: Theme.ms; easing.type: Easing.OutCubic } NumberAnimation { property: "opacity"; to: 1; duration: Theme.ms } NumberAnimation { property: "x"; to: 0; duration: Theme.ms } }
        }
    }
    readonly property Window osd: Window {
        id: o
        screen: t.screen
        color: "transparent"
        width: 300; height: 64
        visible: hide.running || box.opacity > 0
        LayerShell.Window.scope: "on-screen-display"
        LayerShell.Window.layer: LayerShell.Window.LayerOverlay
        LayerShell.Window.anchors: LayerShell.Window.AnchorBottom
        LayerShell.Window.margins.bottom: 24
        LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
        property string icon; property string label; property int percent: -1
        function show(i, p, l) { icon = i; percent = p; label = l; hide.restart() }
        onVisibleChanged: if (visible) Desk.blur(o, Theme.glass ? [Qt.rect(0, 0, width, height)] : [], 20)
        Timer { id: hide; interval: 1600 }
        Connections { target: Osd; function onOsdProgress(i, p, l) { o.show(i, p, l) } function onOsdText(i, l) { o.show(i, -1, l) } }
        Rectangle {
            id: box
            anchors.fill: parent; radius: 20; color: Theme.pane; border.width: 1; border.color: Theme.edge
            opacity: hide.running ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.ms } }
            Kirigami.Icon { x: 18; width: 26; height: 26; anchors.verticalCenter: parent.verticalCenter; source: o.icon; isMask: true; color: Theme.ink }
            Txt { x: 58; y: o.percent < 0 ? 22 : 11; width: 220; text: o.percent < 0 ? o.label : o.label + "  " + o.percent + "%"; font.weight: Font.DemiBold }
            Rectangle {
                visible: o.percent >= 0; x: 58; y: 38; width: 222; height: 8; radius: 4; color: Qt.rgba(1, 1, 1, .22)
                Rectangle { height: 8; radius: 4; color: Theme.accent; width: parent.width * Math.min(100, o.percent) / 100; Behavior on width { NumberAnimation { duration: 120 } } }
            }
        }
    }
}
