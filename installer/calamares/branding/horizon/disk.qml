/* Horizon OS — pagina "Disco" (packagechooserq@disk), dopo il benvenuto.
   "Cancella il disco e installa": si prosegue con la pagina delle partizioni di Calamares.
   "Installa e conserva tutto": la pagina scrive /run/horizon-installer/next.json e run-installer riapre
   l'installer nella modalità giusta (keep = al posto di un Linux tenendo la Home, windows = accanto a Windows).
   I sistemi trovati vengono da detect-systems (systems-detected.js). */
import io.calamares.core 1.0
import io.calamares.ui 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "systems-detected.js" as Found

Rectangle {
    id: page
    color: "#120818"

    readonly property var systems: Found.systems || []
    property string switching: ""

    function onActivate() {
        config.packageChoice = "erase"
        page.forceActiveFocus()
        for (var i = 0; i < cards.count; i++) cards.itemAt(i).enter()
    }
    function onLeave() { }

    function keep(s) {
        page.switching = s.kind === "windows" ? qsTr("Preparo l'installazione accanto a %1…").arg(s.name)
                                              : qsTr("Preparo \"Installa e conserva tutto\"…")
        var x = new XMLHttpRequest()
        x.open("PUT", "file:///run/horizon-installer/next.json")
        x.send(JSON.stringify({ mode: s.kind === "windows" ? "windows" : "keep", id: s.id }))
        // run-installer chiude e riapre l'installer: se non succede entro 8 s, si torna alla pagina
        resetTimer.restart()
    }
    Timer { id: resetTimer; interval: 8000; onTriggered: page.switching = "" }

    function cardFor(s) {
        if (s.kind === "windows")
            return { title: qsTr("Installa e conserva tutto"), badge: "",
                     subtitle: qsTr("Accanto a %1: resta com'è, Horizon OS usa una parte dello spazio libero.").arg(s.name),
                     features: [ qsTr("Niente di Windows viene cancellato"),
                                 qsTr("All'accensione scegli Windows o Horizon OS"),
                                 qsTr("Nella pagina dopo decidi quanto spazio dare a Horizon OS"),
                                 qsTr("%1 GB liberi su Windows · %2").arg(s.free).arg(s.diskModel || s.disk) ]
                               .concat(s.warn ? [ s.warn ] : []) }
        if (s.kind === "linux")
            return { title: qsTr("Installa e conserva tutto"), badge: "",
                     subtitle: qsTr("Horizon OS prende il posto di %1 e tiene i tuoi dati.").arg(s.name),
                     features: [ qsTr("Utenti: %1 (con le stesse password)").arg(s.users.join(", ")),
                                 qsTr("La cartella Home: documenti, foto, giochi, impostazioni"),
                                 qsTr("App Flatpak, reti Wi-Fi e nome del PC"),
                                 qsTr("%1 · %2").arg(s.device).arg(s.diskModel || s.disk) ] }
        return { title: s.name, badge: "", subtitle: "", features: [ s.device ] }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 40
        spacing: 24

        Column {
            Layout.alignment: Qt.AlignHCenter
            spacing: 6
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Dove installo Horizon OS?")
                color: "#ffffff"; font.pixelSize: 32; font.bold: true
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                horizontalAlignment: Text.AlignHCenter
                text: page.systems.length
                      ? qsTr("Ho trovato altri sistemi su questo PC. Puoi installare Horizon OS senza perdere i tuoi file.")
                      : qsTr("Non ho trovato altri sistemi su questo PC.")
                color: "#cbb7d6"; font.pixelSize: 15
            }
        }

        Flickable {
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: cardsRow.implicitHeight + 28
            clip: true
            Flow {
                id: cardsRow
                x: 24; y: 14
                width: parent.width - 48
                spacing: 26
                // centra le card
                leftPadding: Math.max(0, (width - (cards.count * (cardW + spacing) - spacing)) / 2)
                readonly property int perRow: Math.max(1, Math.min(cards.count, 4))
                readonly property real cardW: Math.min(380, (width - (perRow - 1) * spacing) / perRow)
                Repeater {
                    id: cards
                    model: [ { erase: true } ].concat(page.systems.length ? page.systems : [ { none: true } ])
                    delegate: ChoiceCard {
                        readonly property var info: modelData.erase
                            ? { title: qsTr("Cancella e installa"), badge: "",
                                subtitle: qsTr("Un disco intero solo per Horizon OS."),
                                features: [ qsTr("Tutto quello che c'è sul disco scelto viene cancellato"),
                                            qsTr("Nella pagina dopo scegli il disco"),
                                            qsTr("Per esperti: anche partizionamento manuale") ] }
                            : modelData.none
                            ? { title: qsTr("Installa e conserva tutto"), badge: "",
                                subtitle: qsTr("Serve un altro sistema già installato (Windows o Linux)."),
                                features: [ qsTr("Non ho trovato altri sistemi su questo PC") ] }
                            : page.cardFor(modelData)
                        width: cardsRow.cardW
                        height: Math.min(440, Math.max(360, page.height - 300))
                        order: index
                        choiceId: modelData.erase ? "erase" : (modelData.id || "none")
                        title: info.title
                        subtitle: info.subtitle + (modelData.problem ? "\n\n" + qsTr("Non disponibile: %1.").arg(modelData.problem) : "")
                        badge: info.badge
                        features: info.features
                        accent: modelData.kind === "windows" ? "#68b2f7" : "#cc4df0"
                        dimmed: !modelData.erase && (!!modelData.none || !modelData.ok)
                        selected: !!modelData.erase && config.packageChoice === "erase" && page.switching === ""
                        onPicked: function(id) {
                            if (modelData.erase) config.packageChoice = "erase"
                            else page.keep(modelData)
                        }
                    }
                }
            }
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Math.min(page.width - 80, 1100)
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            color: "#a993b6"; font.pixelSize: 13
            text: qsTr("Con \"Installa e conserva tutto\" i tuoi file restano dove sono, ma è sempre una buona idea " +
                       "farne prima una copia su una chiavetta o un disco esterno.")
        }
    }

    // Passaggio alla modalità "conserva tutto"
    Rectangle {
        anchors.fill: parent
        color: "#120818"
        opacity: page.switching !== "" ? 0.92 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        MouseArea { anchors.fill: parent }
        Column {
            anchors.centerIn: parent
            spacing: 18
            BusyIndicator { anchors.horizontalCenter: parent.horizontalCenter; running: page.switching !== "" }
            Text { text: page.switching; color: "#ffffff"; font.pixelSize: 20 }
        }
    }

    // Tastiera: 1 = cancella e installa, 2, 3… = i sistemi trovati
    focus: true
    Keys.onPressed: function(e) {
        var n = e.key - Qt.Key_1
        if (n === 0) config.packageChoice = "erase"
        else if (n > 0 && n <= page.systems.length && page.systems[n - 1].ok && page.switching === "") page.keep(page.systems[n - 1])
    }
}
