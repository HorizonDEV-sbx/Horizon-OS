// Una notifica, usata sia nell'elenco sia negli avvisi a comparsa
import QtQuick
import org.kde.kirigami as Kirigami
Rectangle {
    id: n
    required property int index
    required property var model
    property bool popup: false
    signal dismissed
    signal activated
    signal action(string name)
    implicitHeight: Math.max(56, col.height + 22)
    radius: 16; color: popup ? Theme.pane : Theme.card
    border.width: popup ? 1 : 0; border.color: Theme.edge
    HoverHandler { id: hov }
    readonly property alias hovered: hov.hovered
    MouseArea { anchors.fill: parent; onClicked: n.activated() }
    Kirigami.Icon { id: ic; x: 12; y: 12; width: 30; height: 30; source: n.model.image && n.model.image.width > 0 ? n.model.image : (n.model.iconName || n.model.applicationIconName || "dialog-information") }
    Column {
        id: col
        x: 54; y: 11; width: parent.width - 54 - 38; spacing: 2
        Txt { width: parent.width; text: n.model.summary || n.model.applicationName || ""; font.weight: Font.Bold }
        Txt { width: parent.width; visible: text !== ""; text: String(n.model.body || "").replace(/<br\s*\/?>/gi, "\n").replace(/<[^>]*>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&"); color: Theme.sub; font.pixelSize: 13; wrapMode: Text.Wrap; maximumLineCount: 4 }
        Row {
            visible: n.popup && (n.model.actionNames || []).length > 0; spacing: 6; topPadding: 6
            Repeater { model: n.popup ? (n.model.actionNames || []) : []; Press { required property int index; required property string modelData; width: at.implicitWidth + 24; height: 32; on: true; name: at.text; onClicked: n.action(modelData); Txt { id: at; anchors.centerIn: parent; text: n.model.actionLabels[index]; font.pixelSize: 13; font.weight: Font.DemiBold } } }
        }
    }
    Press { width: 28; height: 28; radius: 14; anchors.right: parent.right; anchors.rightMargin: 8; y: 8; name: qsTr("Chiudi"); onClicked: n.dismissed(); Glyph { anchors.centerIn: parent; size: 14; path: "M5 5l14 14M19 5L5 19" } }
}
