// Gli stessi colori e tempi del desktop, letti dalle sue preferenze
pragma Singleton
import QtQuick
import org.horizon.sky
import org.horizon.browser

QtObject {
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
    readonly property color card: Qt.rgba(1, 1, 1, .08)
    readonly property color hover: Qt.rgba(1, 1, 1, .15)
    readonly property color edge: Qt.rgba(1, 1, 1, .14)
    readonly property bool calm: Conf.motion === "leggere"
    readonly property int ms: calm ? 120 : Conf.motion === "spettacolari" ? 420 : 240
    readonly property bool glass: !calm && Store.blurAvailable && Conf.transparency > 0
    // Un po' meno trasparente dei pannelli del desktop: sopra ci si legge e si scrive
    function bar(priv) { return Qt.alpha(priv ? "#24103a" : bg, glass ? 1 - Conf.transparency * .7 : 1) }
    readonly property string font: "Noto Sans"
    readonly property real hour: { const d = new Date(); return Conf.hour >= 0 ? Conf.hour : d.getHours() + d.getMinutes() / 60 }
}
