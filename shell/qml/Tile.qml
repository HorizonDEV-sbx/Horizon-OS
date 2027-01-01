// Interruttore del centro di controllo: acceso diventa una pillola colorata
import QtQuick
Rectangle {
    id: t
    property bool on: false
    property string title
    property string detail
    property string path
    signal toggled
    signal more
    property bool hasMore: false
    radius: on ? height / 2 : 16
    color: on ? Theme.accent : ma.containsMouse ? Theme.hover : Theme.card
    opacity: enabled ? 1 : .45
    implicitHeight: 56
    Behavior on radius { NumberAnimation { duration: Theme.ms; easing.type: Theme.springy } }
    Behavior on color { ColorAnimation { duration: Theme.ms } }
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox; Accessible.name: title; Accessible.checked: on; Accessible.onToggleAction: toggled()
    Keys.onSpacePressed: toggled()
    border.width: activeFocus ? 2 : 0; border.color: Theme.sun
    readonly property color fg: on ? Theme.accentInk : Theme.ink
    Glyph { id: g; path: t.path; color: t.fg; x: 14; anchors.verticalCenter: parent.verticalCenter; size: 20 }
    Column {
        anchors { left: g.right; leftMargin: 10; right: parent.right; rightMargin: t.hasMore ? 30 : 10; verticalCenter: parent.verticalCenter }
        Txt { text: t.title; width: parent.width; font.weight: Font.DemiBold; color: t.fg; lineHeight: .9; wrapMode: t.detail === "" ? Text.Wrap : Text.NoWrap; maximumLineCount: 2 }
        Txt { text: t.detail; width: parent.width; visible: text !== ""; font.pixelSize: 12; color: t.on ? Theme.accentInk : Theme.sub }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: t.toggled() }
    Item {
        visible: t.hasMore; width: 34; height: parent.height; anchors.right: parent.right
        Glyph { path: "M9 5l7 7-7 7"; size: 16; color: t.fg; anchors.centerIn: parent }
        MouseArea { anchors.fill: parent; onClicked: t.more() }
    }
}
