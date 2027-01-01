import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell
import org.kde.taskmanager as TaskManager
import org.kde.plasma.private.battery as Battery
import org.horizon.shell

Window {
    id: w
    required property var shell
    visible: true
    color: "transparent"
    width: screen.width; height: Theme.barHeight
    LayerShell.Window.scope: "dock"
    LayerShell.Window.layer: shell.launchpad.visible ? LayerShell.Window.LayerBottom : LayerShell.Window.LayerTop   // "Tutte le app" la copre
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: Theme.barHeight
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    function glass() { Desk.blur(w, Theme.glass ? [Qt.rect(0, 0, width, height)] : [], 0) }
    onWidthChanged: glass()
    Component.onCompleted: glass()
    readonly property bool isGlass: Theme.glass
    onIsGlassChanged: glass()
    // Nome dell'app in primo piano; con un pannello aperto resta quello di prima
    property string title: qsTr("Scrivania")
    function findTitle() {
        if (shell.open !== "") return;
        const t = shell.tasks, a = t.activeTask;
        title = a.valid ? Desk.name(t.data(a, TaskManager.AbstractTasksModel.AppId) || "", t.data(a, TaskManager.AbstractTasksModel.AppName) || "") : qsTr("Scrivania");
    }
    Timer { id: settle; interval: 120; running: true; onTriggered: w.findTitle() }
    Connections { target: w.shell.tasks; function onActiveTaskChanged() { settle.restart() } function onDataChanged() { settle.restart() } }
    Connections { target: w.shell; function onOpenChanged() { settle.restart() } }

    Rectangle { anchors.fill: parent; color: Theme.bar }
    RowLayout {
        anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8
        spacing: 2
        Press {
            implicitWidth: 38; implicitHeight: 28; name: qsTr("Menu Horizon"); on: w.shell.open === "menu"
            onClicked: w.shell.toggle("menu")
            Rectangle { x: 13; y: 8; width: 12; height: 12; radius: 6; color: Theme.sun }
            Rectangle { x: 9; y: 15; width: 20; height: 2; radius: 1; color: Theme.ink }
            Rectangle { x: 13; y: 19; width: 12; height: 2; radius: 1; color: Theme.ink }
        }
        Txt { text: w.title; font.weight: Font.Bold; Layout.leftMargin: 6; Layout.rightMargin: 6; Layout.maximumWidth: 260 }
        Press {
            implicitWidth: lbl.implicitWidth + 20; implicitHeight: 28; name: lbl.text
            onClicked: { w.shell.open = ""; Desk.overview() }
            Txt { id: lbl; anchors.centerIn: parent; text: qsTr("Panoramica") }
        }
        Item { Layout.fillWidth: true }
        Repeater {
            model: Tray.items
            Press {
                id: ti
                required property var modelData
                visible: !modelData.hidden
                implicitWidth: 30; implicitHeight: 28; name: modelData.title
                function at() { return mapToItem(null, width / 2, 0).x }
                function menu() { w.shell.panels.trayAt = at(); Tray.openMenu(modelData.id) }
                onClicked: modelData.menuOnly ? menu() : Tray.activate(modelData.id, at(), Theme.barHeight)
                MouseArea { anchors.fill: parent; acceptedButtons: Qt.RightButton | Qt.MiddleButton; onClicked: e => e.button === Qt.RightButton ? ti.menu() : Tray.secondary(ti.modelData.id, ti.at(), Theme.barHeight) }
                Kirigami.Icon { anchors.centerIn: parent; width: 18; height: 18; source: ti.modelData.icon }
                Rectangle { visible: ti.modelData.attention; width: 7; height: 7; radius: 4; color: Theme.sun; x: 21; y: 3 }
            }
        }
        Press {
            implicitWidth: st.implicitWidth + 20; implicitHeight: 28; name: qsTr("Centro di controllo"); on: w.shell.open === "control"
            onClicked: w.shell.toggle("control")
            Row {
                id: st
                anchors.centerIn: parent; spacing: 10
                Glyph { path: "M4 10c5-4.500 11-4.500 16 0M7.500 14c3-2.500 6-2.500 9 0M12 18h.01" }
                Glyph { path: "M4 9.500v5h3.500L12 18V6L7.500 9.500zM16 9c1.500 2 1.500 4 0 6" }
                Glyph { visible: bat.hasInternalBatteries; path: "M3 8h15v8H3zM21 11v2" }
                Txt { visible: bat.hasInternalBatteries; text: bat.percent + "%"; anchors.verticalCenter: parent.verticalCenter }
            }
        }
    }
    Battery.BatteryControlModel { id: bat }
    Press {
        anchors.centerIn: parent
        width: clk.implicitWidth + 24; height: 28; name: qsTr("Calendario e notifiche"); on: w.shell.open === "calendar"
        onClicked: w.shell.toggle("calendar")
        Txt { id: clk; anchors.centerIn: parent; text: Qt.formatTime(Theme.now, "HH:mm"); font.weight: Font.DemiBold; font.pixelSize: 15 }
    }
}
