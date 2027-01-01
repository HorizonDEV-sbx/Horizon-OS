// Pannello che si apre con un movimento; "from" dice da dove arriva (px in verticale)
import QtQuick
Rectangle {
    id: p
    property bool shown: false
    property real from: -24
    readonly property bool busy: t > 0
    property real t: shown ? 1 : 0
    Behavior on t { NumberAnimation { duration: Theme.ms; easing.type: Easing.OutCubic } }
    radius: Theme.radius
    color: Theme.pane
    border.width: 1; border.color: Theme.edge
    visible: busy
    opacity: Math.min(1, t * 1.6)
    enabled: shown
    transform: Translate { y: Theme.calm ? 0 : (1 - p.t) * p.from }
    readonly property rect area: Qt.rect(x, y + (Theme.calm ? 0 : (1 - t) * from), width, height)
    MouseArea { anchors.fill: parent; z: -1 }
}
