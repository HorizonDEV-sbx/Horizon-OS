// Menu a comparsa. items: [{ name, keys, run, off }] oppure null per una riga di separazione
import QtQuick
Item {
    id: m
    property var items: []
    property bool shown: false
    signal closed
    anchors.fill: parent; z: 60; visible: shown
    function open(list, px, py) { items = list; box.x = Math.max(6, Math.min(width - box.width - 6, px)); shown = true; box.y = Math.max(6, Math.min(height - box.height - 6, py)); box.forceActiveFocus() }
    function close() { shown = false; closed() }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onPressed: m.close(); onWheel: e => e.accepted = true }
    Rectangle {
        id: box
        width: 280; height: col.height + 12; radius: 13; color: Theme.solid; border.width: 1; border.color: Theme.edge
        Keys.onEscapePressed: m.close()
        Keys.onDownPressed: nextItemInFocusChain().forceActiveFocus()
        Column {
            id: col
            x: 6; y: 6; width: parent.width - 12
            Repeater {
                model: m.items
                Press {
                    id: it
                    required property var modelData
                    width: col.width; height: modelData ? 32 : 9; radius: 8; enabled: modelData !== null && !modelData.off; name: modelData ? modelData.name : ""
                    Keys.onDownPressed: nextItemInFocusChain().forceActiveFocus()
                    Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus()
                    onClicked: { const r = modelData.run; m.close(); r() }
                    Rectangle { visible: it.modelData === null; anchors.centerIn: parent; width: parent.width - 12; height: 1; color: Theme.edge }
                    Txt { x: 10; anchors.verticalCenter: parent.verticalCenter; width: parent.width - keys.width - 28; text: it.name; font.pixelSize: 13; opacity: it.enabled ? 1 : .45 }
                    Txt { id: keys; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } text: it.modelData && it.modelData.keys || ""; font.pixelSize: 12; color: Theme.sub }
                }
            }
        }
    }
}
