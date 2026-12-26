/* Horizon OS — selettore dei driver grafici (packagechooserq@gpu).
   La GPU rilevata arriva da gpu-detected.js, generato da detect-gpu all'avvio dell'installer.
   Scrive config.packageChoice = nvidia | mesa | auto  →  GlobalStorage "packagechooser_gpu" */
import io.calamares.core 1.0
import io.calamares.ui 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "gpu-detected.js" as Detected

Rectangle {
    id: page
    color: "#081218"

    // Horizon Workstation usa sempre i driver generici (scelta fatta nella pagina precedente)
    property bool workstation: false
    function onActivate() {
        try { workstation = Global.value("packagechooser_installtype") === "workstation" } catch (e) { workstation = false }
        if (workstation) config.packageChoice = "mesa"
        else if (config.packageChoice === "") config.packageChoice = Detected.recommended
        page.forceActiveFocus()   // i tasti 1/2/3 funzionano senza dover cliccare prima
        for (var i = 0; i < cards.count; i++) cards.itemAt(i).enter()
    }
    function onLeave() { }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 40
        spacing: 22

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("Driver grafici")
            color: "#ffffff"; font.pixelSize: 32; font.bold: true
        }
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            radius: 18
            color: Qt.rgba(1.000, 1.000, 1.000, 0.06)
            implicitWidth: detectedText.implicitWidth + 40
            implicitHeight: 44
            Text {
                id: detectedText
                anchors.centerIn: parent
                text: page.workstation
                      ? qsTr("Horizon Workstation usa i driver generici open source  ·  GPU: %1").arg(Detected.summary)
                      : qsTr("GPU rilevata: %1").arg(Detected.summary)
                color: "#6acaf0"; font.pixelSize: 16
            }
        }

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 26
            Repeater {
                id: cards
                model: [
                    { id: "nvidia", title: qsTr("NVIDIA"),
                      badge: Detected.recommended === "nvidia" ? qsTr("Consigliato") : "",
                      subtitle: qsTr("Driver proprietari NVIDIA (moduli open, firmati per Secure Boot)."),
                      features: [ qsTr("Per GeForce GTX 16xx / RTX 20xx e successive (incl. RTX 50xx)"),
                                  qsTr("Versione scelta automaticamente da ubuntu-drivers"),
                                  qsTr("Librerie a 32 bit per Steam/Proton") ] },
                    { id: "mesa", title: qsTr("Intel / AMD"),
                      badge: Detected.recommended === "mesa" ? qsTr("Consigliato") : "",
                      subtitle: qsTr("Driver open source Mesa, già inclusi nel sistema."),
                      features: [ qsTr("Grafica integrata Intel e Radeon"), qsTr("Vulkan, accelerazione video VA-API"),
                                  qsTr("Nessun download aggiuntivo") ] },
                    { id: "auto", title: qsTr("Automatico"), badge: "",
                      subtitle: qsTr("Installa i driver aggiuntivi consigliati per questo PC."),
                      features: [ qsTr("Usa ubuntu-drivers per GPU, Wi-Fi e altro hardware"),
                                  qsTr("Utile con hardware misto o poco comune") ] }
                ]
                delegate: ChoiceCard {
                    Layout.preferredWidth: Math.min(360, (page.width - 160) / 3)
                    Layout.preferredHeight: Math.min(360, page.height - 300)
                    order: index
                    choiceId: modelData.id
                    title: modelData.title
                    subtitle: modelData.subtitle
                    badge: modelData.badge
                    features: modelData.features
                    selected: config.packageChoice === modelData.id
                    dimmed: page.workstation && modelData.id !== "mesa"
                    onPicked: function(id) { if (!page.workstation) config.packageChoice = id }
                }
            }
        }
        Item { Layout.fillHeight: true }
    }

    focus: true
    Keys.onPressed: function(e) {
        if (page.workstation) return
        if (e.key === Qt.Key_1) config.packageChoice = "nvidia"
        else if (e.key === Qt.Key_2) config.packageChoice = "mesa"
        else if (e.key === Qt.Key_3) config.packageChoice = "auto"
    }
}
