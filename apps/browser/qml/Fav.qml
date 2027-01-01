// Icona di un sito; se non c'è, la sua iniziale
import QtQuick
import org.horizon.browser
Item {
    id: f
    property string icon
    property string url
    property int size: 16
    width: size; height: size
    // All'avvio l'archivio delle icone non è ancora pronto: si riprova poco dopo
    property int tries: 0
    onIconChanged: tries = 0
    Timer { interval: 800 * (f.tries + 1); running: f.icon !== "" && !i.visible && f.tries < 4; onTriggered: { i.source = ""; i.source = Qt.binding(() => f.icon); f.tries++ } }
    Image { id: i; anchors.fill: parent; cache: false; source: f.icon; sourceSize: Qt.size(f.size * 2, f.size * 2); smooth: true; mipmap: true; visible: status === Image.Ready && implicitWidth > 1 }
    Rectangle {
        anchors.fill: parent; visible: !i.visible; radius: f.size * .28
        color: Qt.hsla((host.charCodeAt(0) * 47 % 360) / 360, .45, .42, 1)
        readonly property string host: Store.pretty(f.url) || "·"
        Txt { anchors.centerIn: parent; text: parent.host[0].toUpperCase(); color: "white"; font.pixelSize: f.size * .6; font.weight: Font.Bold }
    }
}
