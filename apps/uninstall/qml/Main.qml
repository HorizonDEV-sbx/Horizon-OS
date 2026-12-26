import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 900; height: 760
    minimumWidth: 700; minimumHeight: 640
    visible: true
    title: "Disinstalla Horizon OS"
    color: Theme.bg

    property var info: JSON.parse(backend.info)
    property bool canRecovery: info.recovery_problem === ""
    property string choice: canRecovery ? "online" : "none"
    property int page: backend.armed ? 3 : 0        // 0 scelta, 1 conferma, 2 lavoro, 3 pronto
    property int pct: 0
    property string step: ""
    property string error: ""
    readonly property string word: "DISINSTALLA"

    onClosing: function(close) { if (backend.busy) { close.accepted = false; toast.show("Attendi la fine della preparazione") } }

    Connections {
        target: backend
        function onProgress(p, m) { win.pct = p; if (m) win.step = m }
        function onMessage(m) { toast.show(m) }
        function onFinished(ok, msg) {
            win.error = ok ? "" : msg
            win.page = backend.armed ? 3 : 0
        }
    }

    FileDialog {
        id: picker
        title: "Scegli Horizon Recovery"
        nameFilters: ["Horizon Recovery (*.iso)"]
        onAccepted: { backend.chooseFile(selectedFile.toString()); if (backend.file !== "") win.choice = "file" }
    }

    component Choice: HCard {
        id: ch
        property string value
        property string heading
        property string body
        property bool usable: true
        readonly property bool on: win.choice === value
        Layout.fillWidth: true
        implicitHeight: cc.implicitHeight + 32
        hoverable: usable
        border.color: on ? Theme.accent : Theme.border
        border.width: on ? 2 : 1
        enabled: usable
        activeFocusOnTab: usable
        Accessible.role: Accessible.RadioButton
        Accessible.name: heading
        Accessible.checked: on
        Keys.onSpacePressed: pick()
        function pick() { if (value === "file") picker.open(); else win.choice = value }
        RowLayout {
            anchors.fill: parent; anchors.margins: 16; spacing: 16
            Rectangle {
                width: 22; height: 22; radius: 11; color: "transparent"
                border.width: 2; border.color: ch.on ? Theme.accent : Theme.dim
                Rectangle { anchors.centerIn: parent; width: 10; height: 10; radius: 5; color: Theme.accent; visible: ch.on }
            }
            ColumnLayout {
                id: cc
                spacing: 4
                Text { text: ch.heading; color: ch.usable ? Theme.text : Theme.dim; font.pixelSize: 16; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                Text { text: ch.body; color: ch.usable ? Theme.sub : Theme.dim; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            }
        }
        TapHandler { onTapped: ch.pick() }
    }

    component Line: RowLayout {
        property string mark
        property color tint
        property alias text: lt.text
        spacing: 12
        Layout.fillWidth: true
        Text { text: parent.mark; color: parent.tint; font.pixelSize: 16; font.bold: true; Layout.preferredWidth: 18; Layout.alignment: Qt.AlignTop }
        Text { id: lt; color: Theme.text; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    }

    ColumnLayout {
        anchors.fill: parent; anchors.margins: 32; spacing: 20

        RowLayout {
            spacing: 18
            Image { source: "file:///usr/share/icons/hicolor/scalable/apps/horizon-uninstall.svg"; sourceSize: Qt.size(128, 128); Layout.preferredWidth: 64; Layout.preferredHeight: 64 }
            ColumnLayout {
                spacing: 2
                Text { text: ["Disinstalla Horizon OS", "Controlla prima di continuare", "Preparazione in corso…", "Tutto pronto"][win.page]; color: Theme.text; font.pixelSize: 28; font.bold: true }
                Text { text: "I tuoi file personali restano sempre sul disco."; color: Theme.sub; font.pixelSize: 14 }
            }
        }

        Rectangle {
            visible: win.error !== "" || win.info.problem !== ""
            Layout.fillWidth: true; radius: 12; color: Qt.rgba(Theme.bad.r, Theme.bad.g, Theme.bad.b, 0.14)
            implicitHeight: et.implicitHeight + 24
            Text { id: et; anchors.fill: parent; anchors.margins: 12; text: win.info.problem || win.error; color: Theme.text; font.pixelSize: 14; wrapMode: Text.WordWrap }
        }

        // --- 0: scelta ---
        ColumnLayout {
            visible: win.page === 0 && win.info.problem === ""
            spacing: 12
            Text { text: "Cosa vuoi mettere al posto di Horizon OS?"; color: Theme.text; font.pixelSize: 18; font.bold: true }
            Choice {
                value: "online"; usable: win.canRecovery
                heading: "Horizon Recovery (consigliato)"
                body: "Si scarica ora da Internet. Al riavvio ti fa installare Horizon OS, Ubuntu, Kubuntu, Linux Mint, Windows 10, Windows 11 e altri sistemi, senza chiavetta USB."
            }
            Choice {
                value: "file"; usable: win.canRecovery
                heading: "Horizon Recovery da un file"
                body: backend.file !== "" ? backend.fileText : "Se l'hai già scaricata: scegli il file horizon-recovery-…-amd64.iso."
            }
            Choice {
                value: "none"
                heading: "Niente: togli solo Horizon OS"
                body: win.info.others.length ? "Il PC si avvierà con " + win.info.others.join(", ") + "."
                                             : "Attenzione: su questo PC non ci sono altri sistemi. Per usarlo ti servirà una chiavetta USB di installazione."
            }
            Text { visible: !win.canRecovery; text: win.info.recovery_problem; color: Theme.warn; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        }

        // --- 1: conferma ---
        ColumnLayout {
            visible: win.page === 1
            spacing: 12
            Line { mark: "✓"; tint: Theme.ok; text: "Restano: i file di tutti gli utenti (Documenti, Immagini, Scaricati, Desktop…), le password e le reti Wi-Fi salvate." }
            Line { mark: "✓"; tint: Theme.ok; text: "Gli altri sistemi e gli altri dischi non vengono toccati." }
            Line { mark: "✕"; tint: Theme.bad; text: "Si cancellano: Horizon OS, tutti i programmi e le app installate, i file fuori dalle cartelle personali (per esempio in /var o /opt)." }
            Line { mark: "!"; tint: Theme.warn; text: "Windows non legge i file del disco di Horizon OS. Se vuoi passare a Windows, copia prima quello che ti serve su un disco esterno." }
            Line { visible: win.choice === "none" && !win.info.others.length; mark: "!"; tint: Theme.warn; text: "Senza Horizon Recovery e senza altri sistemi, il PC non si avvierà più finché non ne installi uno da una chiavetta USB." }
            Item { height: 6 }
            Text { text: "Per continuare scrivi " + win.word; color: Theme.text; font.pixelSize: 15 }
            TextField {
                id: confirm
                Layout.preferredWidth: 280; implicitHeight: 42; leftPadding: 16
                color: Theme.text; font.pixelSize: 16; placeholderText: win.word; placeholderTextColor: Theme.dim
                Accessible.name: "Conferma: scrivi " + win.word
                background: Rectangle { radius: 21; color: Theme.card; border.color: confirm.activeFocus ? Theme.accent : Theme.border }
            }
        }

        // --- 2: lavoro ---
        ColumnLayout {
            visible: win.page === 2
            spacing: 14
            Text { text: win.step; color: Theme.text; font.pixelSize: 16; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Rectangle {
                Layout.fillWidth: true; height: 10; radius: 5; color: Theme.card
                Rectangle { height: parent.height; radius: 5; color: Theme.accent; width: Math.max(10, parent.width * win.pct / 100); Behavior on width { NumberAnimation { duration: 300 } } }
            }
            Text { text: "Per ora non viene cancellato niente: Horizon OS funziona ancora."; color: Theme.sub; font.pixelSize: 13 }
        }

        // --- 3: pronto ---
        ColumnLayout {
            visible: win.page === 3
            spacing: 12
            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.text; font.pixelSize: 16
                   text: "Al prossimo riavvio Horizon OS viene rimosso. Dura pochi minuti: tieni il PC collegato alla corrente." }
            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.warn; font.pixelSize: 14
                   text: "Vale anche se riavvii o spegni il PC da un'altra parte. Se hai cambiato idea, premi «Annulla la disinstallazione» adesso: dopo il riavvio non si può più." }
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            spacing: 12
            Text { text: "Sviluppato da Horizon"; color: Theme.dim; font.pixelSize: 12 }
            Item { Layout.fillWidth: true }
            HButton { visible: win.page === 0; primary: false; text: "Chiudi"; onClicked: win.close() }
            HButton { visible: win.page === 0 && win.info.problem === ""; text: "Avanti"; onClicked: { win.error = ""; confirm.text = ""; win.page = 1; confirm.forceActiveFocus() } }
            HButton { visible: win.page === 1; primary: false; text: "Indietro"; onClicked: win.page = 0 }
            HButton { visible: win.page === 1; tint: Theme.bad; text: "Prepara la disinstallazione"; enabled: confirm.text.trim().toUpperCase() === win.word
                      onClicked: { win.pct = 0; win.step = "In attesa dell'autorizzazione"; win.page = 2; backend.prepare(win.choice) } }
            HButton { visible: win.page === 3; primary: false; enabled: !backend.busy; text: "Annulla la disinstallazione"; onClicked: backend.cancel() }
            HButton { visible: win.page === 3; tint: Theme.bad; enabled: !backend.busy; text: "Riavvia e disinstalla"; onClicked: backend.reboot() }
        }
    }

    Rectangle {
        id: toast
        function show(m) { tt.text = m; opacity = 1; hide.restart() }
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 90
        width: tt.implicitWidth + 40; height: 42; radius: 21; color: Theme.cardHover; border.color: Theme.border; opacity: 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Text { id: tt; anchors.centerIn: parent; color: Theme.text; font.pixelSize: 14 }
        Timer { id: hide; interval: 4000; onTriggered: toast.opacity = 0 }
    }
}
