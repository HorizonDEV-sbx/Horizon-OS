// Tutte le app, a tutto schermo: icone grandi a pagine, ricerca in alto, tramonto dietro al dock come nell'icona
import QtQuick
import QtQuick.Controls.Basic as C
import QtQuick.Effects
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell
import org.horizon.shell

Window {
    id: w
    required property var shell
    readonly property bool shown: shell.open === "launcher"
    readonly property bool busy: t > 0
    property real t: shown ? 1 : 0
    Behavior on t { NumberAnimation { duration: Theme.ms; easing.type: Easing.OutCubic } }
    color: "transparent"
    visible: shown || busy
    width: screen.width; height: screen.height
    LayerShell.Window.scope: "horizon-launchpad"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: -1     // copre tutto; solo il dock sale di un livello e resta davanti
    LayerShell.Window.keyboardInteractivity: shown ? LayerShell.Window.KeyboardInteractivityExclusive : LayerShell.Window.KeyboardInteractivityNone

    onShownChanged: if (shown) { search.text = ""; pages.positionViewAtBeginning(); pages.currentIndex = 0; current = -1; search.forceActiveFocus() }

    property var apps: Desk.apps(search.text)
    Connections { target: Desk; function onAppsChanged() { w.apps = Qt.binding(() => Desk.apps(search.text)) } }
    property int current: -1                // app scelta con la tastiera
    readonly property real horizon: height - Theme.sea
    readonly property real gridTop: Theme.barHeight + 78
    readonly property real gridHeight: horizon - Theme.dock - 46 - gridTop
    readonly property int cols: Math.max(3, Math.min(7, Math.floor(width * .86 / 120)))
    readonly property int rows: Math.max(2, Math.min(5, Math.floor(gridHeight / 118)))
    readonly property int per: cols * rows
    readonly property real cellW: Math.min(200, width * .86 / cols)
    readonly property real cellH: gridHeight / rows
    readonly property real iconSize: Math.max(56, Math.min(104, cellH - 48, cellW - 32))
    function close() { shell.open = "" }
    function start(i) { const a = apps[i]; if (a) { Desk.launch(a.id); close() } }
    function move(d) {
        if (!apps.length) return;
        current = current < 0 ? pages.currentIndex * per : Math.max(0, Math.min(apps.length - 1, current + d));
        pages.currentIndex = Math.floor(current / per);
    }
    function page(d) { pages.currentIndex = Math.max(0, Math.min(pages.count - 1, pages.currentIndex + d)); current = -1 }

    // Lo sfondo del desktop sfocato, senza le finestre: i nomi si leggono sempre. Scuro in alto, luce del tramonto sull'orizzonte
    Item {
        anchors.fill: parent; opacity: w.t
        Landscape {
            id: land
            anchors.fill: parent; hour: Theme.hour; tint: Theme.tint; seaHeight: Theme.sea; visible: !soft.visible
            layer.enabled: soft.visible; layer.smooth: true; layer.textureSize: Qt.size(width / 4, height / 4)     // tanto è sfocato: un sedicesimo del lavoro
        }
        MultiEffect { id: soft; anchors.fill: parent; visible: !Theme.calm; source: land; blurEnabled: true; blur: 1; blurMax: 16; autoPaddingEnabled: false }
        Rectangle {
            width: parent.width; height: w.horizon
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.alpha(Theme.bg, .66) }
                GradientStop { position: .7; color: Qt.alpha(Theme.bg, .46) }
                GradientStop { position: 1; color: Qt.rgba(.35, .18, .05, Theme.tint === "grafite" ? .1 : .3) }
            }
        }
    }
    MouseArea {
        anchors.fill: parent; acceptedButtons: Qt.AllButtons; onClicked: w.close()
        property real turned: 0
        onWheel: e => {
            if (still.running) return;
            turned += Math.abs(e.angleDelta.x) > Math.abs(e.angleDelta.y) ? e.angleDelta.x : e.angleDelta.y;
            if (Math.abs(turned) >= 90) { w.page(turned < 0 ? 1 : -1); turned = 0; still.restart() }
        }
        Timer { id: still; interval: 320 }
    }
    Shortcut { sequence: "Escape"; onActivated: search.text !== "" ? search.text = "" : w.close() }

    Item {
        id: scene
        anchors.fill: parent
        opacity: Math.min(1, w.t * 1.3)
        scale: Theme.calm ? 1 : 1 + (1 - w.t) * (Theme.big ? .28 : .14)     // arriva da davanti, come se atterrasse

        C.TextField {
            id: search
            anchors.horizontalCenter: parent.horizontalCenter
            y: Theme.barHeight + 22; width: 280; height: 34; leftPadding: 36; rightPadding: 12; verticalAlignment: TextInput.AlignVCenter
            color: "white"; placeholderText: qsTr("Cerca"); placeholderTextColor: Qt.rgba(1, 1, 1, .72)
            font.family: Theme.font; font.pixelSize: 14
            selectionColor: Theme.accent; selectedTextColor: Theme.accentInk
            background: Rectangle { radius: 10; color: Qt.rgba(1, 1, 1, .16); border.width: 1; border.color: Qt.rgba(1, 1, 1, search.text !== "" ? .6 : .3) }
            Glyph { x: 11; anchors.verticalCenter: parent.verticalCenter; size: 16; color: Qt.rgba(1, 1, 1, .8); path: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14M16 16l5 5" }
            Keys.onReturnPressed: w.start(Math.max(0, w.current))
            Keys.onEnterPressed: w.start(Math.max(0, w.current))
            Keys.onPressed: e => {
                const k = { [Qt.Key_Down]: w.cols, [Qt.Key_Up]: -w.cols, [Qt.Key_Tab]: 1, [Qt.Key_Backtab]: -1 }[e.key];
                if (k !== undefined) w.move(k);
                else if (e.key === Qt.Key_Right && cursorPosition === length) w.move(1);
                else if (e.key === Qt.Key_Left && (length === 0 || w.current > 0)) w.move(-1);
                else if (e.key === Qt.Key_PageDown) w.page(1);
                else if (e.key === Qt.Key_PageUp) w.page(-1);
                else return;
                e.accepted = true;
            }
            onTextChanged: { w.current = text !== "" ? 0 : -1; pages.currentIndex = 0 }
        }

        ListView {
            id: pages
            y: w.gridTop; width: parent.width; height: w.gridHeight
            orientation: ListView.Horizontal; snapMode: ListView.SnapOneItem; highlightRangeMode: ListView.StrictlyEnforceRange
            highlightMoveDuration: Theme.calm ? 1 : Theme.ms * 1.3
            boundsBehavior: Flickable.DragOverBounds
            cacheBuffer: width * 2
            model: Math.ceil(w.apps.length / w.per)
            delegate: Item {
                id: page
                required property int index
                width: pages.width; height: pages.height
                MouseArea { anchors.fill: parent; onClicked: w.close() }
                Grid {
                    anchors.horizontalCenter: parent.horizontalCenter
                    columns: w.cols
                    Repeater {
                        model: Math.max(0, Math.min(w.per, w.apps.length - page.index * w.per))
                        Item {
                            id: cell
                            required property int index
                            readonly property int at: page.index * w.per + index
                            readonly property var app: w.apps[at] ?? { name: "", icon: "", id: "" }
                            width: w.cellW; height: w.cellH
                            Rectangle {
                                visible: w.current === cell.at
                                anchors { horizontalCenter: parent.horizontalCenter; top: ic.top; topMargin: -8 }
                                width: w.iconSize + 28; height: w.iconSize + 44; radius: 18; color: Qt.rgba(1, 1, 1, .2)
                            }
                            Kirigami.Icon {
                                id: ic
                                source: cell.app.icon
                                width: w.iconSize; height: width
                                anchors.horizontalCenter: parent.horizontalCenter
                                y: (cell.height - w.iconSize - 30) / 2
                                opacity: ma.pressed ? .65 : 1
                                scale: ma.containsMouse && !Theme.calm ? 1.07 : 1
                                Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutQuad } }
                            }
                            Txt {
                                anchors { horizontalCenter: parent.horizontalCenter; top: ic.bottom; topMargin: 7 }
                                width: Math.min(implicitWidth, cell.width - 8); horizontalAlignment: Text.AlignHCenter
                                text: cell.app.name; color: "white"; font.pixelSize: 13; font.weight: Font.Medium
                                style: Text.Raised; styleColor: Qt.rgba(0, 0, 0, .45)
                            }
                            MouseArea { id: ma; anchors.centerIn: ic; width: w.iconSize + 12; height: w.iconSize + 36; hoverEnabled: true; onClicked: w.start(cell.at) }
                            Accessible.role: Accessible.Button; Accessible.name: app.name; Accessible.onPressAction: w.start(at)
                        }
                    }
                }
            }
        }
        Row {
            visible: pages.count > 1
            anchors.horizontalCenter: parent.horizontalCenter
            y: w.gridTop + w.gridHeight + 12; spacing: 4
            Repeater {
                model: pages.count
                Item {
                    id: dot
                    required property int index
                    width: 18; height: 18
                    Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: pages.currentIndex === dot.index ? "white" : Qt.rgba(1, 1, 1, .35) }
                    MouseArea { anchors.fill: parent; onClicked: w.page(dot.index - pages.currentIndex) }
                    Accessible.role: Accessible.Button; Accessible.name: qsTr("Pagina %1").arg(index + 1); Accessible.onPressAction: w.page(index - pages.currentIndex)
                }
            }
        }
        Txt { visible: w.apps.length === 0; anchors.centerIn: parent; text: qsTr("Nessuna app con questo nome."); color: "white"; font.pixelSize: 18 }
    }
}
