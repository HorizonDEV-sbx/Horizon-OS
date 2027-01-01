// Il dock poggia sulla linea dell'orizzonte; sotto c'è il mare, dietro cui tramontano le finestre ridotte
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell
import org.kde.taskmanager as TaskManager
import org.horizon.shell

Window {
    id: w
    required property var shell
    readonly property int headroom: 72     // spazio trasparente per nomi e ingrandimento
    visible: true
    color: "transparent"
    width: screen.width; height: Theme.sea + Theme.dock + headroom
    LayerShell.Window.scope: "dock"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: Theme.sea + Theme.dock
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone

    function region() {
        const r = Qt.rect(pane.x, pane.y, pane.width, pane.height);
        Desk.blur(w, Theme.glass ? [r] : [], 22, true);
        Desk.input(w, [r, Qt.rect(0, height - Theme.sea, width, Theme.sea)]);
    }
    readonly property bool isGlass: Theme.glass
    onIsGlassChanged: region()
    onWidthChanged: region()
    Component.onCompleted: region()

    Landscape {
        id: water
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: Theme.sea; sea: true; sceneHeight: w.screen.height
        hour: Theme.hour; tint: Theme.tint; seaHeight: Theme.sea
    }
    Rectangle {
        id: pane
        anchors.horizontalCenter: parent.horizontalCenter
        y: w.headroom; height: Theme.dock
        width: row.width + Theme.dockPad * 2 + 8
        topLeftRadius: 22; topRightRadius: 22
        color: Theme.bar
        onWidthChanged: w.region()
        onXChanged: w.region()
        HoverHandler { id: hover; enabled: !Theme.calm }
        Row {
            id: row
            x: Theme.dockPad + 4; y: Theme.dockPad
            spacing: 8
            add: Transition { NumberAnimation { properties: "scale,opacity"; from: 0; to: 1; duration: Theme.ms; easing.type: Theme.springy } }
            move: Transition { NumberAnimation { properties: "x"; duration: Theme.ms; easing.type: Easing.OutCubic } }
            DockIcon {
                name: qsTr("Tutte le app"); pointerX: hover.hovered ? hover.point.position.x - row.x : -1e4
                onClicked: w.shell.toggle("launcher")
                Rectangle {
                    anchors.fill: parent; radius: width * .28; color: Theme.solid; clip: true
                    Rectangle {
                        width: 21; height: 21; radius: 11; color: Theme.sun
                        x: (parent.width - width) / 2
                        y: w.shell.open === "launcher" ? 9 : 14
                        Behavior on y { NumberAnimation { duration: Theme.ms; easing.type: Theme.springy } }
                    }
                    Rectangle { y: 27; width: parent.width; height: parent.height - 27; bottomLeftRadius: 13; bottomRightRadius: 13; color: Theme.solid }
                    Rectangle { x: 8; y: 26; width: 32; height: 2.5; radius: 2; color: "white" }
                    Rectangle { x: 15; y: 33; width: 18; height: 2.5; radius: 2; color: "white" }
                }
            }
            Rectangle { width: 2; height: 32; y: 8; radius: 1; color: Theme.edge }
            Repeater {
                model: w.shell.tasks
                DockIcon {
                    id: d
                    required property int index
                    required property var model
                    name: Desk.name(model.AppId || "", model.AppName || model.display || "")
                    running: !model.IsLauncher
                    current: model.IsActive === true
                    attention: model.IsDemandingAttention === true
                    starting: model.IsStartup === true
                    pointerX: hover.hovered ? hover.point.position.x - row.x : -1e4
                    function where() { return w.shell.tasks.makeModelIndex(index) }
                    onClicked: {
                        const t = w.shell.tasks;

                        w.shell.open = "";
                        if (model.IsLauncher) { jump(); t.requestActivate(where()); }
                        else if (model.IsGroupParent) Desk.overview();
                        else if (model.IsActive) t.requestToggleMinimized(where());
                        else t.requestActivate(where());
                    }
                    onMiddleClicked: w.shell.tasks.requestNewInstance(where())
                    onRightClicked: w.shell.panels.dockMenu(index, mapToItem(null, width / 2, 0).x)
                    // KWin anima la finestra verso questo punto quando la si riduce
                    function publish() {
                        if (!running) return;
                        const p = mapToItem(null, 0, 0);
                        w.shell.tasks.requestPublishDelegateGeometry(where(), Qt.rect(w.x + p.x, w.y + w.headroom + Theme.dock, width, 4), d);
                    }
                    onXChanged: later.restart()
                    onRunningChanged: later.restart()
                    Timer { id: later; interval: 400; running: true; onTriggered: d.publish() }
                    Connections { target: pane; function onXChanged() { later.restart() } }
                    Kirigami.Icon {
                        anchors.fill: parent
                        source: { const i = Desk.icon(d.model.AppId || "", ""); return i !== "" ? i : d.model.decoration }
                        smooth: true
                    }
                }
            }
        }
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: water.top; bottomMargin: -1 }
        height: 2; color: water.lineColor
    }
}
