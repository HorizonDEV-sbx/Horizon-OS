import QtQuick
import QtQuick.Controls.Basic as C
C.TextField {
    color: Theme.ink; placeholderTextColor: Theme.sub; font.family: Theme.font; font.pixelSize: 14
    selectionColor: Theme.accent; selectedTextColor: Theme.accentInk; selectByMouse: true
    leftPadding: 12; rightPadding: 12; verticalAlignment: TextInput.AlignVCenter
    background: Rectangle { radius: 10; color: Theme.card; border.width: parent.activeFocus ? 2 : 1; border.color: parent.activeFocus ? Theme.accent : Theme.edge }
}
