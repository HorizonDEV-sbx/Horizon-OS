// Misure, colori e tempi del desktop (docs/anteprime/desktop)
pragma Singleton
import QtQuick
import org.horizon.shell

QtObject {
    id: t
    readonly property string tint: Conf.tint
    readonly property var p: ({
        azzurro: { acc: "#2fb4e4", on: "#03222f", bg: "#0c1921", card2: "#1e3644", ink: "#eef6fa", sub: "#c9d9e3" },
        viola:   { acc: "#cc4df0", on: "#1d0526", bg: "#180c21", card2: "#33203f", ink: "#f6eefa", sub: "#d9c9e3" },
        grafite: { acc: "#d3d8de", on: "#15181c", bg: "#15181c", card2: "#2f343b", ink: "#f3f5f7", sub: "#ced4da" }
    })[tint]
    readonly property color accent: p.acc
    readonly property color accentInk: p.on
    readonly property color bg: p.bg
    readonly property color solid: p.card2
    readonly property color ink: p.ink
    readonly property color sub: p.sub
    readonly property color sun: "#ffde59"
    readonly property color sunInk: "#2a1c00"
    readonly property color card: Qt.rgba(1, 1, 1, .08)
    readonly property color hover: Qt.rgba(1, 1, 1, .15)
    readonly property color edge: Qt.rgba(1, 1, 1, .14)

    readonly property bool calm: Conf.motion === "leggere"
    readonly property bool big: Conf.motion === "spettacolari"
    readonly property int ms: calm ? 130 : big ? 620 : 340
    readonly property int springy: calm ? Easing.OutQuad : Easing.OutBack

    // Senza sfocatura (animazioni leggere o scheda video che non la regge) i pannelli sono quasi pieni
    readonly property bool glass: !calm && Desk.blurAvailable && Conf.transparency > 0
    readonly property color pane: Qt.alpha(bg, glass ? 1 - Conf.transparency * .85 : .97)
    readonly property color bar: Qt.alpha(bg, glass ? 1 - Conf.transparency : .97)

    readonly property int sea: 44          // mare sotto la linea dell'orizzonte
    readonly property int icon: 48
    readonly property int dockPad: 10
    readonly property int dock: icon + dockPad * 2
    readonly property int barHeight: 34
    readonly property int radius: 20
    readonly property string font: "Noto Sans"

    // Ora mostrata dal paesaggio
    property date now: new Date()
    readonly property real realHour: now.getHours() + now.getMinutes() / 60
    property real hour: Conf.hour >= 0 ? Conf.hour : realHour
    Behavior on hour { enabled: !t.calm; NumberAnimation { duration: 1500; easing.type: Easing.InOutQuad } }
    readonly property Timer tick: Timer {
        running: true; repeat: true; triggeredOnStart: true
        interval: 60050 - (t.now.getSeconds() * 1000 + t.now.getMilliseconds())
        onTriggered: t.now = new Date()
    }
}
