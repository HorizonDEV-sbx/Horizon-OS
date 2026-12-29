import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCMUtils

KCMUtils.SimpleKCM {
    id: root

    readonly property var info: kcm.info
    readonly property bool ready: info.problem !== undefined
    readonly property bool armed: info.armed === true
    readonly property bool canRecovery: ready && info.recovery_problem === ""
    readonly property var others: info.others || []
    readonly property string word: "DISINSTALLA"
    property string choice: "online"
    property string file: ""
    property bool confirming: false
    property string error: ""
    // 0 scelta, 1 conferma, 2 lavoro, 3 pronto
    readonly property int page: kcm.busy ? 2 : armed ? 3 : confirming ? 1 : 0

    onInfoChanged: if (ready && !canRecovery) choice = "none"

    Connections {
        target: kcm
        function onFinished(ok, message) { root.confirming = false; root.error = ok ? "" : message }
    }

    FileDialog {
        id: picker
        title: "Scegli Horizon Recovery"
        nameFilters: ["Horizon Recovery (*.iso)"]
        onAccepted: {
            const path = decodeURIComponent(selectedFile.toString().replace(/^file:\/\//, ""))
            if (/\/horizon-recovery-[^\/]*\.iso$/.test(path)) { root.file = path; root.choice = "file"; root.error = "" }
            else root.error = "Questo file non è Horizon Recovery (horizon-recovery-…-amd64.iso)"
        }
    }

    component Note: RowLayout {
        property alias icon: ni.source
        property alias text: nt.text
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing
        Kirigami.Icon { id: ni; Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium; Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium; Layout.alignment: Qt.AlignTop }
        QQC2.Label { id: nt; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    }

    component Choice: ColumnLayout {
        property string value
        property string body
        property alias text: rb.text
        Layout.fillWidth: true
        spacing: 0
        QQC2.RadioButton {
            id: rb
            Layout.fillWidth: true
            checked: root.choice === parent.value
            onClicked: {
                if (parent.value === "file" && root.file === "") picker.open(); else root.choice = parent.value
                checked = Qt.binding(() => root.choice === parent.value)
            }
        }
        QQC2.Label { Layout.fillWidth: true; Layout.leftMargin: Kirigami.Units.gridUnit * 1.6; wrapMode: Text.WordWrap; opacity: 0.8; text: parent.body }
    }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        Kirigami.InlineMessage { Layout.fillWidth: true; visible: root.error !== ""; type: Kirigami.MessageType.Error; text: root.error }
        Kirigami.InlineMessage { Layout.fillWidth: true; visible: root.ready && root.info.problem !== ""; type: Kirigami.MessageType.Warning; text: root.info.problem || "" }

        RowLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.largeSpacing * 2
            Kirigami.Icon { source: "horizon-uninstall"; Layout.preferredWidth: Kirigami.Units.iconSizes.huge; Layout.preferredHeight: Kirigami.Units.iconSizes.huge }
            ColumnLayout {
                Layout.fillWidth: true
                Kirigami.Heading { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: ["Cosa vuoi mettere al posto di Horizon OS?", "Controlla prima di continuare", "Preparazione in corso…", "Tutto pronto"][root.page] }
                QQC2.Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; opacity: 0.8; text: "I tuoi file personali restano sempre sul disco." }
            }
        }

        // --- 0: scelta ---
        ColumnLayout {
            visible: root.page === 0 && root.ready && root.info.problem === ""
            spacing: Kirigami.Units.largeSpacing
            Choice {
                value: "online"; enabled: root.canRecovery
                text: "Horizon Recovery (consigliato)"
                body: "Si scarica ora da Internet. Al riavvio ti fa installare Horizon OS, Ubuntu, Kubuntu, Linux Mint, Windows 10, Windows 11 e altri sistemi, senza chiavetta USB."
            }
            Choice {
                value: "file"; enabled: root.canRecovery
                text: "Horizon Recovery da un file"
                body: root.file !== "" ? root.file : "Se l'hai già scaricata: scegli il file horizon-recovery-…-amd64.iso."
            }
            QQC2.Button { visible: root.choice === "file"; Layout.leftMargin: Kirigami.Units.gridUnit * 1.6; text: "Scegli un altro file…"; icon.name: "document-open"; onClicked: picker.open() }
            Choice {
                value: "none"
                text: "Niente: togli solo Horizon OS"
                body: root.others.length ? "Il PC si avvierà con " + root.others.join(", ") + "."
                                         : "Attenzione: su questo PC non ci sono altri sistemi. Per usarlo ti servirà una chiavetta USB di installazione."
            }
            Note { visible: !root.canRecovery; icon: "data-warning"; text: root.info.recovery_problem || "" }
            QQC2.Button { Layout.alignment: Qt.AlignRight; text: "Avanti"; icon.name: "go-next"; onClicked: { root.error = ""; confirm.text = ""; root.confirming = true; confirm.forceActiveFocus() } }
        }

        // --- 1: conferma ---
        ColumnLayout {
            visible: root.page === 1
            spacing: Kirigami.Units.largeSpacing
            Note { icon: "dialog-ok-apply"; text: "Restano: i file di tutti gli utenti (Documenti, Immagini, Scaricati, Desktop…), le password e le reti Wi-Fi salvate." }
            Note { icon: "dialog-ok-apply"; text: "Gli altri sistemi e gli altri dischi non vengono toccati." }
            Note { icon: "edit-delete"; text: "Si cancellano: Horizon OS, tutti i programmi e le app installate, i file fuori dalle cartelle personali (per esempio in /var o /opt)." }
            Note { icon: "data-warning"; text: "Windows non legge i file del disco di Horizon OS. Se vuoi passare a Windows, copia prima quello che ti serve su un disco esterno." }
            Note { visible: root.choice === "none" && !root.others.length; icon: "data-warning"; text: "Senza Horizon Recovery e senza altri sistemi, il PC non si avvierà più finché non ne installi uno da una chiavetta USB." }
            QQC2.Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "Per continuare scrivi " + root.word }
            QQC2.TextField { id: confirm; placeholderText: root.word; Accessible.name: "Conferma: scrivi " + root.word }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                QQC2.Button { text: "Indietro"; icon.name: "go-previous"; onClicked: root.confirming = false }
                QQC2.Button {
                    text: "Prepara la disinstallazione"; icon.name: "edit-delete"
                    enabled: confirm.text.trim().toUpperCase() === root.word
                    onClicked: kcm.run(["prepare", "--recovery", root.choice === "file" ? root.file : root.choice])
                }
            }
        }

        // --- 2: lavoro ---
        ColumnLayout {
            visible: root.page === 2
            spacing: Kirigami.Units.largeSpacing
            QQC2.Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: kcm.step || "In attesa dell'autorizzazione" }
            QQC2.ProgressBar { Layout.fillWidth: true; from: 0; to: 100; value: kcm.percent }
            QQC2.Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; opacity: 0.8; text: "Per ora non viene cancellato niente: Horizon OS funziona ancora. Tieni aperta la finestra di Impostazioni: se la chiudi, la preparazione si annulla." }
        }

        // --- 3: pronto ---
        ColumnLayout {
            visible: root.page === 3
            spacing: Kirigami.Units.largeSpacing
            QQC2.Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "Al prossimo riavvio Horizon OS viene rimosso. Dura pochi minuti: tieni il PC collegato alla corrente." }
            Note { icon: "data-warning"; text: "Vale anche se riavvii o spegni il PC da un'altra parte. Se hai cambiato idea, annulla adesso: dopo il riavvio non si può più." }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                QQC2.Button { text: "Annulla la disinstallazione"; icon.name: "dialog-cancel"; onClicked: kcm.run(["cancel"]) }
                QQC2.Button { text: "Riavvia e disinstalla"; icon.name: "system-reboot"; onClicked: kcm.reboot(false) }
            }
        }
    }
}
