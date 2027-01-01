import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCMUtils
import org.horizon.sky

KCMUtils.SimpleKCM {
    id: root
    property date now: new Date()
    readonly property real real: now.getHours() + now.getMinutes() / 60

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        // Come si vede il paesaggio con queste scelte
        Landscape {
            Layout.fillWidth: true; Layout.preferredHeight: 200
            tint: Conf.tint; seaHeight: 22
            hour: Conf.hour >= 0 ? Conf.hour : root.real
        }

        Kirigami.FormLayout {
            Layout.fillWidth: true

            RowLayout {
                Kirigami.FormData.label: "Animazioni:"
                Kirigami.FormData.labelAlignment: Qt.AlignTop
                spacing: Kirigami.Units.largeSpacing
                Repeater {
                    model: [
                        { id: "leggere", name: "Leggere", text: "Le finestre compaiono e basta. Per PC meno recenti e per la batteria" },
                        { id: "ricche", name: "Ricche", text: "Le finestre sorgono e tramontano. Va bene per quasi tutti" },
                        { id: "spettacolari", name: "Spettacolari", text: "Movimenti ampi e lenti, con una buona scheda video" }
                    ]
                    QQC2.AbstractButton {
                        id: option
                        required property var modelData
                        checkable: true; autoExclusive: true; checked: Conf.motion === modelData.id; text: modelData.name
                        Layout.alignment: Qt.AlignTop
                        onClicked: Conf.motion = modelData.id
                        contentItem: ColumnLayout {
                            Rectangle {
                                implicitWidth: 172; implicitHeight: 120; radius: 14; color: "transparent"
                                border.width: option.checked ? 3 : option.visualFocus || option.hovered ? 2 : 1
                                border.color: option.checked || option.visualFocus ? Kirigami.Theme.highlightColor : Kirigami.Theme.disabledTextColor
                                MotionPreview { anchors.fill: parent; anchors.margins: 5; radius: 9; level: option.modelData.id; tint: Conf.tint; corner: Kirigami.Theme.backgroundColor }
                            }
                            QQC2.Label { Layout.alignment: Qt.AlignHCenter; text: option.text; font.bold: option.checked }
                            QQC2.Label { Layout.preferredWidth: 172; text: option.modelData.text; font: Kirigami.Theme.smallFont; opacity: .75; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
                        }
                    }
                }
            }

            Item { Kirigami.FormData.isSection: true }

            RowLayout {
                Kirigami.FormData.label: "Colore:"
                spacing: Kirigami.Units.largeSpacing
                Repeater {
                    model: [ { id: "azzurro", name: "Azzurro", c: "#2fb4e4" }, { id: "viola", name: "Viola", c: "#cc4df0" }, { id: "grafite", name: "Grafite", c: "#aab2bb" } ]
                    QQC2.AbstractButton {
                        id: dot
                        required property var modelData
                        checkable: true; checked: Conf.tint === modelData.id; autoExclusive: true; text: modelData.name
                        onClicked: Conf.tint = modelData.id
                        contentItem: ColumnLayout {
                            Rectangle { Layout.alignment: Qt.AlignHCenter; implicitWidth: 36; implicitHeight: 36; radius: 18; color: dot.modelData.c; border.width: dot.checked ? 3 : dot.visualFocus ? 2 : 0; border.color: Kirigami.Theme.textColor }
                            QQC2.Label { Layout.alignment: Qt.AlignHCenter; text: dot.text; font.bold: dot.checked }
                        }
                    }
                }
            }

            Item { Kirigami.FormData.isSection: true }

            RowLayout {
                Kirigami.FormData.label: "Trasparenza:"
                enabled: Conf.motion !== "leggere"
                QQC2.Label { text: "Piena" }
                QQC2.Slider { id: glass; Accessible.name: "Trasparenza"; implicitWidth: Kirigami.Units.gridUnit * 14; from: 0; to: 1; stepSize: .05; value: Conf.transparency; onMoved: Conf.transparency = value }
                QQC2.Label { text: "Massima" }
            }
            QQC2.Label { visible: Conf.motion === "leggere"; text: "Con le animazioni leggere barra e pannelli restano pieni."; font: Kirigami.Theme.smallFont; opacity: .75 }

            Item { Kirigami.FormData.isSection: true }

            QQC2.CheckBox { id: follow; Kirigami.FormData.label: "Paesaggio:"; text: "Segue l'ora del giorno"; checked: Conf.hour < 0; onToggled: Conf.hour = checked ? -1 : Math.round(root.real * 4) / 4 }
            RowLayout {
                visible: !follow.checked
                QQC2.Slider { Accessible.name: "Ora del paesaggio"; implicitWidth: Kirigami.Units.gridUnit * 14; from: 0; to: 24; stepSize: .25; value: Math.max(0, Conf.hour); onMoved: Conf.hour = value }
                QQC2.Label { text: { const h = Math.max(0, Conf.hour); return Math.floor(h) + ":" + String(Math.round(h % 1 * 60)).padStart(2, "0") } }
            }
        }
    }
    Timer { interval: 60000; running: true; repeat: true; onTriggered: root.now = new Date() }
}
