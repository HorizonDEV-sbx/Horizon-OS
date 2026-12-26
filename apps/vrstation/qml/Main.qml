import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 980; height: 720
    minimumWidth: 700; minimumHeight: 560
    visible: true
    title: "Horizon VR Station"
    color: Theme.bg

    property var st: JSON.parse(backend.status)
    property var cl: JSON.parse(backend.clients)
    property bool on: backend.vrState === "on"
    property bool working: backend.busy !== ""
    property var comps: st.components || {}
    property bool compsOk: Object.keys(comps).length > 0 && Object.keys(comps).every(function (k) { return comps[k] })
    property var q: st.quest || ({ state: "none" })
    property bool gpuOk: st.gpu ? st.gpu.ok : false
    property bool ready: st.steam === true && st.steamvr === true && compsOk && gpuOk

    Connections {
        target: backend
        function onMessage(m) { toast.text = m; toast.opacity = 1; toastTimer.restart() }
    }

    // riga della lista di controllo: pallino, titolo, descrizione, pulsante
    component Step: HCard {
        id: step
        property bool done: false
        property bool warn: false
        property string title
        property string detail
        property string action: ""
        property bool actionEnabled: !win.working
        signal act()
        Layout.fillWidth: true
        implicitHeight: Math.max(76, txt.implicitHeight + 32)
        RowLayout {
            anchors.fill: parent; anchors.margins: 16; spacing: 16
            Rectangle {
                width: 34; height: 34; radius: 17
                color: step.done ? Theme.ok : step.warn ? Theme.warn : Theme.accentSoft
                border.width: step.done || step.warn ? 0 : 1; border.color: Theme.border
                Text {
                    anchors.centerIn: parent
                    text: step.done ? "✓" : step.warn ? "!" : "•"
                    color: step.done || step.warn ? "#081218" : Theme.sub
                    font.pixelSize: 18; font.bold: true
                }
            }
            ColumnLayout {
                id: txt
                spacing: 3; Layout.fillWidth: true
                Text { text: step.title; color: Theme.text; font.pixelSize: 16; font.bold: true }
                Text {
                    text: step.detail; color: Theme.sub; font.pixelSize: 13
                    wrapMode: Text.WordWrap; Layout.fillWidth: true; textFormat: Text.PlainText
                }
            }
            HButton {
                visible: step.action !== ""
                text: step.action; primary: false
                enabled: step.actionEnabled
                onClicked: step.act()
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // --- intestazione ---
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 180
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#133850" }
                GradientStop { position: 1; color: "#0b1a24" }
            }
            RowLayout {
                anchors.fill: parent; anchors.margins: 28; spacing: 22
                Rectangle {
                    width: 96; height: 96; radius: 28
                    color: win.on ? Theme.accent : Qt.rgba(1.000, 1.000, 1.000, 0.08)
                    Behavior on color { ColorAnimation { duration: 250 } }
                    Image {
                        anchors.centerIn: parent; width: 64; height: 64
                        source: backend.icon
                        sourceSize: Qt.size(128, 128)
                    }
                }
                ColumnLayout {
                    spacing: 6; Layout.fillWidth: true
                    Text {
                        color: "#fff"; font.pixelSize: 28; font.bold: true
                        text: win.on ? "La VR è accesa"
                             : backend.vrState === "starting" ? "Avvio della VR…"
                             : win.ready ? "Pronto per la VR" : "Configura la VR"
                    }
                    Text {
                        color: Theme.sub; font.pixelSize: 14; Layout.fillWidth: true; wrapMode: Text.WordWrap
                        text: win.working ? backend.busy
                              : win.on ? "Nel visore apri ALVR: vedi la Home di Horizon con i giochi VR e il desktop del PC."
                              : win.ready ? "Indossa il Quest, apri l'app ALVR e premi Avvia VR."
                              : "Segui i passi qui sotto: si fanno una volta sola."
                    }
                    ProgressBar {
                        visible: win.working
                        Layout.fillWidth: true; Layout.maximumWidth: 420
                        indeterminate: backend.progress < 0
                        value: Math.max(0, backend.progress)
                    }
                }
                ColumnLayout {
                    spacing: 8
                    HButton {
                        Layout.fillWidth: true
                        text: win.on ? "Ferma VR" : "Avvia VR"
                        primary: !win.on
                        enabled: !win.working && (win.on || win.ready)
                        onClicked: win.on ? backend.stop() : backend.start()
                    }
                    HButton {
                        Layout.fillWidth: true
                        text: "Anteprima Home"; primary: false
                        enabled: !win.working && win.compsOk
                        onClicked: backend.preview()
                    }
                }
            }
        }

        Flickable {
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: col.implicitHeight + 48
            clip: true
            ScrollBar.vertical: ScrollBar {}
            ColumnLayout {
                id: col
                x: 28; y: 24; width: parent.width - 56
                spacing: 12

                HCard {   // visori che chiedono di collegarsi
                    visible: win.on && win.cl.length > 0
                    Layout.fillWidth: true; implicitHeight: clCol.implicitHeight + 32
                    ColumnLayout {
                        id: clCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 16; spacing: 10
                        Text { text: "Visori"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Repeater {
                            model: win.cl
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true; spacing: 12
                                Text {
                                    Layout.fillWidth: true; color: Theme.sub; font.pixelSize: 14
                                    text: modelData.name + " — " + (modelData.trusted
                                          ? (modelData.state === "Streaming" ? "collegato" : "in attesa (" + modelData.state + ")")
                                          : "chiede di collegarsi")
                                }
                                HButton {
                                    visible: !modelData.trusted
                                    text: "Accetta"
                                    onClicked: backend.trust(modelData.hostname)
                                }
                            }
                        }
                    }
                }

                Step {
                    title: "Scheda video"
                    done: win.gpuOk
                    warn: !!win.st.gpu && !win.gpuOk
                    detail: !win.st.gpu ? "Controllo…"
                          : win.gpuOk ? win.st.gpu.name
                          : win.st.gpu.name + ". Per la VR serve una scheda NVIDIA o AMD (consigliate GTX 1070 / RX 5700 o superiori)."
                }
                Step {
                    title: "Steam"
                    done: win.st.steam === true
                    detail: win.st.steam ? "Installato. Accedi con il tuo account almeno una volta."
                                         : "Serve Steam per SteamVR e i giochi VR: installalo dall'App Store."
                    action: win.st.steam ? "" : "Apri App Store"
                    onAct: backend.openAppStore()
                }
                Step {
                    title: "SteamVR"
                    done: win.st.steamvr === true
                    detail: win.st.steamvr ? "Installato (" + (win.st.games || 0) + " giochi VR trovati)."
                                           : "Lo strumento gratuito di Steam che fa girare i giochi VR."
                    action: win.st.steamvr || !win.st.steam ? "" : "Installa"
                    onAct: backend.installSteamVR()
                }
                Step {
                    title: "Componenti VR"
                    done: win.compsOk
                    detail: win.compsOk ? "ALVR (streaming verso il Quest), Home VR e WayVR (desktop nel visore) sono pronti."
                                        : "Circa 180 MB: ALVR, il motore della Home VR e WayVR. Ogni file viene controllato."
                    action: win.compsOk ? "" : "Scarica"
                    onAct: backend.download()
                }
                Step {
                    title: "Quest"
                    done: win.q.state === "ready" && win.q.client === true
                    warn: win.q.state === "unauthorized" || win.q.state === "noadb"
                    detail: win.q.state === "noadb" ? "Manca adb: aggiorna Horizon OS."
                          : win.q.state === "unauthorized" ? "Nel visore conferma \"Consenti debug USB\" (spunta \"Consenti sempre\")."
                          : win.q.state === "ready" && win.q.client ? (win.q.model || "Quest") + ": l'app ALVR è installata."
                          : win.q.state === "ready" ? (win.q.model || "Quest") + " collegato: installa l'app ALVR."
                          : "Serve una volta: attiva la modalità sviluppatore (app Meta Horizon sul telefono → visore → Modalità sviluppatore), poi collega il Quest con il cavo USB-C."
                    action: win.q.state === "ready" ? (win.q.client ? "Reinstalla" : "Installa app") : ""
                    actionEnabled: !win.working && win.compsOk
                    onAct: backend.prepareQuest()
                }

                HCard {   // Wi-Fi o cavo
                    Layout.fillWidth: true; implicitHeight: modeCol.implicitHeight + 32
                    ColumnLayout {
                        id: modeCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 16; spacing: 10
                        Text { text: "Collegamento"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Flow {
                            Layout.fillWidth: true; spacing: 10
                            Repeater {
                                model: [{ id: "wifi", label: "Wi-Fi" }, { id: "usb", label: "Cavo USB-C" }]
                                delegate: Rectangle {
                                    required property var modelData
                                    width: lbl.implicitWidth + 40; height: 38; radius: 19
                                    color: backend.mode === modelData.id ? Theme.accentSoft : "transparent"
                                    border.width: 1
                                    border.color: backend.mode === modelData.id ? Theme.accent : Theme.border
                                    opacity: win.on ? 0.5 : 1
                                    Text { id: lbl; anchors.centerIn: parent; text: modelData.label; color: Theme.text; font.pixelSize: 14 }
                                    MouseArea {
                                        anchors.fill: parent; enabled: !win.on && !win.working
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: backend.mode = modelData.id
                                    }
                                }
                            }
                        }
                        Text {
                            Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 13
                            text: backend.mode === "usb"
                                  ? "Immagine più stabile. Il cavo deve essere USB 3; ALVR apre da solo l'app sul visore."
                                  : "Senza fili: PC collegato al router con il cavo di rete, Quest su Wi-Fi a 5 GHz (o 6 GHz)."
                        }
                    }
                }

                HCard {   // come si usa
                    Layout.fillWidth: true; implicitHeight: howCol.implicitHeight + 32
                    ColumnLayout {
                        id: howCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 16; spacing: 8
                        Text { text: "Nel visore"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Repeater {
                            model: [
                                "Punta con il controller e premi il grilletto per scegliere; la levetta scorre la libreria.",
                                "Giochi VR: tutti quelli installati in Steam. App di Horizon: si aprono sul desktop del PC.",
                                "\"Desktop del PC\" mostra lo schermo del PC in una finestra nel visore (WayVR).",
                                "\"Esci\" chiude la Home; per spegnere tutto premi Ferma VR qui."
                            ]
                            delegate: Text {
                                required property string modelData
                                text: "•  " + modelData; color: Theme.sub; font.pixelSize: 14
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
        Timer { id: toastTimer; interval: 6000; onTriggered: toast.opacity = 0 }
    }
}
