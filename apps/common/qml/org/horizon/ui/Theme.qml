// Horizon OS — palette condivisa delle app (coerente con lo schema colori HorizonDark)
pragma Singleton
import QtQuick

QtObject {
    // Con il tema globale "Horizon Viola" anche le app Horizon diventano viola
    readonly property SystemPalette system: SystemPalette { }
    readonly property bool viola: system.window.hslSaturation > 0.1 && system.window.hslHue > 0.70 && system.window.hslHue < 0.93
    readonly property color sun:         "#ffde59"
    readonly property color accent:      viola ? "#cc4df0" : "#1593bf"
    readonly property color accentHover: viola ? "#d975f3" : "#1aaee5"
    readonly property color accentSoft:  Qt.rgba(accent.r, accent.g, accent.b, 0.18)
    readonly property color bg:          viola ? "#120818" : "#081218"
    readonly property color bgAlt:       viola ? "#180c21" : "#0c1921"
    readonly property color card:        viola ? "#1f1229" : "#122029"
    readonly property color cardHover:   viola ? "#291836" : "#182a36"
    readonly property color border:      viola ? "#3a2448" : "#243a48"
    readonly property color text:        viola ? "#f3eaf7" : "#eaf2f7"
    readonly property color sub:         viola ? "#bfa9cc" : "#a9becc"
    readonly property color dim:         viola ? "#8e7a9b" : "#7a8e9b"
    readonly property color ok:          "#60d492"
    readonly property color warn:        "#f6a348"
    readonly property color bad:         "#ed5460"
    readonly property int radius: 18
    readonly property string font: "Noto Sans"
}
