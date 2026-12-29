/* Horizon OS — pulsanti di navigazione (in basso). Nascosti nella pagina di benvenuto,
   che ha il proprio pulsante "Inizia Ora". Scorciatoie: Alt+N avanti, Alt+B indietro. */
import io.calamares.ui 1.0
import io.calamares.core 1.0

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "start-page.js" as Start

Rectangle {
    id: nav
    height: 64
    color: c("#0c171e", "#0c131e")
    Behavior on color { ColorAnimation { duration: 350 } }

    // In "conserva tutto" e accanto a Windows la prima pagina non è il benvenuto: lì i pulsanti servono
    readonly property bool onWelcome: Start.welcome && ViewManager.currentStepIndex === 0
    // Horizon Workstation: dalla pagina dopo "Tipo di installazione" i pulsanti diventano blu.
    // Dipende da currentStepIndex così si rivaluta a ogni cambio di pagina.
    readonly property bool workstation: {
        var i = ViewManager.currentStepIndex
        try { return Global.value("packagechooser_installtype") === "workstation" } catch (e) { return false }
    }
    function c(purple, blue) { return workstation ? blue : purple }
    readonly property color accent: c("#1593bf", "#68b2f7")

    component Pill: Button {
        id: b
        property bool primary: false
        implicitHeight: 42
        implicitWidth: Math.max(140, contentItem.implicitWidth + 48)
        hoverEnabled: true
        contentItem: Text {
            text: b.text.replace("&", "")   // le etichette di Calamares contengono le scorciatoie "&"
            color: b.enabled ? "#ffffff" : nav.c("#6a7c88", "#6a7688")
            font.pixelSize: 15
            font.bold: b.primary
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: height / 2
            color: b.primary ? (b.enabled ? (b.hovered ? nav.c("#17aee5", "#8dc5fa") : nav.accent) : nav.c("#2f4859", "#2f4059"))
                             : (b.hovered ? nav.c("#1a2c38", "#1a2638") : "transparent")
            border.width: b.primary ? 0 : 1
            border.color: nav.c("#2f4859", "#2f4059")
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
