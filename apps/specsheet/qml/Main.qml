import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 1120; height: 760
    minimumWidth: 720; minimumHeight: 520
    visible: true
    title: "Specsheet"
    color: Theme.bg

    property var info: backend.data ? JSON.parse(backend.data) : null

    readonly property var icons: ({ computer: "🖥", cpu: "⚙", memory: "▦", gpu: "◈", drive: "⛁",
                                    display: "▭", network: "⇅", audio: "♪", os: "◉" })

    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth

        ColumnLayout {
            width: parent.width
            spacing: 18

            // --- Intestazione ---
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 190
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#3b1350" }
                    GradientStop { position: 1; color: "#1a0b24" }
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 32
                    spacing: 24
                    Image {
                        source: "file:///usr/share/icons/hicolor/256x256/apps/horizon-logo.png"
                        Layout.preferredWidth: 96; Layout.preferredHeight: 96
                        sourceSize.width: 192; sourceSize.height: 192
                        visible: status === Image.Ready
                    }
                    ColumnLayout {
                        spacing: 6
                        Text { text: win.info ? win.info.device : "Analisi del sistema…"; color: "#fff"; font.pixelSize: 30; font.bold: true }
                        Text {
                            text: win.info ? win.info.summary.join("  ·  ") : ""
                            color: Theme.sub; font.pixelSize: 15
                            Layout.maximumWidth: win.width - 420; elide: Text.ElideRight
                        }
                        Rectangle {
                            visible: win.info && win.info.neo
                            radius: 10; color: Theme.accent
                            implicitWidth: neoText.implicitWidth + 20; implicitHeight: 24
                            Text { id: neoText; anchors.centerIn: parent; text: "PC Neo certificato"; color: "#fff"; font.pixelSize: 12; font.bold: true }
                        }
                    }
                    Item { Layout.fillWidth: true }
                    ColumnLayout {
                        spacing: 8
                        HButton { text: "Copia"; onClicked: toast.show(backend.copy() ? "Specifiche copiate negli appunti" : "Dati non ancora pronti") }
                        HButton { text: "Esporta"; primary: false; onClicked: { var p = backend.export(); toast.show(p ? "Salvato in " + p : "Dati non ancora pronti") } }
                        HButton { text: "Aggiorna"; primary: false; onClicked: backend.refresh() }
                    }
                }
            }

            BusyIndicator { Layout.alignment: Qt.AlignHCenter; running: !win.info; visible: running }

            // --- Sezioni ---
            GridLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 24; Layout.rightMargin: 24; Layout.bottomMargin: 24
                columns: win.width > 1000 ? 3 : (win.width > 700 ? 2 : 1)
                columnSpacing: 16; rowSpacing: 16

                Repeater {
                    model: win.info ? win.info.sections : []
                    delegate: HCard {
                        order: index
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop
                        Layout.preferredHeight: col.implicitHeight + 36
                        ColumnLayout {
                            id: col
                            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                            anchors.margins: 18
                            spacing: 10
                            RowLayout {
                                spacing: 10
                                Rectangle {
                                    width: 34; height: 34; radius: 10; color: Theme.accentSoft
                                    Text { anchors.centerIn: parent; text: win.icons[modelData.icon] || "•"; color: Theme.accent; font.pixelSize: 18 }
                                }
                                Text { text: modelData.title; color: Theme.text; font.pixelSize: 18; font.bold: true }
                            }
                            Repeater {
                                model: modelData.rows
                                delegate: ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Text { text: modelData[0]; color: Theme.dim; font.pixelSize: 12 }
                                    Text {
                                        text: modelData[1]; color: Theme.text; font.pixelSize: 14
                                        wrapMode: Text.WordWrap; Layout.fillWidth: true
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Notifica temporanea
    Rectangle {
        id: toast
        property alias text: toastText.text
        function show(t) { text = t; opacity = 1; hideTimer.restart() }
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: 24
        radius: 20; color: Theme.cardHover; border.color: Theme.accent
        implicitWidth: toastText.implicitWidth + 40; implicitHeight: 40
        opacity: 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Text { id: toastText; anchors.centerIn: parent; color: Theme.text; font.pixelSize: 14 }
        Timer { id: hideTimer; interval: 2600; onTriggered: toast.opacity = 0 }
    }
}
