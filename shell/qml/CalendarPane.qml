import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.notificationmanager as Notif
import org.horizon.shell

Pane {
    id: p
    property real maxHeight: 700
    property int shift: 0                  // mesi rispetto a oggi
    readonly property date first: new Date(Theme.now.getFullYear(), Theme.now.getMonth() + shift, 1)
    readonly property int lead: (first.getDay() + 6) % 7
    readonly property int days: new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()
    width: 370; height: Math.min(maxHeight, 620)
    onShownChanged: if (shown) { shift = 0; history.lastRead = new Date() }
    Notif.Notifications {
        id: history
        showExpired: true; showDismissed: true; showJobs: true; limit: 30
        sortMode: Notif.Notifications.SortByDate; groupMode: Notif.Notifications.GroupDisabled
        urgencies: Notif.Notifications.CriticalUrgency | Notif.Notifications.NormalUrgency | Notif.Notifications.LowUrgency
    }
    Column {
        id: cal
        x: 16; y: 14; width: parent.width - 32; spacing: 8
        Item {
            width: parent.width; height: 34
            Txt { anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 19; font.weight: Font.Bold; text: { const s = p.first.toLocaleDateString(Qt.locale(), "MMMM yyyy"); return s.charAt(0).toUpperCase() + s.slice(1) } }
            Row {
                anchors.right: parent.right; spacing: 2
                Press { width: 34; height: 34; name: qsTr("Mese prima"); onClicked: p.shift--; Glyph { anchors.centerIn: parent; path: "M15 5l-7 7 7 7" } }
                Press { width: 34; height: 34; name: qsTr("Mese dopo"); onClicked: p.shift++; Glyph { anchors.centerIn: parent; path: "M9 5l7 7-7 7" } }
            }
        }
        Grid {
            columns: 7; width: parent.width
            Repeater { model: 7; Txt { required property int index; width: cal.width / 7; height: 24; horizontalAlignment: Text.AlignHCenter; color: Theme.sub; font.pixelSize: 12; text: Qt.locale().dayName((index + 1) % 7, Locale.ShortFormat) } }
            Repeater {
                model: p.lead + p.days
                Item {
                    id: day
                    required property int index
                    readonly property int n: index - p.lead + 1
                    readonly property bool today: p.shift === 0 && n === Theme.now.getDate()
                    width: cal.width / 7; height: 32
                    Rectangle { visible: day.today; width: 30; height: 30; radius: 15; anchors.centerIn: parent; color: Theme.sun }
                    Txt { visible: day.n > 0; anchors.centerIn: parent; text: day.n; font.weight: day.today ? Font.Bold : Font.Normal; color: day.today ? Theme.sunInk : Theme.ink }
                }
            }
        }
        Item {
            width: parent.width; height: 34
            Txt { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Notifiche"); font.weight: Font.Bold; font.pixelSize: 15 }
            Press { anchors.right: parent.right; visible: history.count > 0; width: cl.implicitWidth + 20; height: 30; name: cl.text
                onClicked: history.clear(Notif.Notifications.ClearExpired); Txt { id: cl; anchors.centerIn: parent; text: qsTr("Cancella tutte"); font.pixelSize: 13 } }
        }
    }
    ListView {
        id: list
        anchors { left: parent.left; right: parent.right; top: cal.bottom; bottom: parent.bottom; margins: 16; topMargin: 6 }
        clip: true; spacing: 8; model: history
        delegate: Note { width: list.width; onDismissed: history.close(history.index(index, 0)) }
        remove: Transition { NumberAnimation { properties: "x"; to: 400; duration: Theme.ms } }
        displaced: Transition { NumberAnimation { property: "x"; to: 0; duration: Theme.ms } NumberAnimation { properties: "y"; duration: Theme.ms; easing.type: Easing.OutCubic } }
        Txt { visible: list.count === 0; width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; text: qsTr("Nessuna notifica. Quando arrivano, le ritrovi qui.") }
    }
}
