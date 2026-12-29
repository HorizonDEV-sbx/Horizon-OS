import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import org.horizon.ui

Window {
    id: win
    width: 1280; height: 800
    visible: true
    // Niente visibility: FullScreen. Cage mette già la finestra a tutto schermo, e si chiude con un errore (wlroots:
    // "surface->initialized") se la finestra lo chiede prima di essere pronta: restava lo schermo nero.
    title: "Horizon Recovery"
    color: "#0b2a3a"

    property var st: JSON.parse(backend.status)
    property bool loaded: st.disks !== undefined
    property var disks: loaded ? st.disks : []
    property string page: "home"            // home, web, files, setup, work, done
    property string os: ""
    property var source: null               // {type:"url",url} oppure {type:"file",dev,rel}
    property string osName: ""
    property real isoSize: 0
    property string mode: "keep"
    property int diskIndex: 0
    property var disk: disks.length > diskIndex ? disks[diskIndex] : null
    property var plan: null
    property string planError: ""
    property string error: ""
    property bool waiting: false
    property bool unlocking: false          // SoftLock appena disattivato: rifà il piano quando arrivano i dischi
    readonly property bool softlock: disk !== null && disk.softlock === true && os !== "horizon"
    property int pct: 0
    property string step: ""
    property var isoFiles: []
    property var nets: []

    readonly property var systems: [
        { id: "horizon", name: "Horizon OS", text: "Reinstalla la versione più recente", tint: "#1593bf", letter: "H" },
        { id: "ubuntu", name: "Ubuntu", text: "26.04 LTS, desktop GNOME", tint: "#e95420", letter: "U" },
        { id: "kubuntu", name: "Kubuntu", text: "26.04 LTS, desktop KDE Plasma", tint: "#0079c1", letter: "K" },
        { id: "mint", name: "Linux Mint", text: "Desktop Cinnamon", tint: "#5a9e3a", letter: "M" },
        { id: "windows11", name: "Windows 11", text: "Dal sito di Microsoft", tint: "#0067c0", letter: "11" },
        { id: "windows10", name: "Windows 10", text: "Dal sito di Microsoft", tint: "#0a5a9c", letter: "10" },
        { id: "xubuntu", name: "Xubuntu", text: "26.04 LTS, leggero (Xfce)", tint: "#2a6db0", letter: "X" },
        { id: "lubuntu", name: "Lubuntu", text: "26.04 LTS, il più leggero", tint: "#3b7fc4", letter: "L" },
        { id: "custom", name: "Un altro file ISO", text: "Da chiavetta USB", tint: "#4d6b7c", letter: "…" }
    ]
    readonly property bool isWin: os.indexOf("windows") === 0

    function gb(n) { return (n / 1073741824).toFixed(n < 10737418240 ? 1 : 0).replace(".", ",") + " GB" }
    function fail(m) { error = m; waiting = false }
    function home() { page = "home"; error = ""; waiting = false; plan = null; source = null; backend.call("status", "", "") }

    function choose(id) {
        error = ""; os = id; plan = null; osName = systems.find(function(s) { return s.id === id }).name
        if (id === "custom") { page = "files"; waiting = true; backend.call("files", "", ""); return }
        if (!st.online) { netPopup.open(); fail("Per scaricare " + osName + " serve Internet: collega il cavo o scegli una rete Wi-Fi. In alternativa usa un file ISO da chiavetta."); return }
        if (isWin) { page = "web"; return }
        waiting = true
        backend.call("resolve", id, "")
    }
    function setup() {
        page = "setup"; error = ""; waiting = false
        diskIndex = Math.max(0, disks.findIndex(function(d) { return d.home !== null }))
        mode = "keep"; confirm.text = ""; replan()
    }
    function request() {
        return { os: os, name: osName, source: source, size: isoSize, disk: disk ? disk.path : "", mode: mode,
                 os_size: plan && sizeSlider.visible ? Math.round(sizeSlider.value) : null, confirm: confirm.text.trim().toUpperCase() }
    }
    function replan() {
        plan = null; planError = ""
        if (!disk) { planError = "Non trovo un disco interno su cui installare."; return }
        waiting = true
        var r = request(); r.os_size = null
        backend.call("plan", "", JSON.stringify(r))
    }

    Connections {
        target: backend
        function onReply(cmd, data, err) {
            if (cmd === "resolve") {
                if (err) return win.fail(err)
                var r = JSON.parse(data); win.osName = r.name; win.isoSize = r.size; win.source = { type: "url", url: r.url }; win.setup()
            } else if (cmd === "head") {
                if (err) return win.fail(err)
                win.isoSize = JSON.parse(data).size; win.setup()
            } else if (cmd === "files") {
                win.waiting = false; win.isoFiles = data ? JSON.parse(data) : []
            } else if (cmd === "plan") {
                win.waiting = false
                if (err) win.planError = err; else { win.plan = JSON.parse(data); sizeSlider.value = win.plan.os_size }
            } else if (cmd === "softlock-off") {
                if (err) { win.waiting = false; win.planError = err } else backend.call("status", "", "")
            } else if (cmd === "status") {
                if (win.page === "setup" && win.unlocking) { win.unlocking = false; win.replan() }
            } else if (cmd === "wifi-list") {
                win.nets = data ? JSON.parse(data) : []; netPopup.scanning = false
            } else if (cmd === "wifi-connect") {
                netPopup.connecting = ""; netPopup.problem = err
                if (!err) { netPopup.close(); win.error = ""; backend.call("status", "", "") }
            }
        }
        function onProgress(p, m) { win.pct = p; if (m) win.step = m }
        function onFinished(ok, msg) {
            if (ok) { win.page = "done"; return }
            win.page = "setup"; win.error = msg; backend.call("status", "", "")
        }
    }

    // --- sfondo: il cielo e l'orizzonte del logo ---
    Rectangle {
        anchors.fill: parent
        gradient: Gradient { GradientStop { position: 0; color: "#0e4a68" } GradientStop { position: 0.7; color: "#0b2a3a" } GradientStop { position: 1; color: "#081a24" } }
    }
    Rectangle { x: parent.width - 330; y: -150; width: 420; height: 420; radius: 210; color: "#ffde59"; opacity: 0.14 }
    Repeater { model: 3; Rectangle { x: win.width - 470 + index * 60; y: 110 + index * 44; width: 560; height: 3; radius: 2; color: "#fff"; opacity: 0.10 } }

    component Panel: Rectangle { radius: 20; color: "#14222b"; border.color: "#2b4554"; border.width: 1 }

    component ModeCard: Rectangle {
        id: mc
        property string value
        property string heading
        property string body
        readonly property bool on: win.mode === value
        Layout.fillWidth: true; Layout.fillHeight: true
        implicitHeight: mcol.implicitHeight + 32
        radius: 16; color: on ? "#17394a" : "#14222b"; border.color: on ? "#ffde59" : "#2b4554"; border.width: on ? 2 : 1
        activeFocusOnTab: true
        Accessible.role: Accessible.RadioButton; Accessible.name: heading; Accessible.checked: on
        function pick() { win.mode = value; win.error = ""; win.replan() }
        Keys.onSpacePressed: pick(); Keys.onReturnPressed: pick()
        ColumnLayout {
            id: mcol
            anchors.fill: parent; anchors.margins: 16; spacing: 6
            Text { text: mc.heading; color: "#fff"; font.pixelSize: 18; font.bold: true }
            Text { text: mc.body; color: "#b9ccd6"; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.fillHeight: true }
        }
        TapHandler { enabled: !win.waiting; onTapped: mc.pick() }
    }

    ColumnLayout {
        anchors.fill: parent; anchors.margins: Math.max(20, win.height * 0.035); spacing: 18

        // --- testata ---
        RowLayout {
            spacing: 18; Layout.fillWidth: true
            Image { source: Qt.resolvedUrl("../logo.png"); sourceSize: Qt.size(120, 120); Layout.preferredWidth: 60; Layout.preferredHeight: 60 }
            ColumnLayout {
                spacing: 0
                Text { text: "Horizon Recovery"; color: "#fff"; font.pixelSize: 28; font.bold: true }
                Text { text: "Installa un sistema su questo PC, senza chiavetta USB"; color: "#b9ccd6"; font.pixelSize: 14 }
            }
            Item { Layout.fillWidth: true }
            HButton { primary: false; enabled: win.page !== "work"; text: !win.loaded ? "Rete…" : win.st.online ? "Internet: collegato" : "Collegati a Internet"; onClicked: netPopup.open() }
            HButton { primary: false; enabled: win.page !== "work"; text: "Riavvia"; onClicked: backend.power("reboot") }
            HButton { primary: false; enabled: win.page !== "work"; text: "Spegni"; onClicked: backend.power("poweroff") }
        }

        Rectangle {
            visible: win.error !== ""; Layout.fillWidth: true; radius: 14; color: "#4a2028"; border.color: "#a34552"; implicitHeight: errText.implicitHeight + 24
            Text { id: errText; anchors.fill: parent; anchors.margins: 12; text: win.error; color: "#ffe3e6"; font.pixelSize: 15; wrapMode: Text.WordWrap }
        }

        // --- home: scelta del sistema ---
        GridLayout {
            visible: win.page === "home"
            Layout.fillWidth: true; Layout.fillHeight: true
            columns: 3; rowSpacing: 14; columnSpacing: 14
            Repeater {
                model: win.systems
                Rectangle {
                    id: card
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 92; Layout.maximumHeight: 190
                    radius: 20; color: hv.hovered || activeFocus ? "#1d3340" : "#14222b"
                    border.color: activeFocus ? "#ffde59" : index === 0 ? "#38b6ff" : "#2b4554"; border.width: activeFocus || index === 0 ? 2 : 1
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button; Accessible.name: modelData.name
                    Keys.onReturnPressed: win.choose(modelData.id); Keys.onSpacePressed: win.choose(modelData.id)
                    HoverHandler { id: hv }
                    TapHandler { enabled: win.loaded && !win.waiting; onTapped: win.choose(card.modelData.id) }
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 18; spacing: 16
                        Rectangle {
                            Layout.preferredWidth: 56; Layout.preferredHeight: 56; radius: 16; color: card.modelData.tint
                            Image { anchors.fill: parent; visible: card.index === 0; source: Qt.resolvedUrl("../logo.png"); sourceSize: Qt.size(112, 112) }
                            Text { anchors.centerIn: parent; visible: card.index !== 0; text: card.modelData.letter; color: "#fff"; font.pixelSize: 24; font.bold: true }
                        }
                        ColumnLayout {
                            spacing: 3
                            Text { text: card.modelData.name; color: "#fff"; font.pixelSize: 20; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true }
                            Text { text: card.modelData.text; color: "#b9ccd6"; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                        }
                    }
                }
            }
        }

        // --- Windows: pagina di Microsoft ---
        ColumnLayout {
            visible: win.page === "web"; spacing: 10
            Layout.fillWidth: true; Layout.fillHeight: true
            RowLayout {
                Layout.fillWidth: true; spacing: 12
                Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; color: "#fff"; font.pixelSize: 15
                       text: "Questa è la pagina di Microsoft. Scegli " + win.osName + " e la lingua, poi premi il pulsante di download a 64 bit (x64): il resto lo fa Horizon Recovery." }
                HButton { primary: false; text: "Ho già il file ISO"; onClicked: { win.page = "files"; win.waiting = true; backend.call("files", "", "") } }
                HButton { primary: false; text: "Indietro"; onClicked: win.home() }
            }
            Panel {
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                Loader {
                    id: web
                    anchors.fill: parent; anchors.margins: 2
                    active: win.page === "web" && backend.web
                    onActiveChanged: if (active) setSource("WebPage.qml", { start: "https://www.microsoft.com/it-it/software-download/" + (win.os === "windows10" ? "windows10ISO" : "windows11") })
                }
                Connections {
                    target: web.item
                    ignoreUnknownSignals: true
                    function onPicked(url, name) {
                        if (!/\.iso$/i.test(name)) { win.fail("Quel file non è una ISO: scegli «Download a 64 bit» sotto «Scarica l'immagine del disco (ISO)»."); return }
                        win.error = ""; win.source = { type: "url", url: url }; win.waiting = true
                        backend.call("head", url, "")
                    }
                }
                Text { anchors.centerIn: parent; visible: !backend.web; text: "Qui non c'è un browser: usa un file ISO da chiavetta."; color: "#b9ccd6"; font.pixelSize: 16 }
            }
        }

        // --- file ISO ---
        ColumnLayout {
            visible: win.page === "files"; spacing: 12
            Layout.fillWidth: true; Layout.fillHeight: true
            Text { text: win.isWin ? "Scegli il file ISO di " + win.osName : "Scegli un file ISO"; color: "#fff"; font.pixelSize: 22; font.bold: true }
            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; color: "#b9ccd6"; font.pixelSize: 14
                   text: win.isWin ? "Copialo su una chiavetta USB e collegala a questo PC."
                                   : "Vanno bene Ubuntu e tutte le sue versioni, Linux Mint e Horizon OS. Metti il file su una chiavetta USB e collegala a questo PC." }
            ListView {
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 8
                model: win.isoFiles
                delegate: Panel {
                    required property var modelData
                    width: ListView.view.width; height: 64
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 14
                        Text { text: modelData.name; color: "#fff"; font.pixelSize: 16; Layout.fillWidth: true; elide: Text.ElideMiddle }
                        Text { text: (modelData.usb ? "USB · " : "Disco · ") + win.gb(modelData.size); color: "#b9ccd6"; font.pixelSize: 14 }
                        HButton { text: "Usa"; onClicked: { if (win.os === "custom") { win.osName = modelData.name.replace(/\.iso$/i, ""); if (/^horizon-os-/i.test(modelData.name)) { win.os = "horizon"; win.osName = "Horizon OS" } } win.isoSize = modelData.size; win.source = { type: "file", dev: modelData.dev, rel: modelData.rel }; win.setup() } }
                    }
                }
                Text { anchors.centerIn: parent; visible: !win.waiting && win.isoFiles.length === 0; text: "Nessun file ISO trovato."; color: "#b9ccd6"; font.pixelSize: 16 }
            }
            RowLayout {
                spacing: 12
                HButton { primary: false; text: "Indietro"; onClicked: win.home() }
                HButton { text: "Cerca di nuovo"; enabled: !win.waiting; onClicked: { win.waiting = true; backend.call("files", "", "") } }
            }
        }

        // --- disco ---
        ColumnLayout {
            visible: win.page === "setup"; spacing: 14
            Layout.fillWidth: true; Layout.fillHeight: true
            Text { text: win.osName + "  ·  " + win.gb(win.isoSize) + (win.source && win.source.type === "url" ? " da scaricare" : ""); color: "#fff"; font.pixelSize: 22; font.bold: true }
            RowLayout {
                visible: win.disks.length > 1; spacing: 10
                Text { text: "Disco:"; color: "#b9ccd6"; font.pixelSize: 15 }
                Repeater { model: win.disks; HButton { required property var modelData; required property int index; primary: win.diskIndex === index; text: modelData.model + " (" + win.gb(modelData.size) + ")"; onClicked: { win.diskIndex = index; win.replan() } } }
            }
            RowLayout {
                spacing: 14; Layout.fillWidth: true; Layout.maximumHeight: 170
                ModeCard { value: "keep"; heading: "Conserva i miei file"
                    body: (win.disk && win.disk.home && win.disk.home.users.length ? "Restano le cartelle di " + win.disk.home.users.join(", ") + " (" + win.gb(win.disk.home.used) + ")" : "Le partizioni già presenti restano")
                          + (win.disk && win.disk.others.length ? " e " + win.disk.others.join(", ") : "") + ". "
                          + (win.os === "horizon" ? "Nell'installer scegli «Installa e conserva tutto»." : win.osName + " va nello spazio libero.") }
                ModeCard { value: "erase"; heading: "Cancella il disco"; body: "Si cancella tutto: file, programmi e ogni altro sistema su " + (win.disk ? win.disk.model + " (" + win.gb(win.disk.size) + ")" : "questo disco") + ". Non si può tornare indietro." }
            }
            HButton { visible: win.softlock; enabled: !win.waiting; text: "Disattiva Horizon SoftLock"
                      onClicked: { win.planError = ""; win.waiting = true; win.unlocking = true; backend.call("softlock-off", win.disk.path, "") } }
            Text { visible: win.planError !== ""; text: win.planError; color: "#ffc46b"; font.pixelSize: 15; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            ColumnLayout {
                visible: win.plan !== null; spacing: 8; Layout.fillWidth: true
                RowLayout {
                    visible: sizeSlider.visible; spacing: 14
                    Text { text: "Spazio per " + win.osName + ": " + win.gb(sizeSlider.value); color: "#fff"; font.pixelSize: 15; Layout.preferredWidth: 330 }
                    Slider { id: sizeSlider; Layout.preferredWidth: 420; visible: win.plan !== null && win.plan.mode === "keep" && win.plan.os_max > win.plan.os_min + 1073741824
                             from: win.plan ? win.plan.os_min : 0; to: win.plan ? win.plan.os_max : 1; stepSize: 1073741824; Accessible.name: "Spazio per il nuovo sistema" }
                }
                Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; color: "#b9ccd6"; font.pixelSize: 14
                       text: (win.isWin ? "Nel programma di Windows scegli «Spazio non allocato». Windows non legge i file del disco di Horizon OS: restano, ma si vedono solo da Linux."
                              : win.os === "horizon" ? "" : "Nel programma di installazione scegli di usare lo spazio libero (o «accanto»), non di cancellare il disco.")
                             + " In fondo al disco resta una partizione di " + win.gb(win.plan ? win.plan.installer[1] : 0) + " con il programma di installazione"
                             + (win.os === "horizon" ? ": Horizon OS la toglie da solo." : ": dopo puoi eliminarla.") }
                RowLayout {
                    visible: win.mode === "erase"; spacing: 12
                    Text { text: "Per confermare scrivi CANCELLA"; color: "#fff"; font.pixelSize: 15 }
                    TextField { id: confirm; implicitWidth: 220; implicitHeight: 42; leftPadding: 16; font.pixelSize: 16; color: "#fff"; Accessible.name: "Conferma: scrivi CANCELLA"
                                background: Rectangle { radius: 21; color: "#14222b"; border.color: confirm.activeFocus ? "#ffde59" : "#2b4554" } }
                }
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                spacing: 12
                HButton { primary: false; text: "Indietro"; onClicked: win.home() }
                HButton { text: "Prepara l'installazione"; tint: win.mode === "erase" ? Theme.bad : Theme.accent
                          enabled: win.plan !== null && !win.waiting && (win.mode === "keep" || confirm.text.trim().toUpperCase() === "CANCELLA")
                          onClicked: { win.error = ""; win.pct = 0; win.step = "Preparazione"; win.page = "work"; backend.prepare(JSON.stringify(win.request())) } }
            }
        }

        // --- lavoro / fine ---
        Item {
            visible: win.page === "work" || win.page === "done"
            Layout.fillWidth: true; Layout.fillHeight: true
            Panel {
                anchors.centerIn: parent; width: Math.min(parent.width, 760); height: wc.implicitHeight + 72
                ColumnLayout {
                    id: wc
                    anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.margins: 36; spacing: 18
                    Text { text: win.page === "done" ? win.osName + " è pronto" : "Preparo " + win.osName; color: "#fff"; font.pixelSize: 26; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Rectangle {
                        visible: win.page === "work"; Layout.fillWidth: true; height: 12; radius: 6; color: "#0b1a22"
                        Rectangle { height: parent.height; radius: 6; color: "#ffde59"; width: Math.max(12, parent.width * win.pct / 100) }
                    }
                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; color: "#b9ccd6"; font.pixelSize: 16
                           text: win.page === "done" ? "Riavvia: parte il programma di installazione di " + win.osName + "."
                                                     : win.step + "\n\nTieni il PC collegato alla corrente." }
                    HButton { visible: win.page === "done"; text: "Riavvia e installa"; onClicked: backend.power("reboot") }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Text { text: "Sviluppato da Horizon"; color: "#8fa8b5"; font.pixelSize: 13 }
            Item { Layout.fillWidth: true }
            Text { visible: win.waiting || !win.loaded; text: win.loaded ? "Attendi…" : "Controllo i dischi…"; color: "#ffde59"; font.pixelSize: 14 }
        }
    }

    // --- rete ---
    Popup {
        id: netPopup
        property bool scanning: false
        property string connecting: ""
        property string problem: ""
        property string chosen: ""
        anchors.centerIn: Overlay.overlay; width: 560; height: 520; modal: true; padding: 24
        background: Rectangle { radius: 20; color: "#14222b"; border.color: "#2b4554" }
        onOpened: { problem = ""; chosen = ""; scanning = true; backend.call("wifi-list", "", "") }
        contentItem: ColumnLayout {
            spacing: 12
            Text { text: "Internet"; color: "#fff"; font.pixelSize: 22; font.bold: true }
            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; color: "#b9ccd6"; font.pixelSize: 14; text: win.st.wifi ? "Con il cavo il PC si collega da solo. Oppure scegli una rete Wi-Fi:" : "Non trovo una scheda Wi-Fi: collega il cavo di rete." }
            ListView {
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 6; model: win.nets
                delegate: Rectangle {
                    required property var modelData
                    width: ListView.view.width; height: 46; radius: 12; color: netPopup.chosen === modelData.ssid ? "#17394a" : "#0f1a21"
                    Text { anchors.verticalCenter: parent.verticalCenter; x: 14; text: (modelData.active ? "✓ " : "") + modelData.ssid; color: "#fff"; font.pixelSize: 15 }
                    Text { anchors.verticalCenter: parent.verticalCenter; anchors.right: parent.right; anchors.rightMargin: 14; text: (modelData.secure ? "protetta · " : "") + modelData.signal + "%"; color: "#b9ccd6"; font.pixelSize: 13 }
                    TapHandler { onTapped: { netPopup.chosen = modelData.ssid; pw.text = ""; pw.visible = modelData.secure; if (modelData.secure) pw.forceActiveFocus() } }
                }
            }
            TextField { id: pw; visible: false; Layout.fillWidth: true; implicitHeight: 42; leftPadding: 16; echoMode: TextInput.Password; placeholderText: "Password della rete"; placeholderTextColor: "#8fa8b5"; color: "#fff"; font.pixelSize: 15
                        background: Rectangle { radius: 21; color: "#0f1a21"; border.color: "#2b4554" } }
            Text { visible: netPopup.problem !== ""; text: netPopup.problem; color: "#ffc46b"; font.pixelSize: 14 }
            RowLayout {
                spacing: 10
                HButton { primary: false; text: "Chiudi"; onClicked: netPopup.close() }
                HButton { primary: false; text: netPopup.scanning ? "Cerco…" : "Aggiorna"; enabled: !netPopup.scanning; onClicked: { netPopup.scanning = true; backend.call("wifi-list", "", ""); backend.call("status", "", "") } }
                HButton { text: netPopup.connecting ? "Collegamento…" : "Collega"; enabled: netPopup.chosen !== "" && !netPopup.connecting
                          onClicked: { netPopup.connecting = netPopup.chosen; netPopup.problem = ""; backend.call("wifi-connect", netPopup.chosen, pw.text + "\n") } }
            }
        }
    }
}
