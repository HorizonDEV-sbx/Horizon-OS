/* Horizon OS — pagina di benvenuto dell'installer.
   Riproduce docs/ui-reference.webp: card in vetro al centro dello sfondo, titolo,
   logo, pulsante "Inizia Ora"; il pallino rosso chiude l'installer (nessuna modalità "Prova").
   Animazione d'ingresso a ogni attivazione (onActivate). */
import io.calamares.core 1.0
import io.calamares.ui 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page
    readonly property color accent: "#1593bf"

    function onActivate() { intro.restart() }
    function onLeave() { }

    Image {
        anchors.fill: parent
        source: "file:/" + Branding.imagePath(Branding.ProductWelcome)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }
    Rectangle { anchors.fill: parent; color: "#0d2636"; opacity: 0.35 }

    Rectangle {
        id: card
        width: Math.min(page.width * 0.32, 470)
        height: Math.min(page.height * 0.7, 680)
        anchors.centerIn: parent
        radius: 44
        color: Qt.rgba(0.160, 0.316, 0.420, 0.62)
        border.color: Qt.rgba(1.000, 1.000, 1.000, 0.14)
        border.width: 1
        opacity: 0
        scale: 0.92

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 32
            anchors.topMargin: 96
            spacing: 18

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: qsTr("Benvenuto in Sunrise")
                color: "#6acaf0"
                font.pixelSize: 30
                font.bold: true
            }

            Item {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 170
                Layout.preferredHeight: 170
                Image {
                    id: logo
                    anchors.fill: parent
                    source: "file:/" + Branding.imagePath(Branding.ProductLogo)
                    sourceSize.width: 340; sourceSize.height: 340
                    fillMode: Image.PreserveAspectFit
                    SequentialAnimation on scale {
                        loops: Animation.Infinite
                        NumberAnimation { from: 1.0; to: 1.06; duration: 1400; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 1.06; to: 1.0; duration: 1400; easing.type: Easing.InOutSine }
                    }
                }
            }

            Button {
                id: start
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 300
                Layout.preferredHeight: 96
                enabled: config.requirementsModel.satisfiedMandatory
                hoverEnabled: true
                contentItem: Text {
                    text: qsTr("Inizia Ora")
                    color: "#ffffff"
                    opacity: start.enabled ? 0.92 : 0.45
                    font.pixelSize: 38
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: height / 2
                    color: start.hovered ? "#1aaee5" : "#279dc2"
                    Behavior on color { ColorAnimation { duration: 150 } }
                }
                scale: start.down ? 0.96 : 1
                Behavior on scale { NumberAnimation { duration: 90 } }
                onClicked: ViewManager.next()
            }

            // Lingua dell'installer (e predefinita del sistema)
            ComboBox {
                id: languages
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 300
                textRole: "label"
                model: config.languagesModel
                currentIndex: config.localeIndex
                onActivated: config.localeIndex = currentIndex
            }

            // Requisiti non soddisfatti (spazio disco, RAM, rete, ...)
            Column {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: card.width - 64
                spacing: 4
                visible: !config.requirementsModel.satisfiedRequirements
                Repeater {
                    model: config.requirementsModel
                    Text {
                        visible: !satisfied
                        width: parent.width
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                        text: (mandatory ? "✖ " : "⚠ ") + negatedText
                        color: mandatory ? "#ffb3b3" : "#ffe3a3"
                        font.pixelSize: 13
                    }
                }
            }
            Item { Layout.fillHeight: true }
            Text {
                Layout.alignment: Qt.AlignHCenter
                text: qsTr("Sviluppato da Horizon")
                color: "#e4f4fb"; font.pixelSize: 14
            }
        }
    }

    ParallelAnimation {
        id: intro
        NumberAnimation { target: card; property: "opacity"; from: 0; to: 1; duration: 600; easing.type: Easing.OutCubic }
        NumberAnimation { target: card; property: "scale"; from: 0.92; to: 1; duration: 700; easing.type: Easing.OutBack }
    }
    Component.onCompleted: intro.start()
}
