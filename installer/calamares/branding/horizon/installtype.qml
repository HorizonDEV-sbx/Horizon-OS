/* Horizon OS — scelta del tipo di installazione (packagechooserq@installtype).
   Scrive config.packageChoice = essential | typical | max | workstation  →  GlobalStorage "packagechooser_installtype"
   Se il PC non ha i requisiti minimi per il gaming (detect-gpu → Detected.lowspec) c'è solo Workstation. */
import io.calamares.core 1.0
import io.calamares.ui 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "gpu-detected.js" as Detected

Rectangle {
    id: page
    color: "#120818"

    readonly property bool lowspec: Detected.lowspec === true
    function onActivate() {
        if (lowspec) config.packageChoice = "workstation"
        else if (config.packageChoice === "") config.packageChoice = "typical"
        page.forceActiveFocus()   // i tasti 1/2/3 funzionano senza dover cliccare prima
        for (var i = 0; i < cards.count; i++) cards.itemAt(i).enter()
        header.opacity = 0; headerAnim.restart()
    }
    function onLeave() { }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 40
        spacing: 26

        Column {
            id: header
            Layout.alignment: Qt.AlignHCenter
            spacing: 6
            NumberAnimation on opacity { id: headerAnim; from: 0; to: 1; duration: 500; running: false }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: page.lowspec ? qsTr("Verrà installato Horizon Workstation") : qsTr("Scegli il tipo di installazione")
                color: "#ffffff"; font.pixelSize: 32; font.bold: true
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                horizontalAlignment: Text.AlignHCenter
                text: page.lowspec
                      ? qsTr("Questo PC non ha i requisiti minimi per le versioni gaming di Horizon OS: %1.\n" +
                             "Horizon Workstation è più leggera ed è l'unica opzione disponibile.").arg(Detected.lowspecReason)
                      : qsTr("Potrai aggiungere o togliere programmi in qualsiasi momento dall'App Store.")
                color: page.lowspec ? "#ffd27a" : "#cbb7d6"; font.pixelSize: 15
            }
        }

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 26
            Repeater {
                id: cards
                model: page.lowspec ? allCards.filter(function(c) { return c.id === "workstation" }) : allCards
                readonly property var allCards: [
                    { id: "essential", title: qsTr("Essential"), badge: "",
                      subtitle: qsTr("Il minimo indispensabile, per chi vuole scegliere tutto da sé."),
                      features: [ qsTr("Driver grafici"), qsTr("Opera GX (browser predefinito)") ] },
                    { id: "typical", title: qsTr("Tipica"), badge: qsTr("Consigliata"),
                      subtitle: qsTr("Pronto per giocare appena acceso."),
                      features: [ qsTr("Driver grafici"), qsTr("Opera GX (browser predefinito)"), qsTr("Steam"),
                                  qsTr("GPU-Viewer e nvtop (informazioni e monitor GPU)"),
                                  qsTr("GameMode, MangoHud, Gamescope"), qsTr("Lutris, ProtonUp-Qt") ] },
                    { id: "max", title: qsTr("MAX"), badge: "",
                      subtitle: qsTr("Tutto della Tipica, più gli strumenti avanzati."),
                      features: [ qsTr("Tutto della Tipica"), qsTr("LACT (overclock e ventole GPU)"),
                                  qsTr("CoreCtrl, cpupower-gui (profili e frequenze CPU)"),
                                  qsTr("GOverlay (configurazione MangoHud)"), qsTr("Claude Desktop"),
                                  qsTr("Heroic Games Launcher, Bottles") ] },
                    { id: "workstation", title: qsTr("Workstation"), badge: "", accent: "#68b2f7",
                      subtitle: qsTr("Horizon Workstation: per lavoro e studio, senza strumenti per il gaming."),
                      features: [ qsTr("Driver grafici generici (open source)"), qsTr("Firefox (browser predefinito)"),
                                  qsTr("Tema blu Workstation"), qsTr("Nessun software per il gaming") ] }
                ]
                delegate: ChoiceCard {
                    Layout.preferredWidth: Math.min(380, (page.width - 180) / (page.lowspec ? 1 : 4))
                    Layout.preferredHeight: Math.min(470, page.height - 260)
                    order: index
                    choiceId: modelData.id
                    title: modelData.title
                    subtitle: modelData.subtitle
                    badge: modelData.badge
                    features: modelData.features
                    accent: modelData.accent || "#cc4df0"
                    selected: config.packageChoice === modelData.id
                    onPicked: function(id) { config.packageChoice = id }
                }
            }
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Math.min(page.width - 80, 1100)
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            color: "#a993b6"; font.pixelSize: 13
            text: page.lowspec
                  ? qsTr("Serve una connessione a Internet: Firefox e gli altri programmi vengono scaricati dai repository " +
                         "ufficiali durante l'installazione.")
                  : qsTr("Serve una connessione a Internet: Opera GX, Firefox, Steam, i driver NVIDIA e gli altri programmi " +
                       "vengono scaricati dai repository ufficiali durante l'installazione. Steam, Opera GX, " +
                       "NVIDIA e Claude Desktop sono software proprietario con licenze dei rispettivi produttori, " +
                       "che si accettano al primo utilizzo.")
        }
        Item { Layout.fillHeight: true }
    }

    // Tastiera: 1/2/3/4 scelgono la modalità
    focus: true
    Keys.onPressed: function(e) {
        if (page.lowspec) return
        if (e.key === Qt.Key_1) config.packageChoice = "essential"
        else if (e.key === Qt.Key_2) config.packageChoice = "typical"
        else if (e.key === Qt.Key_3) config.packageChoice = "max"
        else if (e.key === Qt.Key_4) config.packageChoice = "workstation"
    }
}
