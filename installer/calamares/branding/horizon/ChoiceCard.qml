/* Horizon OS — card selezionabile usata dalle pagine "Driver grafici" e "Tipo di installazione" */
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: card
    property string choiceId
    property string title
    property string subtitle
    property string badge: ""
    property var features: []
    property bool selected: false
    property int order: 0          // ritardo dell'animazione d'ingresso
    property bool dimmed: false    // non selezionabile (es. driver NVIDIA in Horizon Workstation)
    signal picked(string id)

    property color accent: "#1593bf"   // Workstation: blu #68b2f7

    implicitWidth: 340
    implicitHeight: 420
    radius: 28
    color: selected ? Qt.rgba(accent.r, accent.g, accent.b, 0.22) : Qt.rgba(1.000, 1.000, 1.000, area.containsMouse ? 0.08 : 0.05)
    border.width: selected ? 2 : 1
    border.color: selected ? accent : Qt.rgba(1.000, 1.000, 1.000, 0.12)
    Behavior on color { ColorAnimation { duration: 200 } }
    Behavior on border.color { ColorAnimation { duration: 200 } }

    scale: selected ? 1.03 : 1.0
    Behavior on scale { NumberAnimation { duration: 250; easing.type: Easing.OutBack } }

    // Animazione d'ingresso (chiamata dalla pagina)
    opacity: 0
    transform: Translate { id: shift; y: 40 }
    function enter() { introAnim.restart() }
    Component.onCompleted: enter()   // anche se onActivate della pagina arriva prima della creazione
    SequentialAnimation {
        id: introAnim
        PropertyAction { target: card; property: "opacity"; value: 0 }
        PropertyAction { target: shift; property: "y"; value: 40 }
        PauseAnimation { duration: 90 * card.order }
        ParallelAnimation {
            NumberAnimation { target: card; property: "opacity"; to: 1; duration: 450; easing.type: Easing.OutCubic }
            NumberAnimation { target: shift; property: "y"; to: 0; duration: 550; easing.type: Easing.OutCubic }
        }
    }

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        enabled: !card.dimmed
        cursorShape: Qt.PointingHandCursor
        onClicked: card.picked(card.choiceId)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 26
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: card.title
                color: "#ffffff"
                font.pixelSize: 26
                font.bold: true
                Layout.fillWidth: true
            }
            Rectangle {
                visible: card.badge !== ""
                radius: 10
                color: card.accent
                implicitWidth: badgeText.implicitWidth + 18
                implicitHeight: 24
                Text { id: badgeText; anchors.centerIn: parent; text: card.badge; color: "#fff"; font.pixelSize: 12; font.bold: true }
            }
        }
        Text {
            text: card.subtitle
            color: "#c6d8e4"
            font.pixelSize: 14
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.rgba(1.000, 1.000, 1.000, 0.1) }
        Repeater {
            model: card.features
            Text {
                text: "•  " + modelData
                color: "#e3edf4"
                font.pixelSize: 14
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
        Item { Layout.fillHeight: true }
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            width: 26; height: 26; radius: 13
            color: "transparent"
            border.width: 2
            border.color: card.selected ? card.accent : Qt.rgba(1.000, 1.000, 1.000, 0.3)
            Rectangle {
                anchors.centerIn: parent
                width: card.selected ? 14 : 0; height: width; radius: width / 2
                color: card.accent
                Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutBack } }
            }
        }
    }

    Rectangle {
        anchors.fill: parent; radius: parent.radius
        color: "#081218"; opacity: card.dimmed ? 0.65 : 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
    }
}
