/* Horizon OS — presentazione durante l'installazione (slideshowAPI 2).
   Calamares mostra sotto la propria barra di avanzamento. */
import QtQuick
import QtQuick.Layouts
import io.calamares.core 1.0
import io.calamares.ui 1.0

Item {
    id: show
    property bool active: false
    // Horizon Workstation (scelta nella pagina "Tipo di installazione"): testi e colori propri
    property bool workstation: false
    function onActivate() {
        try { workstation = Global.value("packagechooser_installtype") === "workstation" } catch (e) { workstation = false }
        active = true; idx = 0; slideAnim.restart()
    }
    function onLeave() { active = false }

    property int idx: 0
    readonly property string accent: workstation ? "#68b2f7" : "#cc4df0"
    readonly property var gamingSlides: [
        { t: qsTr("Benvenuto su Horizon OS"), s: qsTr("Un sistema leggero, pensato per giocare. Ancora qualche minuto e sarà pronto.") },
        { t: qsTr("Giochi Windows con Proton"), s: qsTr("Steam e Proton fanno girare migliaia di giochi Windows. GameMode e MangoHud sono già configurati.") },
        { t: qsTr("App Store"), s: qsTr("Installa nuovi programmi da APT e Flathub con un clic, dall'App Store di Horizon.") },
        { t: qsTr("Neo Diagnostics"), s: qsTr("Sui PC Neo, il sistema rileva e corregge da solo i problemi più comuni.") },
        { t: qsTr("Il telefono sul PC"), s: qsTr("KDE Connect e LocalSend: file, notifiche e appunti tra telefono e computer.") }
    ]
    readonly property var workstationSlides: [
        { t: qsTr("Benvenuto su Horizon Workstation"), s: qsTr("Un sistema leggero, pensato per lavoro e studio. Ancora qualche minuto e sarà pronto.") },
        { t: qsTr("Firefox"), s: qsTr("Il browser predefinito è Firefox, aggiornato direttamente da Mozilla. Driver grafici open source, stabili e già pronti.") },
        { t: qsTr("App Store"), s: qsTr("Installa programmi per ufficio, grafica e sviluppo da APT e Flathub con un clic, dall'App Store di Horizon.") },
        { t: qsTr("Aggiornamenti"), s: qsTr("Metti la ISO di aggiornamento nella cartella Aggiornamenti: il sistema la trova, la verifica e la installa.") },
        { t: qsTr("Il telefono sul PC"), s: qsTr("KDE Connect e LocalSend: file, notifiche e appunti tra telefono e computer.") }
    ]
    readonly property var slides: workstation ? workstationSlides : gamingSlides

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: show.workstation ? "#0b1626" : "#1b0b26" }
            GradientStop { position: 1.0; color: show.workstation ? "#060b12" : "#0d0612" }
        }
    }

    // Cerchi luminosi statici (niente animazioni continue: l'installazione non deve contendersi la CPU/GPU)
    Repeater {
        model: 3
        Rectangle {
            width: show.width * (0.25 + 0.1 * index); height: width; radius: width / 2
            color: show.accent; opacity: 0.10
            x: show.width * (0.15 + 0.3 * index) - width / 2; y: show.height * (0.15 + 0.1 * index)
        }
    }

    ColumnLayout {
        id: content
        anchors.centerIn: parent
        width: Math.min(parent.width * 0.7, 900)
        spacing: 18

        Image {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 110; Layout.preferredHeight: 110
            source: "file:/" + Branding.imagePath(Branding.ProductLogo).replace("logo.png", show.workstation ? "logo-workstation.png" : "logo.png")
            sourceSize.width: 220; sourceSize.height: 220
        }
        Text {
            id: title
            Layout.alignment: Qt.AlignHCenter
            text: show.slides[show.idx].t
            color: "#ffffff"; font.pixelSize: 34; font.bold: true
        }
        Text {
            id: sub
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: show.slides[show.idx].s
            color: show.workstation ? "#c6d5e4" : "#d9c6e4"; font.pixelSize: 18
        }
        Row {
            Layout.alignment: Qt.AlignHCenter
            spacing: 8
            Repeater {
                model: show.slides.length
                Rectangle {
                    width: index === show.idx ? 28 : 10; height: 10; radius: 5
                    color: index === show.idx ? show.accent : (show.workstation ? "#2f4459" : "#4a2f59")
                    Behavior on width { NumberAnimation { duration: 300 } }
                }
            }
        }
    }

    SequentialAnimation {
        id: slideAnim
        ParallelAnimation {
            NumberAnimation { target: content; property: "opacity"; from: 0; to: 1; duration: 600 }
            NumberAnimation { target: content; property: "anchors.verticalCenterOffset"; from: 30; to: 0; duration: 700; easing.type: Easing.OutCubic }
        }
    }

    Timer {
        interval: 7000; repeat: true; running: show.active
        onTriggered: { show.idx = (show.idx + 1) % show.slides.length; slideAnim.restart() }
    }
}
