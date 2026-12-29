/* Horizon OS — "Installa e conserva tutto" accanto a Windows: prima pagina di /etc/calamares/windows.
   È una pagina del modulo welcomeq: porta con sé i requisiti (spazio minimo), senza i quali la pagina Partizioni
   nasconde "Installa accanto" e lascia in vista solo "Cancellare disco". */
import io.calamares.core 1.0
import io.calamares.ui 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: page
    color: "#081218"

    property bool leaving: false

    function onActivate() { }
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
                text: qsTr("Accanto a Windows")
                color: "#ffffff"; font.pixelSize: 32; font.bold: true
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Windows resta dov'è: Horizon OS usa una parte del suo spazio libero")
                color: "#b7cad6"; font.pixelSize: 15
            }
        }

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            Layout.maximumWidth: 1200
            spacing: 26
            Rectangle {   // resta
                Layout.preferredWidth: 520; Layout.preferredHeight: Math.max(keepCol.implicitHeight, howCol.implicitHeight) + 52
                radius: 28; color: Qt.rgba(0.380, 0.830, 0.570, 0.10); border.color: "#60d492"
                ColumnLayout {
                    id: keepCol
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 26
                    spacing: 12
                    Text { text: qsTr("Resta tutto questo"); color: "#ffffff"; font.pixelSize: 22; font.bold: true }
                    Item2 { icon: "🪟"; text: qsTr("Windows, con i suoi programmi e le sue impostazioni") }
                    Item2 { icon: "📁"; text: qsTr("Tutti i tuoi file di Windows") }
                    Item2 { icon: "🔀"; text: qsTr("All'accensione scegli tu se avviare Windows o Horizon OS") }
                }
            }
            Rectangle {   // cosa fare
                Layout.preferredWidth: 520; Layout.preferredHeight: Math.max(keepCol.implicitHeight, howCol.implicitHeight) + 52
                Layout.alignment: Qt.AlignTop
                radius: 28; color: Qt.rgba(1.000, 1.000, 1.000, 0.05); border.color: Qt.rgba(1.000, 1.000, 1.000, 0.12)
                ColumnLayout {
                    id: howCol
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 26
                    spacing: 12
                    Text { text: qsTr("Nella pagina Partizioni"); color: "#ffffff"; font.pixelSize: 22; font.bold: true }
                    Item2 { icon: "1️⃣"; text: qsTr("Lascia scelto «Installa accanto». Non scegliere «Cancellare disco»: toglierebbe Windows") }
                    Item2 { icon: "2️⃣"; text: qsTr("Nella barra in basso premi sulla parte più grande, quella di Windows") }
                    Item2 { icon: "3️⃣"; text: qsTr("Trascina il confine per decidere quanto spazio dare a Horizon OS (almeno 25 GB)") }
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
                text: qsTr("Consiglio: copia prima i file più importanti su una chiavetta o un disco esterno. Prima di installare spegni " +
                           "Windows del tutto (non sospensione né ibernazione). Durante l'installazione non spegnere il PC.")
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
