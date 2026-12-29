import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCMUtils

KCMUtils.SimpleKCM {
    id: root

    readonly property var info: kcm.info
    readonly property bool ready: info.enabled !== undefined
    readonly property bool live: info.live === true
    readonly property bool locked: info.enabled === true
    property string error: ""

    Connections {
        target: kcm
        function onFinished(ok, message) { root.error = ok ? "" : message }
    }

    Kirigami.PromptDialog {
        id: ask
        title: "Aprire le impostazioni del BIOS?"
        subtitle: "Il PC si riavvia subito: salva prima il tuo lavoro. Quando hai finito, torna qui e riattiva SoftLock."
        standardButtons: Kirigami.Dialog.Cancel
        customFooterActions: Kirigami.Action { text: "Riavvia ora"; icon.name: "system-reboot"; onTriggered: { ask.close(); kcm.reboot(true) } }
    }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        Kirigami.InlineMessage { Layout.fillWidth: true; visible: root.error !== ""; type: Kirigami.MessageType.Error; text: root.error }
        Kirigami.InlineMessage { Layout.fillWidth: true; visible: root.live; text: "Horizon OS non è ancora installato su questo PC." }

        RowLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.largeSpacing * 2
            Kirigami.Icon { source: "horizon-softlock"; Layout.preferredWidth: Kirigami.Units.iconSizes.huge; Layout.preferredHeight: Kirigami.Units.iconSizes.huge }
            ColumnLayout {
                Layout.fillWidth: true
                Kirigami.Heading { text: !root.ready ? "Controllo…" : root.locked ? "SoftLock è attivo" : "SoftLock è disattivato"; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                QQC2.Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; opacity: 0.8
                    text: root.locked ? "Le impostazioni del BIOS non si possono aprire da Horizon OS." : "Le impostazioni del BIOS si possono aprire e cambiare."
                    visible: root.ready
                }
            }
            QQC2.Switch {
                text: root.locked ? "Attivo" : "Disattivato"
                Accessible.name: "Horizon SoftLock"
                enabled: root.ready && !root.live && !kcm.busy
                checked: root.locked
                onToggled: {
                    root.error = ""
                    kcm.run([checked ? "on" : "off"])
                    checked = Qt.binding(() => root.locked)      // cambia davvero solo dopo la password
                }
            }
        }

        Kirigami.Separator { Layout.fillWidth: true }

        Kirigami.FormLayout {
            Layout.fillWidth: true
            QQC2.Label { Kirigami.FormData.label: "Impostazioni del BIOS:"; text: root.locked ? "Bloccate" : "Aperte" }
            QQC2.Label { Kirigami.FormData.label: "Ordine di avvio:"; visible: root.info.uefi === true; text: root.locked ? "Prima i sistemi installati, poi le chiavette USB" : "Non protetto" }
            QQC2.Label { Kirigami.FormData.label: "Altri sistemi:"; text: root.locked ? "Horizon Recovery non li installa" : "Si possono installare" }
            QQC2.Label { Kirigami.FormData.label: "Password del BIOS:"; visible: root.info.bios_password !== null && root.info.bios_password !== undefined; text: root.info.bios_password === true ? "Presente" : "Non impostata" }
            QQC2.Button {
                visible: root.info.uefi === true
                enabled: root.ready && !root.locked && !root.live && !kcm.busy
                icon.name: "system-reboot"
                text: "Riavvia e apri le impostazioni del BIOS"
                onClicked: { root.error = ""; ask.open() }
            }
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: root.ready && !root.live && root.info.bios_password !== true
            type: Kirigami.MessageType.Information
            text: "All'accensione il tasto del BIOS (per esempio Canc o F2) funziona ancora: in quel momento Horizon OS non è acceso e non può bloccarlo. "
                + "Per chiudere anche quello, disattiva SoftLock, apri le impostazioni del BIOS, metti una password di amministratore e scrivila in un posto sicuro."
        }
    }
}
