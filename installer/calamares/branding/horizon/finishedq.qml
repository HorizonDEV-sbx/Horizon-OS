/* Horizon OS — pagina finale dell'installer.
   "Riavvia ora" riavvia nel sistema installato (config.doRestart → restartNowCommand); in caso di errore
   chiude l'installer e run-installer spegne. Niente "continua a usare il sistema live": non esiste. */
import io.calamares.core 1.0
import io.calamares.ui 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: page
    color: workstation ? "#08111b" : "#081218"

    property bool workstation: false
    function onActivate() {
        try { workstation = Global.value("packagechooser_installtype") === "workstation" } catch (e) { workstation = false }
        intro.restart()
    }
    function onLeave() { }

    ColumnLayout {
        id: content
        anchors.centerIn: parent
        spacing: 22

        Image {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 140; Layout.preferredHeight: 140
            source: "file:/" + Branding.imagePath(Branding.ProductLogo).replace("logo.png", page.workstation ? "logo-workstation.png" : "logo.png")
            sourceSize.width: 280; sourceSize.height: 280
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: config.failed ? qsTr("Installazione non riuscita") : qsTr("Installazione completata")
            color: "#ffffff"; font.pixelSize: 36; font.bold: true
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.maximumWidth: 760
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            color: page.workstation ? "#c6d5e4" : "#c6d8e4"; font.pixelSize: 17
            text: config.failed
                  ? (config.failureMessage + "\n" + config.failureDetails)
                  : qsTr("%1 è pronto. Rimuovi il supporto di installazione quando il PC si spegne e si riavvia.")
                      .arg(page.workstation ? "Horizon Workstation" : Branding.string(Branding.ProductName))
        }
        Button {
            id: restart
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 260; Layout.preferredHeight: 64
            hoverEnabled: true
            contentItem: Text {
                text: config.failed ? qsTr("Spegni") : qsTr("Riavvia ora")
                color: "#ffffff"; font.pixelSize: 22; font.bold: true
                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: height / 2
                color: page.workstation ? (restart.hovered ? "#8cc4f9" : "#68b2f7") : (restart.hovered ? "#1aaee5" : "#1593bf")
                Behavior on color { ColorAnimation { duration: 150 } }
            }
            onClicked: config.failed ? ViewManager.quit() : config.doRestart(true)
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("Sviluppato da Horizon")
            color: "#a9becc"; font.pixelSize: 14
        }
    }

    ParallelAnimation {
        id: intro
        NumberAnimation { target: content; property: "opacity"; from: 0; to: 1; duration: 600 }
        NumberAnimation { target: content; property: "scale"; from: 0.94; to: 1; duration: 700; easing.type: Easing.OutBack }
    }
}
