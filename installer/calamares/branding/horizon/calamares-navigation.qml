/* Horizon OS — pulsanti di navigazione (in basso). Nascosti nella pagina di benvenuto,
   che ha il proprio pulsante "Inizia Ora". Scorciatoie: Alt+N avanti, Alt+B indietro. */
import io.calamares.ui 1.0
import io.calamares.core 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: nav
    height: 64
    color: "#160c1e"

    readonly property bool onWelcome: ViewManager.currentStepIndex === 0
    readonly property color accent: "#cc4df0"

    component Pill: Button {
        id: b
        property bool primary: false
        implicitHeight: 42
        implicitWidth: Math.max(140, contentItem.implicitWidth + 48)
        hoverEnabled: true
        contentItem: Text {
            text: b.text.replace("&", "")   // le etichette di Calamares contengono le scorciatoie "&"
            color: b.enabled ? "#ffffff" : "#7d6a88"
            font.pixelSize: 15
            font.bold: b.primary
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: height / 2
            color: b.primary ? (b.enabled ? (b.hovered ? "#d871f4" : nav.accent) : "#4a2f59")
                             : (b.hovered ? "#2c1a38" : "transparent")
            border.width: b.primary ? 0 : 1
            border.color: "#4a2f59"
            Behavior on color { ColorAnimation { duration: 180 } }
        }
        scale: b.down ? 0.96 : 1.0
        Behavior on scale { NumberAnimation { duration: 90 } }
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        spacing: 12
        opacity: nav.onWelcome ? 0 : 1
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 300 } }

        Pill {
            text: ViewManager.quitLabel
            enabled: ViewManager.quitEnabled
            visible: ViewManager.quitVisible
            onClicked: ViewManager.quit()
        }
        Item { Layout.fillWidth: true }
        Pill {
            text: ViewManager.backLabel
            enabled: ViewManager.backEnabled
            visible: ViewManager.backAndNextVisible
            onClicked: ViewManager.back()
        }
        Pill {
            primary: true
            text: ViewManager.nextLabel
            enabled: ViewManager.nextEnabled
            visible: ViewManager.backAndNextVisible
            onClicked: ViewManager.next()
        }
    }

    Shortcut { sequence: "Alt+N"; enabled: ViewManager.nextEnabled && ViewManager.backAndNextVisible; onActivated: ViewManager.next() }
    Shortcut { sequence: "Alt+B"; enabled: ViewManager.backEnabled && ViewManager.backAndNextVisible; onActivated: ViewManager.back() }
}
