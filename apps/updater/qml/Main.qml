import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 1000; height: 720
    minimumWidth: 700; minimumHeight: 520
    visible: true
    title: "Aggiornamenti"
    color: Theme.bg

    property var ups: JSON.parse(backend.updates)
    property var hist: JSON.parse(backend.history)
    property var avail: ups.filter(function(u) { return u.state === "available" && u.verified })
    property var best: avail.length ? avail[0] : null
    property int pct: 0
    property string step: ""
    property string error: ""
    property bool success: false

    // Durante l'installazione la finestra non si chiude: un aggiornamento interrotto è peggio di uno lento
    onClosing: function(close) { if (backend.busy) { close.accepted = false; toast.show("Attendi la fine dell'aggiornamento") } }

    Component.onCompleted: backend.fetchOnline(true)   // controllo online silenzioso all'apertura

    Connections {
        target: backend
        function onProgress(p, m) { win.pct = p; if (m) win.step = m }
        function onFinished(ok, msg) { win.success = ok; win.error = ok ? "" : msg; if (!ok) toast.show("Aggiornamento non riuscito") }
        function onMessage(m) { toast.show(m) }
    }

    function stateLabel(u) {
        if (u.verified === false) return "Firma non valida"
        return ({ available: "Disponibile", installed: "Già installato", incompatible: "Richiede " + u.min_version })[u.state] || u.state
    }
    function stateColor(u) {
        if (u.verified === false) return Theme.bad
        return u.state === "available" ? Theme.ok : u.state === "incompatible" ? Theme.warn : Theme.dim
    }

    FileDialog {
        id: picker
        title: "Scegli una ISO di aggiornamento"
        nameFilters: ["ISO di aggiornamento (*.iso)"]
        onAccepted: backend.addFile(selectedFile.toString())
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // --- Stato ---
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 190
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#133850" }
                GradientStop { position: 1; color: "#0b1a24" }
            }
            RowLayout {
                anchors.fill: parent; anchors.margins: 28; spacing: 24
                Item {
                    width: 100; height: 100
                    Rectangle {   // anello di avanzamento
                        anchors.fill: parent; radius: 50; color: "transparent"
                        border.width: 6; border.color: Qt.rgba(1.000, 1.000, 1.000, 0.12)
                    }
                    Canvas {
                        id: ring
                        anchors.fill: parent
                        property real value: backend.busy ? win.pct / 100 : (win.success || backend.rebootNeeded ? 1 : 0)
                        onValueChanged: requestPaint()
                        Behavior on value { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                        onPaint: {
                            var c = getContext("2d"); c.reset()
                            c.lineWidth = 6; c.lineCap = "round"; c.strokeStyle = Theme.accent
                            c.beginPath(); c.arc(50, 50, 47, -Math.PI / 2, -Math.PI / 2 + value * 2 * Math.PI); c.stroke()
                        }
                    }
                    Image {
                        id: logo
                        anchors.centerIn: parent; width: 52; height: 52
                        source: "file:///usr/share/icons/hicolor/scalable/apps/horizon-update.svg"; sourceSize: Qt.size(104, 104)
                        visible: !backend.busy && status === Image.Ready
                    }
                    Text {
                        anchors.centerIn: parent; visible: !backend.busy && logo.status !== Image.Ready
                        text: "⟳"; color: Theme.accent; font.pixelSize: 44
                    }
                    Text {
                        anchors.centerIn: parent; visible: backend.busy
                        text: win.pct + "%"; color: "#fff"; font.pixelSize: 24; font.bold: true
                    }
                }
                ColumnLayout {
                    spacing: 6
                    Layout.fillWidth: true
                    Text {
                        color: "#fff"; font.pixelSize: 28; font.bold: true
                        text: backend.busy ? "Aggiornamento in corso…"
                             : backend.rebootNeeded ? "Riavvia per completare"
                             : win.best ? "Horizon OS " + win.best.version + " è disponibile"
                             : "Horizon OS " + backend.version
                    }
                    Text {
                        color: Theme.sub; font.pixelSize: 14; Layout.fillWidth: true; elide: Text.ElideRight
                        text: backend.busy ? win.step
                             : backend.rebootNeeded ? "L'aggiornamento è installato. Al riavvio partirà la nuova versione."
                             : win.best ? "Versione attuale " + backend.version + "  ·  " + win.best.file + " (" + win.best.sizeText + ")"
                             : "Il sistema è aggiornato. Le nuove versioni arrivano da Internet o come ISO di aggiornamento."
                    }
                    Text {
                        visible: win.error !== "" && !backend.busy
                        text: "✗ " + win.error; color: Theme.bad; font.pixelSize: 13
                        wrapMode: Text.WordWrap; Layout.fillWidth: true
                    }
                }
                ColumnLayout {
                    spacing: 8
                    HButton {
                        visible: backend.rebootNeeded && !backend.busy
                        text: "Riavvia ora"; onClicked: backend.reboot()
                    }
                    HButton {
                        visible: !backend.rebootNeeded && win.best !== null
                        enabled: !backend.busy
                        text: "Installa " + (win.best ? win.best.version : "")
                        onClicked: { win.error = ""; win.pct = 0; win.step = "In attesa dell'autorizzazione"; backend.install(win.best.path) }
                    }
                    HButton {
                        primary: false; enabled: !backend.busy && !backend.checkingOnline
                        text: backend.checkingOnline ? (backend.onlinePct >= 0 ? "Download " + backend.onlinePct + "%" : "Ricerca online…")
                                                     : "Cerca online"
                        onClicked: backend.fetchOnline(false)
                    }
                    HButton { text: "Cerca di nuovo"; primary: false; enabled: !backend.busy; onClicked: backend.rescan() }
                }
            }
        }

        Flickable {
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: col.implicitHeight + 48
            clip: true
            ColumnLayout {
                id: col
                x: 24; y: 20; width: parent.width - 48
                spacing: 14

                // Novità della versione disponibile
                HCard {
                    visible: win.best !== null && win.best.notes && win.best.notes.length > 0
                    Layout.fillWidth: true
                    implicitHeight: notes.implicitHeight + 32
                    ColumnLayout {
                        id: notes
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 16
                        spacing: 6
                        Text { text: "Novità di " + (win.best ? win.best.version : ""); color: Theme.text; font.pixelSize: 17; font.bold: true }
                        Repeater {
                            model: win.best ? win.best.notes : []
                            delegate: Text {
                                text: "•  " + modelData; color: Theme.sub; font.pixelSize: 14
                                wrapMode: Text.WordWrap; Layout.fillWidth: true
                            }
                        }
                        Text {
                            visible: win.best && win.best.kernel
                            text: "Include un nuovo kernel Linux (firmato, compatibile con Secure Boot)"
                            color: Theme.dim; font.pixelSize: 12
                        }
                    }
                }

                // Aggiornamenti automatici
                HCard {
                    Layout.fillWidth: true
                    implicitHeight: autoCol.implicitHeight + 32
                    ColumnLayout {
                        id: autoCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 16
                        spacing: 10
                        RowLayout {
                            Layout.fillWidth: true; spacing: 16
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 4
                                Text { text: "Aggiornamenti automatici"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                                Text {
                                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.sub; font.pixelSize: 14
                                    text: "Una volta al giorno, con il PC collegato alla corrente, Horizon OS scarica e installa da solo le nuove versioni "
                                        + "(sempre verificate con la firma). Ti avvisa quando serve riavviare."
                                }
                            }
                            Switch {
                                checked: backend.autoEnabled; enabled: !backend.autoBusy
                                onToggled: backend.setAuto(checked, backend.autoApps)
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 16
                            opacity: backend.autoEnabled ? 1 : 0.45
                            Text {
                                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.sub; font.pixelSize: 14
                                text: "Aggiorna anche i programmi (APT) e le app Flatpak"
                            }
                            Switch {
                                checked: backend.autoApps; enabled: backend.autoEnabled && !backend.autoBusy
                                onToggled: backend.setAuto(backend.autoEnabled, checked)
                            }
                        }
                        Text {
                            visible: backend.autoEnabled
                            Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                            text: backend.autoLast
                        }
                    }
                }

                // Dove mettere le ISO
                HCard {
                    order: 1
                    Layout.fillWidth: true
                    implicitHeight: where.implicitHeight + 32
                    RowLayout {
                        id: where
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 16
                        spacing: 16
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 4
                            Text { text: "Dove metto la ISO di aggiornamento?"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                            Text {
                                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.sub; font.pixelSize: 14
                                text: "Copiala nella cartella <b>Aggiornamenti</b> della tua home (" + backend.folder + "). " +
                                      "La troviamo anche in <b>Scaricati</b> (dove arrivano i file inviati con LocalSend) " +
                                      "e sulle <b>chiavette USB</b>. Quando ne arriva una nuova ricevi una notifica."
                                textFormat: Text.StyledText
                            }
                        }
                        ColumnLayout {
                            spacing: 8
                            HButton { text: "Apri la cartella"; primary: false; onClicked: backend.openFolder() }
                            HButton { text: "Scegli un file…"; primary: false; enabled: !backend.busy; onClicked: picker.open() }
                        }
                    }
                }

                Text {
                    visible: win.ups.length > 0
                    text: "ISO trovate"; color: Theme.text; font.pixelSize: 18; font.bold: true; Layout.topMargin: 6
                }
                Repeater {
                    model: win.ups
                    delegate: HCard {
                        order: 2 + index
                        hoverable: true
                        Layout.fillWidth: true
                        implicitHeight: 74
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 16; spacing: 14
                            Rectangle {
                                width: 42; height: 42; radius: 12; color: Theme.accentSoft
                                Text { anchors.centerIn: parent; text: "⟳"; color: Theme.accent; font.pixelSize: 22 }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 2
                                Text { text: "Horizon OS " + modelData.version; color: Theme.text; font.pixelSize: 15; font.bold: true }
                                Text {
                                    text: modelData.where + "  ·  " + modelData.file + "  ·  " + modelData.sizeText +
                                          (modelData.date ? "  ·  " + modelData.date : "")
                                    color: Theme.dim; font.pixelSize: 12; elide: Text.ElideMiddle; Layout.fillWidth: true
                                }
                            }
                            Rectangle {
                                radius: 10; color: Qt.rgba(1.000, 1.000, 1.000, 0.06)
                                implicitWidth: sl.implicitWidth + 18; implicitHeight: 24
                                Text { id: sl; anchors.centerIn: parent; text: win.stateLabel(modelData); color: win.stateColor(modelData); font.pixelSize: 12; font.bold: true }
                            }
                            Text {
                                visible: modelData.verified === true
                                text: "✓ Firmata"; color: Theme.ok; font.pixelSize: 12
                            }
                        }
                    }
                }

                // Cronologia
                Text {
                    visible: win.hist.length > 0
                    text: "Cronologia"; color: Theme.text; font.pixelSize: 18; font.bold: true; Layout.topMargin: 6
                }
                Repeater {
                    model: win.hist
                    delegate: RowLayout {
                        Layout.fillWidth: true; spacing: 10
                        Rectangle { width: 10; height: 10; radius: 5; color: modelData.ok ? Theme.ok : Theme.bad }
                        Text {
                            text: modelData.date.replace("T", " alle ") + "  —  " + modelData.from + " → " + modelData.to +
                                  (modelData.ok ? "" : "  (non riuscito: " + (modelData.error || "") + ")")
                            color: Theme.sub; font.pixelSize: 13; Layout.fillWidth: true; elide: Text.ElideRight
                        }
                    }
                }
                Text {
                    visible: win.hist.length > 0
                    text: "Apri il registro dettagliato"; color: Theme.accent; font.pixelSize: 13
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.openLog() }
                }
            }
        }
    }

    Rectangle {
        id: toast
        function show(t) { toastText.text = t; opacity = 1; hideTimer.restart() }
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 24
        radius: 20; color: Theme.cardHover; border.color: Theme.accent
        implicitWidth: toastText.implicitWidth + 40; implicitHeight: 40; opacity: 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Text { id: toastText; anchors.centerIn: parent; color: Theme.text; font.pixelSize: 14 }
        Timer { id: hideTimer; interval: 3000; onTriggered: toast.opacity = 0 }
    }
}
