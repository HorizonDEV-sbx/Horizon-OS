import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 1040; height: 760
    minimumWidth: 720; minimumHeight: 540
    visible: true
    title: "Neo Diagnostics"
    color: Theme.bg

    property var rep: backend.report ? JSON.parse(backend.report) : null
    property var hist: JSON.parse(backend.history)
    property int tab: 0

    function statusColor(s) { return s === "ok" ? Theme.ok : s === "fixed" ? Theme.accent : s === "warn" ? Theme.warn : s === "failed" ? Theme.bad : Theme.sub }
    function statusLabel(s) { return ({ ok: "OK", fixed: "Corretto", warn: "Da sistemare", failed: "Non risolto", info: "Info" })[s] || s }
    function fmtTime(t) { return t ? t.replace("T", " alle ") : "" }
    function headline() {
        if (!rep) return "Nessuna analisi ancora eseguita"
        var c = rep.counts
        if (c.failed) return c.failed + (c.failed === 1 ? " problema non risolto" : " problemi non risolti")
        if (c.warn) return c.warn + (c.warn === 1 ? " problema trovato" : " problemi trovati")
        if (c.fixed) return "Sistemato: " + c.fixed + (c.fixed === 1 ? " problema corretto" : " problemi corretti")
        return "Tutto in ordine"
    }

    Connections { target: backend; function onMessage(m) { toast.show(m) } }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // --- Stato generale ---
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 170
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#133850" }
                GradientStop { position: 1; color: "#0b1a24" }
            }
            RowLayout {
                anchors.fill: parent; anchors.margins: 28; spacing: 22
                Rectangle {
                    width: 92; height: 92; radius: 46
                    color: "transparent"; border.width: 6
                    border.color: !win.rep ? Theme.border : win.statusColor(win.rep.counts.failed ? "failed" : win.rep.counts.warn ? "warn" : "ok")
                    Text {
                        anchors.centerIn: parent
                        text: !win.rep ? "?" : (win.rep.counts.failed || win.rep.counts.warn) ? "!" : "✓"
                        color: parent.border.color; font.pixelSize: 40; font.bold: true
                    }
                    RotationAnimation on rotation { running: backend.busy; from: 0; to: 360; duration: 1400; loops: Animation.Infinite }
                    onRotationChanged: if (!backend.busy) rotation = 0
                }
                ColumnLayout {
                    spacing: 4
                    Text { text: backend.busy ? "Analisi in corso…" : win.headline(); color: "#fff"; font.pixelSize: 28; font.bold: true }
                    Text {
                        color: Theme.sub; font.pixelSize: 14
                        text: (backend.neoLabel ? backend.neoLabel + "  ·  " : "") +
                              (win.rep ? "Ultima analisi: " + win.fmtTime(win.rep.time) + (win.rep.fix ? " (con correzione)" : " (solo analisi)") : "Avvia un'analisi per controllare il sistema")
                    }
                }
                Item { Layout.fillWidth: true }
                ColumnLayout {
                    spacing: 8
                    HButton { text: "Analizza e correggi"; enabled: !backend.busy; onClicked: backend.repair() }
                    HButton { text: "Solo analisi"; primary: false; enabled: !backend.busy; onClicked: backend.scan() }
                }
            }
        }

        // --- Schede ---
        RowLayout {
            Layout.leftMargin: 24; Layout.topMargin: 14
            spacing: 8
            Repeater {
                model: ["Controlli", "Cronologia"]
                delegate: HButton { text: modelData; primary: win.tab === index; onClicked: win.tab = index }
            }
            Item { Layout.fillWidth: true }
            HButton { text: "Apri il registro"; primary: false; onClicked: backend.openLog(); Layout.rightMargin: 24 }
        }

        StackLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            currentIndex: win.tab

            // Controlli dell'ultima analisi
            ListView {
                clip: true; spacing: 12
                topMargin: 14; bottomMargin: 24; leftMargin: 24; rightMargin: 24
                model: win.rep ? win.rep.checks : []
                delegate: HCard {
                    order: index
                    width: ListView.view.width - 48
                    height: body.implicitHeight + 32
                    hoverable: true
                    property bool open: false
                    MouseArea { anchors.fill: parent; onClicked: parent.open = !parent.open; cursorShape: Qt.PointingHandCursor }
                    ColumnLayout {
                        id: body
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 16
                        spacing: 8
                        RowLayout {
                            spacing: 12
                            Rectangle { width: 12; height: 12; radius: 6; color: win.statusColor(modelData.status) }
                            Text { text: modelData.title; color: Theme.text; font.pixelSize: 16; font.bold: true }
                            Item { Layout.fillWidth: true }
                            Rectangle {
                                radius: 10; color: Qt.rgba(1.000, 1.000, 1.000, 0.06)
                                implicitWidth: st.implicitWidth + 18; implicitHeight: 22
                                Text { id: st; anchors.centerIn: parent; text: win.statusLabel(modelData.status); color: win.statusColor(modelData.status); font.pixelSize: 12; font.bold: true }
                            }
                        }
                        Text { text: modelData.details; color: Theme.sub; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                        Repeater {
                            model: parent.parent.open ? modelData.actions : []
                            delegate: ColumnLayout {
                                Layout.fillWidth: true; spacing: 2
                                Text { text: (modelData.ok ? "✓ " : "✗ ") + modelData.action; color: modelData.ok ? Theme.ok : Theme.bad; font.pixelSize: 13 }
                                Text {
                                    visible: modelData.output !== ""
                                    text: modelData.output; color: Theme.dim; font.family: "monospace"; font.pixelSize: 11
                                    wrapMode: Text.WrapAnywhere; Layout.fillWidth: true; maximumLineCount: 8; elide: Text.ElideRight
                                }
                            }
                        }
                        Text {
                            visible: modelData.actions.length > 0
                            text: parent.parent.open ? "Nascondi i dettagli" : "Mostra cosa è stato fatto (" + modelData.actions.length + ")"
                            color: Theme.accent; font.pixelSize: 12
                        }
                    }
                }
            }

            // Cronologia delle esecuzioni
            ListView {
                clip: true; spacing: 10
                topMargin: 14; bottomMargin: 24; leftMargin: 24; rightMargin: 24
                model: win.hist
                delegate: HCard {
                    order: Math.min(index, 8)
                    width: ListView.view.width - 48
                    height: hcol.implicitHeight + 28
                    hoverable: true
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { win.rep = modelData; win.tab = 0 } }
                    ColumnLayout {
                        id: hcol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 14
                        spacing: 4
                        Text { text: win.fmtTime(modelData.time) + (modelData.fix ? "" : "  (solo analisi)"); color: Theme.text; font.pixelSize: 15; font.bold: true }
                        Text {
                            color: Theme.sub; font.pixelSize: 13
                            text: "Corretti: " + modelData.counts.fixed + "  ·  Da sistemare: " + modelData.counts.warn + "  ·  Non risolti: " + modelData.counts.failed
                        }
                        Text {
                            color: Theme.accent; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true
                            text: modelData.checks.filter(function(c) { return c.status === "fixed" }).map(function(c) { return "✓ " + c.title + ": " + c.details }).join("\n")
                            visible: text !== ""
                        }
                    }
                }
                Text {
                    anchors.centerIn: parent; visible: win.hist.length === 0
                    text: "Ancora nessuna correzione registrata"; color: Theme.dim; font.pixelSize: 15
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
