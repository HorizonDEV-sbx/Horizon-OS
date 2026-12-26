/* Horizon OS — "Installa e conserva tutto": conferma (prima pagina di /etc/calamares/keep).
   Il sistema scelto nella pagina "Disco" è in keep-chosen.js (scritto da run-installer).
   "Torna indietro" riapre l'installer normale. */
import io.calamares.core 1.0
import io.calamares.ui 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "keep-chosen.js" as Chosen

Rectangle {
    id: page
    color: "#081218"

    readonly property var s: Chosen.system || ({ name: "?", users: [], device: "?" })
    property bool leaving: false

    function onActivate() { config.packageChoice = "keep" }
    function onLeave() { }

    function back() {
        page.leaving = true
        var x = new XMLHttpRequest()
        x.open("PUT", "file:///run/horizon-installer/next.json")
        x.send(JSON.stringify({ mode: "main" }))
    }

    component Item2: RowLayout {
        property string icon
        property string text
        spacing: 12
        Layout.fillWidth: true
        Text { text: parent.icon; font.pixelSize: 18; color: "#ffffff"; Layout.alignment: Qt.AlignTop }
        Text { text: parent.text; color: "#e3edf4"; font.pixelSize: 15; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 40
        spacing: 22

        Column {
            Layout.alignment: Qt.AlignHCenter
            spacing: 6
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Installa e conserva tutto")
                color: "#ffffff"; font.pixelSize: 32; font.bold: true
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Horizon OS prende il posto di %1 (%2, %3)").arg(page.s.name).arg(page.s.device).arg(page.s.diskModel || page.s.disk)
                color: "#b7cad6"; font.pixelSize: 15
            }
        }

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            Layout.maximumWidth: 1200
            spacing: 26
            Rectangle {   // resta
                Layout.preferredWidth: 520; Layout.preferredHeight: keepCol.implicitHeight + 52
                radius: 28; color: Qt.rgba(0.380, 0.830, 0.570, 0.10); border.color: "#60d492"
                ColumnLayout {
                    id: keepCol
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 26
                    spacing: 12
                    Text { text: qsTr("Resta tutto questo"); color: "#ffffff"; font.pixelSize: 22; font.bold: true }
                    Item2 { icon: "👤"; text: qsTr("Gli utenti %1, con le stesse password").arg(page.s.users.join(", ")) }
                    Item2 { icon: "📁"; text: qsTr("La cartella Home di ogni utente: documenti, foto, musica, download, giochi Steam, impostazioni delle app") }
                    Item2 { icon: "📦"; text: qsTr("Le app Flatpak") }
                    Item2 { icon: "📶"; text: qsTr("Le reti Wi-Fi salvate e il nome del PC") }
                    Item2 { visible: (page.s.extra || []).length > 0; icon: "💽"
                            text: qsTr("Gli altri dischi collegati: %1").arg((page.s.extra || []).map(function(e) { return e.mountPoint }).join(", ")) }
                }
            }
            Rectangle {   // cambia
                Layout.preferredWidth: 520; Layout.preferredHeight: keepCol.implicitHeight + 52
                Layout.alignment: Qt.AlignTop
                radius: 28; color: Qt.rgba(1.000, 1.000, 1.000, 0.05); border.color: Qt.rgba(1.000, 1.000, 1.000, 0.12)
                ColumnLayout {
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 26
                    spacing: 12
                    Text { text: qsTr("Viene sostituito"); color: "#ffffff"; font.pixelSize: 22; font.bold: true }
                    Item2 { icon: "🔄"; text: qsTr("Il sistema %1 e i programmi installati lì: Horizon OS installa i suoi in base al tipo che scegli dopo").arg(page.s.name) }
                    Item2 { icon: "⚙️"; text: qsTr("Le impostazioni di sistema (stampanti, servizi, driver): si rifanno da Horizon OS") }
                    Item2 { icon: "🗂️"; text: qsTr("Le altre partizioni e gli altri sistemi del PC non vengono toccati") }
                }
            }
        }

        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 1066; Layout.preferredHeight: warn.implicitHeight + 28
            radius: 14; color: Qt.rgba(0.960, 0.640, 0.280, 0.12); border.color: "#f6a348"
            Text {
                id: warn
                anchors.fill: parent; anchors.margins: 14; wrapMode: Text.WordWrap
                color: "#ffd27a"; font.pixelSize: 14
                text: qsTr("Consiglio: copia prima i file più importanti su una chiavetta o un disco esterno. Durante l'installazione " +
                           "il vecchio sistema viene tolto: non spegnere il PC finché non hai finito. I file nella Home restano " +
                           "comunque sul disco.")
            }
        }

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 18
            Text {
                text: qsTr("Premi Avanti per continuare, oppure")
                color: "#b7cad6"; font.pixelSize: 15
            }
            Rectangle {
                implicitWidth: backTxt.implicitWidth + 40; implicitHeight: 40; radius: 20
                color: backArea.containsMouse ? Qt.rgba(1.000, 1.000, 1.000, 0.1) : "transparent"; border.color: Qt.rgba(1.000, 1.000, 1.000, 0.3)
                Text { id: backTxt; anchors.centerIn: parent; text: qsTr("torna alla scelta del disco"); color: "#ffffff"; font.pixelSize: 15 }
                MouseArea { id: backArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.back() }
            }
        }
        Item { Layout.fillHeight: true }
    }

    Rectangle {
        anchors.fill: parent; color: "#081218"
        opacity: page.leaving ? 0.92 : 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        MouseArea { anchors.fill: parent }
        BusyIndicator { anchors.centerIn: parent; running: page.leaving }
    }
}
