// Riquadro di un'app nelle griglie
import QtQuick
import QtQuick.Layouts
import org.horizon.ui

HCard {
    id: tile
    property var app
    property bool installed: false
    property bool busy: false
    property int progress: 0
    signal clicked(); signal getClicked(); signal openClicked()
    hoverable: true
    implicitHeight: 96
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: tile.clicked() }
    RowLayout {
        anchors.fill: parent; anchors.margins: 14; spacing: 14
        AppIcon { app: tile.app; size: 64 }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 2
            Text { text: tile.app.name; color: Theme.text; font.pixelSize: 15; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true }
            Text { text: tile.app.summary; color: Theme.sub; font.pixelSize: 12; elide: Text.ElideRight; Layout.fillWidth: true; maximumLineCount: 2; wrapMode: Text.WordWrap }
        }
        GetButton {
            app: tile.app; installed: tile.installed; busy: tile.busy; progress: tile.progress
            onGetClicked: tile.getClicked(); onOpenClicked: tile.openClicked()
        }
    }
}
