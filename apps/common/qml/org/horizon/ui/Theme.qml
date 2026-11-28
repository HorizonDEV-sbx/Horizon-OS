// Horizon OS — palette condivisa delle app (coerente con lo schema colori HorizonDark)
pragma Singleton
import QtQuick

QtObject {
    readonly property color accent:      "#cc4df0"
    readonly property color accentHover: "#d975f3"
    readonly property color accentSoft:  Qt.rgba(0.80, 0.30, 0.94, 0.18)
    readonly property color bg:          "#120818"
    readonly property color bgAlt:       "#180c21"
    readonly property color card:        "#1f1229"
    readonly property color cardHover:   "#291836"
    readonly property color border:      "#3a2448"
    readonly property color text:        "#f3eaf7"
    readonly property color sub:         "#bfa9cc"
    readonly property color dim:         "#8e7a9b"
    readonly property color ok:          "#60d492"
    readonly property color warn:        "#f6a348"
    readonly property color bad:         "#ed5460"
    readonly property int radius: 18
    readonly property string font: "Noto Sans"
}
