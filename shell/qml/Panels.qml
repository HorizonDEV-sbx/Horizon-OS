import QtQuick
import QtQuick.Layouts
import org.kde.layershell as LayerShell
import org.kde.taskmanager as TaskManager
import org.kde.plasma.private.sessions as Sessions
import org.horizon.shell

Window {
    id: w
    required property var shell
    readonly property string open: shell.open === "launcher" ? "" : shell.open     // le app hanno la loro finestra (Launchpad)
    property var target: null              // app del menu del dock
    readonly property var panes: [control, calendar, menu, dockmenu, traymenu]
    readonly property bool any: open !== "" || panes.some(p => p.busy)
    color: "transparent"
    visible: any
    width: screen.width; height: screen.height
    LayerShell.Window.scope: "horizon-panels"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: 0     // fra la barra e il dock: chi esce verso il basso sparisce dietro al dock
    LayerShell.Window.keyboardInteractivity: open === "" ? LayerShell.Window.KeyboardInteractivityNone : LayerShell.Window.KeyboardInteractivityExclusive

    readonly property var rects: panes.filter(p => p.t > .25).map(p => p.area)
    onRectsChanged: Desk.blur(w, Theme.glass ? rects : [], Theme.radius)
    onVisibleChanged: if (visible) Desk.blur(w, Theme.glass ? rects : [], Theme.radius)
    onOpenChanged: {
        if (open === "control") Desk.readPowerSaver();
    }
    function dockMenu(index, x) { target = index; dockmenu.at = x; shell.open = shell.open === "dock" ? "" : "dock" }
    function close() { shell.open = "" }

    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onClicked: w.close() }
    Shortcut { sequence: "Escape"; onActivated: w.close() }

    // ---------- centro di controllo ----------
    ControlCenter { id: control; shown: w.open === "control"; x: w.width - width - 8; y: 8; shell: w.shell; maxHeight: w.height - 16 }

    // ---------- calendario e notifiche ----------
    CalendarPane { id: calendar; shown: w.open === "calendar"; x: (w.width - width) / 2; y: 8; maxHeight: w.height - 16 }

    // ---------- menu Horizon ----------
    Sessions.SessionManagement { id: session }
    Pane {
        id: menu
        shown: w.open === "menu"
        x: 8; y: 8; width: 250; height: mcol.height + 16
        Column {
            id: mcol
            x: 8; y: 8; width: parent.width - 16
            MenuRow { text: qsTr("Informazioni su questo PC"); onClicked: { w.close(); Desk.launch("org.horizon.specsheet.desktop") } }
            MenuRow { text: qsTr("Impostazioni"); onClicked: { w.close(); Desk.launch("systemsettings.desktop") } }
            MenuRow { text: qsTr("Aggiornamenti"); onClicked: { w.close(); Desk.launch("org.horizon.update.desktop") } }
            Rectangle { width: parent.width - 20; height: 1; x: 10; color: Theme.edge }
            MenuRow { text: qsTr("Blocca lo schermo"); onClicked: { w.close(); Desk.lock() } }
            MenuRow { text: qsTr("Sospendi"); visible: session.canSuspend; onClicked: { w.close(); session.suspend() } }
            MenuRow { text: qsTr("Spegni, riavvia o esci"); onClicked: { w.close(); Desk.logoutPrompt() } }
        }
    }

    // ---------- menu delle app in background ----------
    property real trayAt: 0
    Connections {
        target: Tray
        enabled: w.shell.primary
        function onMenuReady(id, entries) { traymenu.app = id; traymenu.entries = entries; w.shell.open = "tray" }
    }
    Pane {
        id: traymenu
        property string app
        property var entries: []
        shown: w.open === "tray"
        width: 270; height: Math.min(tcol.height + 16, w.height - 16); clip: true
        x: Math.max(8, Math.min(w.width - width - 8, w.trayAt - width / 2)); y: 8
        Flickable {
            anchors.fill: parent; anchors.margins: 8; contentHeight: tcol.height; clip: true
            Column {
                id: tcol
                width: parent.width
                Repeater {
                    model: traymenu.entries
                    Item {
                        id: te
                        required property var modelData
                        width: tcol.width; height: modelData.separator ? 9 : 36
                        Rectangle { visible: te.modelData.separator; x: 10; y: 4; width: parent.width - 20; height: 1; color: Theme.edge }
                        MenuRow {
                            visible: !te.modelData.separator; enabled: te.modelData.enabled; height: 36; opacity: enabled ? 1 : .6
                            text: "   ".repeat(te.modelData.depth) + (te.modelData.checked ? "✓ " : "") + te.modelData.text
                            onClicked: { w.close(); Tray.choose(traymenu.app, te.modelData.id) }
                        }
                    }
                }
            }
        }
    }

    // ---------- clic destro sul dock ----------
    Pane {
        id: dockmenu
        property real at: 0
        readonly property var tasks: w.shell.tasks
        readonly property var idx: w.target !== null && (shown || busy) ? tasks.makeModelIndex(w.target) : null
        function role(r) { return idx ? tasks.data(idx, r) : undefined }
        readonly property url launcherUrl: role(TaskManager.AbstractTasksModel.LauncherUrlWithoutIcon) ?? ""
        readonly property bool isWindow: idx ? !role(TaskManager.AbstractTasksModel.IsLauncher) : false
        readonly property bool isPinned: shown && tasks.launcherPosition(launcherUrl) >= 0
        shown: w.open === "dock"
        width: 230; height: dcol.height + 16; from: 40
        x: Math.max(8, Math.min(w.width - width - 8, at - width / 2)); y: w.height - height - 8
        Column {
            id: dcol
            x: 8; y: 8; width: parent.width - 16
            MenuRow { text: qsTr("Nuova finestra"); onClicked: { dockmenu.tasks.requestNewInstance(dockmenu.idx); w.close() } }
            MenuRow { text: dockmenu.isPinned ? qsTr("Togli dal dock") : qsTr("Tieni nel dock"); visible: dockmenu.launcherUrl.toString() !== ""
                onClicked: { dockmenu.isPinned ? dockmenu.tasks.requestRemoveLauncher(dockmenu.launcherUrl) : dockmenu.tasks.requestAddLauncher(dockmenu.launcherUrl); w.close() } }
            MenuRow { text: qsTr("Chiudi"); visible: dockmenu.isWindow; onClicked: { dockmenu.tasks.requestClose(dockmenu.idx); w.close() } }
        }
    }
}
