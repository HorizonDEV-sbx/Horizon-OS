// Pulsante con scritta
import QtQuick
Press {
    id: b
    property bool main: false
    width: t.implicitWidth + 28; height: 34; radius: 10
    color: main ? (hovered ? Qt.lighter(Theme.accent, 1.12) : Theme.accent) : hovered ? Theme.hover : Theme.card
    Txt { id: t; anchors.centerIn: parent; text: b.name; color: b.main ? Theme.accentInk : Theme.ink; font.pixelSize: 13; font.weight: Font.DemiBold }
}
