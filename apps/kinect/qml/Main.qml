import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 900; height: 640
    minimumWidth: 640; minimumHeight: 520
    visible: true
    title: "Horizon Kinect"
    color: Theme.bg

    property var res: JSON.parse(backend.resolutions)
    property var addrs: JSON.parse(backend.addresses)
    property bool on: backend.state === "on"

    Connections {
        target: backend
        function onMessage(m) { toast.text = m; toast.opacity = 1; toastTimer.restart() }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // --- intestazione ---
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 170
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#3b1350" }
                GradientStop { position: 1; color: "#1a0b24" }
            }
            RowLayout {
                anchors.fill: parent; anchors.margins: 28; spacing: 22
                Rectangle {   // icona: PC e tablet
                    width: 92; height: 92; radius: 26
                    color: win.on ? Theme.accent : Qt.rgba(1, 1, 1, 0.08)
                    Behavior on color { ColorAnimation { duration: 250 } }
                    Image {
                        anchors.centerIn: parent; width: 60; height: 60
                        source: "file:///usr/share/icons/hicolor/scalable/apps/horizon-kinect.svg"
                        sourceSize: Qt.size(120, 120)
                    }
                }
                ColumnLayout {
                    spacing: 6; Layout.fillWidth: true
                    Text {
                        color: "#fff"; font.pixelSize: 28; font.bold: true
                        text: win.on ? "Il tablet è il tuo secondo schermo"
                             : backend.state === "starting" ? "Avvio dello schermo virtuale…"
                             : "Usa il tablet come secondo schermo"
                    }
                    Text {
                        color: Theme.sub; font.pixelSize: 14; Layout.fillWidth: true; wrapMode: Text.WordWrap
                        text: win.on
                              ? (backend.clients > 0 ? "Tablet collegato. Trascina le finestre verso lo schermo \"Horizon Kinect\"."
                                                     : "Apri Horizon Kinect sul tablet e scegli " + backend.hostname + ".")
                              : "PC e tablet devono essere sulla stessa rete Wi-Fi."
                    }
                }
                HButton {
                    text: win.on || backend.state === "starting" ? "Ferma" : "Avvia"
                    primary: !win.on
                    enabled: backend.available && backend.wayland
                    onClicked: win.on || backend.state === "starting" ? backend.stop() : backend.start()
                }
            }
        }

        Flickable {
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: col.implicitHeight + 48
            clip: true
            ColumnLayout {
                id: col
                x: 28; y: 24; width: parent.width - 56
                spacing: 16

                HCard {   // avvisi
                    visible: !backend.available || !backend.wayland
                    Layout.fillWidth: true; implicitHeight: warnText.implicitHeight + 32
                    Text {
                        id: warnText
                        anchors.fill: parent; anchors.margins: 16; wrapMode: Text.WordWrap
                        color: Theme.warn; font.pixelSize: 14
                        text: !backend.available ? "Manca il componente krfb-virtualmonitor: installa \"krfb\" dall'App Store."
                                                 : "Horizon Kinect funziona nella sessione Plasma (Wayland)."
                    }
                }

                HCard {   // codice e indirizzo
                    visible: win.on
                    Layout.fillWidth: true; implicitHeight: 150
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 22; spacing: 30
                        ColumnLayout {
                            spacing: 4
                            Text { text: "Codice da inserire sul tablet"; color: Theme.sub; font.pixelSize: 13 }
                            Text {
                                text: backend.code.substring(0, 4) + " " + backend.code.substring(4)
                                color: Theme.accent; font.pixelSize: 52; font.bold: true; font.letterSpacing: 4
                            }
                        }
                        Rectangle { width: 1; Layout.fillHeight: true; color: Theme.border }
                        ColumnLayout {
                            spacing: 4; Layout.fillWidth: true
                            Text { text: "Se il tablet non trova il PC, scrivi questo indirizzo"; color: Theme.sub; font.pixelSize: 13 }
                            Text {
                                text: win.addrs.length ? win.addrs.join("   ") : "nessuna rete"
                                color: Theme.text; font.pixelSize: 24; font.bold: true
                            }
                            Text { text: backend.hostname; color: Theme.dim; font.pixelSize: 13 }
                        }
                    }
                }

                HCard {   // risoluzione
                    Layout.fillWidth: true; implicitHeight: resCol.implicitHeight + 36
                    ColumnLayout {
                        id: resCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 10
                        Text { text: "Risoluzione del tablet o del telefono"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Flow {
                            Layout.fillWidth: true; spacing: 10
                            Repeater {
                                model: win.res
                                delegate: Rectangle {
                                    required property var modelData
                                    required property int index
                                    width: lbl.implicitWidth + 32; height: 38; radius: 19
                                    color: backend.resolution === index ? Theme.accentSoft : "transparent"
                                    border.width: 1
                                    border.color: backend.resolution === index ? Theme.accent : Theme.border
                                    opacity: win.on ? 0.5 : 1
                                    Text { id: lbl; anchors.centerIn: parent; text: modelData.label; color: Theme.text; font.pixelSize: 13 }
                                    MouseArea {
                                        anchors.fill: parent; enabled: !win.on && backend.state === "off"
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: backend.resolution = index
                                    }
                                }
                            }
                        }
                        Text {
                            text: "Si cambia a schermo virtuale fermo."
                            color: Theme.dim; font.pixelSize: 12
                        }
                    }
                }

                HCard {   // come si usa
                    Layout.fillWidth: true; implicitHeight: howCol.implicitHeight + 36
                    ColumnLayout {
                        id: howCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 8
                        Text { text: "Come si usa"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Repeater {
                            model: [
                                "1.  Premi Avvia: Plasma aggiunge lo schermo \"Horizon Kinect\".",
                                "2.  Sul tablet o sul telefono apri Horizon Kinect, scegli questo PC e scrivi il codice.",
                                "3.  Sposta le finestre sul tablet. Per decidere da che lato sta: Impostazioni → Schermi.",
                                "Sul tablet o sul telefono: tocca = clic, tieni premuto = clic destro, due dita = scorri o zoom."
                            ]
                            delegate: Text {
                                required property string modelData
                                text: modelData; color: Theme.sub; font.pixelSize: 14
                                wrapMode: Text.WordWrap; Layout.fillWidth: true
                            }
                        }
                    }
                }
            }
        }
    }

    Rectangle {
        id: toast
        property alias text: tt.text
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 24
        width: Math.min(parent.width - 48, tt.implicitWidth + 40); height: tt.implicitHeight + 22; radius: height / 2
        color: Theme.cardHover; border.color: Theme.border; opacity: 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Text { id: tt; anchors.centerIn: parent; width: parent.width - 40; color: Theme.text; font.pixelSize: 13; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
        Timer { id: toastTimer; interval: 5000; onTriggered: toast.opacity = 0 }
    }
}
