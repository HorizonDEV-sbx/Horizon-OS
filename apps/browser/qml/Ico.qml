// Pulsante della barra: una sola icona
import QtQuick
Press {
    id: b
    property string path
    property bool strong: false
    width: 32; height: 32; radius: 9
    opacity: enabled ? 1 : .35
    Glyph { anchors.centerIn: parent; path: b.path; size: 18; color: b.strong ? Theme.sun : Theme.ink }
    Tip { text: b.name; show: b.hovered && !b.on }
}
