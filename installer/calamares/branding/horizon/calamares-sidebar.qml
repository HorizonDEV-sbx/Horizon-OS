/* Horizon OS — barra dei passaggi (in alto), con indicatore animato del passo corrente */
import io.calamares.ui 1.0
import io.calamares.core 1.0

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: bar
    height: 64
    color: Branding.styleString(Branding.SidebarBackground)

    readonly property color accent: Branding.styleString(Branding.SidebarBackgroundCurrent)

    Image {
        id: logo
        anchors.left: parent.left
        anchors.leftMargin: 20
        anchors.verticalCenter: parent.verticalCenter
        width: 34; height: 34
        source: "file:/" + Branding.imagePath(Branding.ProductLogo)
        sourceSize.width: 68; sourceSize.height: 68
    }
    Text {
        id: product
        anchors.left: logo.right
        anchors.leftMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        text: Branding.string(Branding.ProductName)
        color: "#ffffff"
        font.pixelSize: 18
        font.bold: true
    }

    Row {
        id: steps
        anchors.centerIn: parent
        spacing: 6

        Repeater {
            id: rep
            model: ViewManager
            delegate: Item {
                id: step
                readonly property bool current: index === ViewManager.currentStepIndex
                readonly property bool done: index < ViewManager.currentStepIndex
                width: label.implicitWidth + 36
                height: 36

                Rectangle {
                    anchors.fill: parent
                    radius: height / 2
                    color: step.current ? bar.accent : (step.done ? "#3a2448" : "transparent")
                    border.width: step.current ? 0 : 1
                    border.color: "#3a2448"
                    scale: step.current ? 1.0 : 0.94
                    Behavior on color { ColorAnimation { duration: 350 } }
                    Behavior on scale { NumberAnimation { duration: 350; easing.type: Easing.OutBack } }
                }
                Text {
                    id: label
                    anchors.centerIn: parent
                    text: (step.done ? "✓ " : "") + display
                    color: step.current ? Branding.styleString(Branding.SidebarTextCurrent)
                                        : Branding.styleString(Branding.SidebarText)
                    font.pixelSize: 13
                    font.bold: step.current
                    Behavior on color { ColorAnimation { duration: 350 } }
                }
            }
        }
    }

    // Barra di avanzamento complessivo sotto i passaggi
    Rectangle {
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        height: 3
        color: bar.accent
        width: rep.count > 1 ? parent.width * ViewManager.currentStepIndex / (rep.count - 1) : 0
        Behavior on width { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
    }
}
