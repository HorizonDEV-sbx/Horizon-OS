// Pannello laterale: preferiti, cronologia, file scaricati, impostazioni
import QtQuick
import QtQuick.Controls.Basic as C
import QtWebEngine
import org.horizon.browser

Rectangle {
    id: d
    required property var win
    property string tab                    // vuoto: chiuso
    property string last: "preferiti"
    onTabChanged: if (tab !== "") { last = tab; find.text = "" }
    readonly property bool shown: tab !== ""
    width: Math.min(360, win.width - 60)
    x: shown ? win.width - width : win.width
    visible: x < win.width
    Behavior on x { NumberAnimation { duration: Theme.ms; easing.type: Easing.OutCubic } }
    color: Theme.bg
    Rectangle { width: 1; height: parent.height; color: Theme.edge }
    MouseArea { anchors.fill: parent; onWheel: e => e.accepted = true }
    Row {
        id: heads
        x: 12; y: 12; spacing: 4
        Repeater {
            model: [{ id: "preferiti", name: qsTr("Preferiti") }, { id: "cronologia", name: qsTr("Cronologia") }, { id: "scaricati", name: qsTr("Scaricati") }, { id: "impostazioni", name: qsTr("Opzioni") }]
            Press { required property var modelData; name: modelData.name; on: d.last === modelData.id; width: (d.width - 36) / 4; height: 32; onClicked: d.tab = modelData.id; Txt { anchors.centerIn: parent; text: parent.name; font.pixelSize: 12; font.weight: parent.on ? Font.Bold : Font.Normal } }
        }
    }
    Field { id: find; visible: d.last === "cronologia"; x: 12; y: 54; width: parent.width - 24; height: 34; placeholderText: qsTr("Cerca nella cronologia"); Keys.onEscapePressed: d.tab = "" }

    ListView {
        id: list
        visible: d.last === "preferiti" || d.last === "cronologia"
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; margins: 12; topMargin: d.last === "cronologia" ? 98 : 56 }
        clip: true; spacing: 2
        C.ScrollBar.vertical: C.ScrollBar {}
        property int again: 0
        Connections { target: Store; function onHistoryChanged() { list.again++ } }
        model: !d.shown && !visible ? [] : d.last === "preferiti" ? Store.bookmarks : d.last === "cronologia" ? (again, Store.history(find.text)) : []
        delegate: Column {
            id: row
            required property var modelData
            required property int index
            width: list.width
            readonly property string day: modelData.giorno || ""
            Txt { visible: row.day !== "" && (row.index === 0 || list.model[row.index - 1].giorno !== row.day); height: visible ? 30 : 0; verticalAlignment: Text.AlignVCenter; text: row.day; font.pixelSize: 12; font.weight: Font.Bold; color: Theme.sub; x: 6 }
            Press {
                width: parent.width; height: 46; name: row.modelData.titolo
                onClicked: d.win.go(row.modelData.url)
                Fav { x: 10; anchors.verticalCenter: parent.verticalCenter; size: 20; icon: row.modelData.icona || ""; url: row.modelData.url }
                Txt { x: 40; y: 5; width: parent.width - 76; text: row.modelData.titolo; font.pixelSize: 13 }
                Txt { x: 40; y: 24; width: parent.width - 76; text: Store.pretty(row.modelData.url); font.pixelSize: 11; color: Theme.sub }
                Ico { anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } width: 28; height: 28; name: qsTr("Togli"); path: "M7 7l10 10M17 7L7 17"; onClicked: d.last === "preferiti" ? Store.toggleBookmark(row.modelData.url, "", "") : Store.forget(row.modelData.url) }
            }
        }
        Txt { visible: list.count === 0; width: parent.width; y: 12; wrapMode: Text.Wrap; color: Theme.sub; text: d.last === "preferiti" ? qsTr("Premi la stella nella barra dell'indirizzo per salvare qui una pagina.") : qsTr("Nessuna pagina.") }
    }
    ListView {
        id: files
        visible: d.last === "scaricati"
        anchors { fill: parent; margins: 12; topMargin: 56 }
        clip: true; spacing: 6
        model: d.win.app.downloads
        delegate: Rectangle {
            id: f
            required property var file
            required property int index
            readonly property bool busy: file.state === WebEngineDownloadRequest.DownloadInProgress || file.state === WebEngineDownloadRequest.DownloadRequested
            readonly property bool done: file.state === WebEngineDownloadRequest.DownloadCompleted
            readonly property string where: file.downloadDirectory + "/" + file.downloadFileName
            width: files.width; height: 84; radius: 12; color: Theme.card
            function mb(b) { return b < 1e6 ? Math.ceil(b / 1e3) + " kB" : (b / 1e6).toLocaleString(Qt.locale(), "f", 1) + " MB" }
            Txt { x: 12; y: 8; width: parent.width - 52; text: f.file.downloadFileName; font.pixelSize: 13; font.weight: Font.DemiBold; elide: Text.ElideMiddle }
            Txt { x: 12; y: 28; width: parent.width - 24; font.pixelSize: 12; color: Theme.sub; text: f.busy ? (f.file.totalBytes > 0 ? qsTr("%1 di %2").arg(f.mb(f.file.receivedBytes)).arg(f.mb(f.file.totalBytes)) : f.mb(f.file.receivedBytes)) : f.done ? f.mb(f.file.receivedBytes) : f.file.state === WebEngineDownloadRequest.DownloadCancelled ? qsTr("Annullato") : qsTr("Non riuscito: %1").arg(f.file.interruptReasonString) }
            Rectangle { visible: f.busy; x: 12; y: 56; width: parent.width - 24; height: 6; radius: 3; color: Theme.edge; Rectangle { height: 6; radius: 3; color: Theme.sun; width: f.file.totalBytes > 0 ? parent.width * f.file.receivedBytes / f.file.totalBytes : 0 } }
            Row { visible: f.done; x: 12; y: 50; spacing: 6; Push { height: 26; name: qsTr("Apri"); onClicked: Store.open(f.where) } Push { height: 26; name: qsTr("Mostra nella cartella"); onClicked: Store.showInFolder(f.where) } }
            Ico { anchors { right: parent.right; rightMargin: 6 } y: 4; width: 28; height: 28; name: f.busy ? qsTr("Annulla") : qsTr("Togli dall'elenco"); path: "M7 7l10 10M17 7L7 17"; onClicked: f.busy ? f.file.cancel() : d.win.app.downloads.remove(f.index) }
        }
        Txt { visible: files.count === 0; width: parent.width; y: 12; wrapMode: Text.Wrap; color: Theme.sub; text: qsTr("I file che scarichi finiscono nella cartella Scaricati e compaiono qui.") }
    }
    Flickable {
        visible: d.last === "impostazioni"
        anchors { fill: parent; margins: 12; topMargin: 56 }
        clip: true; contentHeight: opts.height
        Column {
            id: opts
            width: parent.width; spacing: 8
            Txt { text: qsTr("Motore di ricerca"); font.weight: Font.Bold; font.pixelSize: 13 }
            Flow {
                width: parent.width; spacing: 6
                Repeater { model: Store.engines; Push { required property string modelData; name: modelData; main: Store.engine === modelData; onClicked: Store.engine = modelData } }
            }
            Item { width: 1; height: 6 }
            Switch_ { name: qsTr("Blocca chi ti segue"); note: qsTr("Ferma pubblicità e statistiche che seguono le persone da un sito all'altro"); on: Store.guard; onClicked: Store.guard = !Store.guard }
            Switch_ { name: qsTr("Riapri le schede all'avvio"); note: qsTr("Riparti da dove avevi lasciato"); on: Store.restore; onClicked: Store.restore = !Store.restore }
            Switch_ { name: qsTr("Browser predefinito"); note: on ? qsTr("I collegamenti delle altre app si aprono qui") : qsTr("Apri qui i collegamenti delle altre app"); on: Store.isDefault; onClicked: if (!on) Store.makeDefault() }
            Item { width: 1; height: 6 }
            Txt { text: qsTr("Cancella"); font.weight: Font.Bold; font.pixelSize: 13 }
            // Due tocchi per le cose che non si recuperano
            Repeater {
                model: [{ name: qsTr("Cancella la cronologia"), run: () => Store.clearHistory() }, { name: qsTr("Esci da tutti i siti"), run: () => Setup.clearSites(d.win.app.profile) }]
                Push { id: wipe; required property var modelData; property bool sure: false; width: opts.width; name: sure ? qsTr("Premi ancora per confermare") : modelData.name; onClicked: { if (sure) { modelData.run(); d.win.toast(qsTr("Fatto"), "") } sure = !sure } Timer { interval: 4000; running: wipe.sure; onTriggered: wipe.sure = false } }
            }
            Txt { width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; font.pixelSize: 12; topPadding: 10; text: qsTr("Horizon Browser 1.2, basato su Chromium. Cronologia e preferiti restano solo su questo PC.") }
        }
    }
}
