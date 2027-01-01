// Pagina iniziale: il paesaggio dell'ora che è, la ricerca e i siti preferiti
import QtQuick
import org.horizon.sky
import org.horizon.browser

Item {
    id: s
    required property var win
    readonly property var sites: Store.bookmarks.length ? Store.bookmarks.slice(0, 12) : Store.frequent(6)
    readonly property int across: Math.max(2, Math.min(6, Math.floor((width - 60) / 112)))
    Landscape { anchors.fill: parent; hour: s.win.priv ? 1 : Theme.hour; tint: s.win.priv ? "viola" : Theme.tint; seaHeight: Math.max(44, s.height * .1) }
    Rectangle { anchors.fill: parent; color: Qt.rgba(0, .05, .1, .28) }
    MouseArea { anchors.fill: parent; onClicked: s.win.focusBar() }
    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.max(28, parent.height * .17); spacing: 26; width: Math.min(560, parent.width - 48)
        Txt {
            anchors.horizontalCenter: parent.horizontalCenter; font.pixelSize: 32; font.weight: Font.Bold; color: "white"
            text: { if (s.win.priv) return qsTr("Finestra privata"); const h = new Date().getHours(); return h < 5 ? qsTr("Buonanotte") : h < 13 ? qsTr("Buongiorno") : h < 18 ? qsTr("Buon pomeriggio") : qsTr("Buonasera") }
        }
        Rectangle {
            width: parent.width; height: 50; radius: 25; color: Qt.rgba(0, .06, .1, .5); border.width: 1; border.color: Qt.rgba(1, 1, 1, .35)
            Glyph { x: 18; anchors.verticalCenter: parent.verticalCenter; size: 20; color: "white"; path: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14M16 16l5 5" }
            Txt { x: 50; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 70; color: Qt.rgba(1, 1, 1, .85); font.pixelSize: 16; text: qsTr("Cerca con %1 o scrivi un indirizzo").arg(Store.engine) }
            MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onClicked: s.win.focusBar() }
        }
        Txt {
            visible: s.win.priv; width: parent.width; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; color: "white"; font.pixelSize: 15; lineHeight: 1.35
            text: qsTr("Quando la chiudi, cronologia, cookie e accessi ai siti spariscono. I file scaricati e i preferiti restano.\nI siti e chi gestisce la tua rete possono comunque vedere cosa visiti.")
        }
        Grid {
            visible: !s.win.priv; anchors.horizontalCenter: parent.horizontalCenter; columns: s.across; columnSpacing: 12; rowSpacing: 14
            Repeater {
                model: s.sites
                Item {
                    id: site
                    required property var modelData
                    width: 92; height: 100
                    Rectangle {
                        id: tile
                        width: 64; height: 64; radius: 16; anchors.horizontalCenter: parent.horizontalCenter
                        color: m.containsMouse ? Qt.rgba(1, 1, 1, .34) : Qt.rgba(1, 1, 1, .2); border.width: 1; border.color: Qt.rgba(1, 1, 1, .3)
                        Fav { anchors.centerIn: parent; size: 34; icon: site.modelData.icona || ""; url: site.modelData.url }
                    }
                    Txt { anchors { top: tile.bottom; topMargin: 8; horizontalCenter: parent.horizontalCenter } width: parent.width; horizontalAlignment: Text.AlignHCenter; color: "white"; font.pixelSize: 12; text: site.modelData.titolo || Store.pretty(site.modelData.url) }
                    MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.MiddleButton; onClicked: e => e.button === Qt.MiddleButton ? s.win.newTab(site.modelData.url, true) : s.win.page.go(site.modelData.url) }
                    Accessible.role: Accessible.Link; Accessible.name: modelData.titolo || ""; Accessible.onPressAction: s.win.page.go(modelData.url)
                }
            }
        }
    }
}
