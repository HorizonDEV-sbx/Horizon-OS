import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic as C
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell
import org.kde.taskmanager as TaskManager
import org.kde.plasma.private.sessions as Sessions
import org.horizon.shell

Window {
    id: w
    required property var shell
    readonly property string open: shell.open
    property var target: null              // app del menu del dock
    readonly property var panes: [launcher, control, calendar, menu, dockmenu, traymenu]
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
        if (open === "launcher") { search.text = ""; search.forceActiveFocus(); grid.intro(); }
        if (open === "control") Desk.readPowerSaver();
    }
    function dockMenu(index, x) { target = index; dockmenu.at = x; shell.open = shell.open === "dock" ? "" : "dock" }
    function close() { shell.open = "" }

    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onClicked: w.close() }
    Shortcut { sequence: "Escape"; onActivated: w.close() }

    // ---------- tutte le app ----------
    Pane {
        id: launcher
        shown: w.open === "launcher"
        width: Math.min(700, w.width - 24); height: Math.min(470, w.height - 16)
        x: (w.width - width) / 2; y: w.height - height - 8; from: height * .7
        property var apps: Desk.apps(search.text)
        Connections { target: Desk; function onAppsChanged() { launcher.apps = Qt.binding(() => Desk.apps(search.text)) } }
        C.TextField {
            id: search
            x: 18; y: 18; width: parent.width - 36; height: 44; leftPadding: 16
            color: Theme.ink; placeholderText: qsTr("Cerca un'app"); placeholderTextColor: Theme.sub
            font.family: Theme.font; font.pixelSize: 15
            selectionColor: Theme.accent; selectedTextColor: Theme.accentInk
            background: Rectangle { radius: 14; color: Theme.card; border.width: 1; border.color: search.activeFocus ? Theme.accent : Theme.edge }
            Keys.onReturnPressed: grid.start(grid.currentIndex)
            Keys.onEnterPressed: grid.start(grid.currentIndex)
            Keys.onDownPressed: grid.moveCurrentIndexDown()
            Keys.onUpPressed: grid.moveCurrentIndexUp()
            Keys.onTabPressed: grid.moveCurrentIndexRight()
            Keys.onBacktabPressed: grid.moveCurrentIndexLeft()
            onTextChanged: grid.currentIndex = 0
        }
        GridView {
            id: grid
            anchors { fill: parent; margins: 14; topMargin: 76 }
            clip: true
            readonly property int cols: Math.floor(width / 108)
            cellWidth: width / cols; cellHeight: 104
            model: launcher.apps
            property int wave: 0
            function intro() { positionViewAtBeginning(); if (!Theme.calm) wave++ }
            function start(i) { const a = launcher.apps[i]; if (a) { Desk.launch(a.id); w.close(); } }
            C.ScrollBar.vertical: C.ScrollBar { visible: size < 1; contentItem: Rectangle { implicitWidth: 5; radius: 3; color: Theme.edge } }
            delegate: Item {
                id: cell
                required property int index
                required property var modelData
                width: grid.cellWidth; height: grid.cellHeight
                Connections { target: grid; function onWaveChanged() { if (cell.index < 42) rise.restart() } }
                transform: Translate { id: sh }
                SequentialAnimation {
                    id: rise
                    PropertyAction { target: sh; property: "y"; value: Theme.big ? 90 : 36 }
                    PropertyAction { target: cell; property: "opacity"; value: 0 }
                    PauseAnimation { duration: cell.index * (Theme.big ? 26 : 12) }
                    ParallelAnimation {
                        NumberAnimation { target: sh; property: "y"; to: 0; duration: Theme.ms * 1.2; easing.type: Easing.OutCubic }
                        NumberAnimation { target: cell; property: "opacity"; to: 1; duration: Theme.ms }
                    }
                }
                Rectangle {
                    anchors.fill: parent; anchors.margins: 2; radius: 16
                    color: ma.containsMouse || (grid.currentIndex === cell.index && search.text !== "") ? Theme.hover : "transparent"
                }
                Kirigami.Icon { id: ic; source: cell.modelData.icon; width: 48; height: 48; anchors.horizontalCenter: parent.horizontalCenter; y: ma.containsMouse && !Theme.calm ? 9 : 13; Behavior on y { NumberAnimation { duration: Theme.ms / 2; easing.type: Theme.springy } } }
                Txt { text: cell.modelData.name; y: 70; x: 6; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 13 }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: grid.start(cell.index) }
                Accessible.role: Accessible.Button; Accessible.name: modelData.name; Accessible.onPressAction: grid.start(index)
            }
        }
        Txt { visible: launcher.apps.length === 0; anchors.centerIn: parent; text: qsTr("Nessuna app con questo nome."); color: Theme.sub }
    }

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
