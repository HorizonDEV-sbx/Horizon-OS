// Indirizzo e ricerca. A riposo mostra solo il nome del sito, al centro; premendo si scrive e arrivano i suggerimenti.
import QtQuick
import org.horizon.browser

Item {
    id: b
    required property var win
    readonly property var page: win.page
    readonly property bool start: !page || page.start
    property bool editing: false
    property var hints: []
    property int pick: -1
    property bool site: false              // riquadro con sicurezza e permessi del sito
    property int again: 0
    height: 34
    function edit() { editing = true; input.text = start ? "" : page.url.toString(); input.forceActiveFocus(); input.selectAll(); hints = []; pick = -1 }
    function leave() { editing = false; if (page) { page.view && !page.start ? page.view.forceActiveFocus() : win.contentItem.forceActiveFocus() } }
    function send(text) { if (text.trim() === "") return; editing = false; win.go(Store.resolve(text)) }
    onEditingChanged: if (!editing) hints = []; else site = false

    Rectangle {
        anchors.fill: parent; radius: 10
        color: b.editing ? Theme.bg : m.containsMouse ? Theme.hover : Theme.card
        border.width: b.editing ? 2 : 1; border.color: b.editing ? Theme.accent : Theme.edge
    }
    MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; visible: !b.editing; cursorShape: Qt.IBeamCursor; onClicked: b.edit(); Accessible.role: Accessible.EditableText; Accessible.name: qsTr("Indirizzo") }
    Row {
        visible: !b.editing; anchors.centerIn: parent; spacing: 7
        Glyph { anchors.verticalCenter: parent.verticalCenter; size: 14; visible: b.start; color: Theme.sub; path: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14M16 16l5 5" }
        Txt { text: b.start ? qsTr("Cerca o scrivi un indirizzo") : Store.pretty(b.page.url); color: b.start ? Theme.sub : Theme.ink; font.pixelSize: 14; width: Math.min(implicitWidth, b.width - 140) }
    }
    Ico {
        visible: !b.editing && !b.start; x: 3; y: 3; width: 28; height: 28; on: b.site
        name: b.page && b.page.secure ? qsTr("Collegamento protetto") : qsTr("Collegamento non protetto")
        path: b.page && b.page.secure ? "M12 3l7 2.500v6c0 4.500-3 7.500-7 9.500c-4-2-7-5-7-9.500v-6ZM9 12l2.200 2.200L15 10" : "M12 3l9 16H3ZM12 9v5M12 16.500v.2"
        strong: b.page !== null && !b.page.secure
        onClicked: b.site = !b.site
    }
    Row {
        visible: !b.editing && !b.start; anchors { right: parent.right; rightMargin: 3 } y: 3
        Ico { width: 28; height: 28; readonly property bool kept: (Store.bookmarks, b.page !== null && Store.isBookmark(b.page.url)); strong: kept; name: kept ? qsTr("Togli dai preferiti") : qsTr("Aggiungi ai preferiti"); path: "M12 4l2.400 5.200l5.600.700l-4.200 3.800l1.200 5.600L12 16.500l-5 2.800l1.200-5.600L4 9.900l5.600-.700Z"; onClicked: b.win.star() }
        Ico { width: 28; height: 28; name: b.page && b.page.loading ? qsTr("Ferma") : qsTr("Ricarica"); path: b.page && b.page.loading ? "M7 7l10 10M17 7L7 17" : "M19 12a7 7 0 1 1-2-5M19 3.500v4h-4"; onClicked: b.page.loading ? b.page.view.stop() : b.page.view.reload() }
    }
    TextInput {
        id: input
        visible: b.editing; anchors { fill: parent; leftMargin: 14; rightMargin: 14 } verticalAlignment: TextInput.AlignVCenter; clip: true
        color: Theme.ink; font.family: Theme.font; font.pixelSize: 14; selectByMouse: true; selectionColor: Theme.accent; selectedTextColor: Theme.accentInk
        inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhUrlCharactersOnly
        onTextEdited: { b.hints = Store.suggest(text); b.pick = -1 }
        onActiveFocusChanged: if (!activeFocus && b.editing) b.editing = false
        Keys.onEscapePressed: b.leave()
        Keys.onDownPressed: b.pick = Math.min(b.hints.length, b.pick + 1)
        Keys.onUpPressed: b.pick = Math.max(-1, b.pick - 1)
        Keys.onReturnPressed: b.pick > 0 ? (b.editing = false, b.win.go(b.hints[b.pick - 1].url)) : b.send(text)
        Keys.onEnterPressed: b.send(text)
    }
    Rectangle {   // suggerimenti
        visible: b.editing && input.text.trim() !== "" && input.selectedText !== input.text
        y: parent.height + 6; width: parent.width; height: sug.height + 12; radius: 14; z: 40
        color: Theme.solid; border.width: 1; border.color: Theme.edge
        Column {
            id: sug
            x: 6; y: 6; width: parent.width - 12
            Repeater {
                model: [{ titolo: !Store.isSearch(input.text) ? qsTr("Vai a %1").arg(input.text.trim()) : qsTr("Cerca “%1” con %2").arg(input.text.trim()).arg(Store.engine), url: "" }].concat(b.hints)
                Press {
                    id: h
                    required property var modelData
                    required property int index
                    activeFocusOnTab: false
                    width: sug.width; height: 38; on: b.pick === index || index === 0 && b.pick < 0; name: modelData.titolo
                    // si sceglie alla pressione: al rilascio la casella ha già perso il fuoco
                    TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; onPressedChanged: if (pressed) h.index === 0 ? b.send(input.text) : (b.editing = false, b.win.go(h.modelData.url)) }
                    Glyph { visible: h.index === 0; x: 10; anchors.verticalCenter: parent.verticalCenter; size: 16; color: Theme.sub; path: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14M16 16l5 5" }
                    Fav { visible: h.index > 0; x: 10; anchors.verticalCenter: parent.verticalCenter; icon: h.modelData.icona || ""; url: h.modelData.url }
                    Txt { id: ht; x: 36; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, parent.width * .62 - 36); text: h.modelData.titolo; font.pixelSize: 13 }
                    Txt { anchors { left: ht.right; leftMargin: 10; verticalCenter: parent.verticalCenter; right: parent.right; rightMargin: 10 } text: h.index ? Store.pretty(h.modelData.url) : ""; font.pixelSize: 12; color: Theme.sub }
                }
            }
        }
    }
    Rectangle {   // il sito: sicurezza, blocchi, permessi dati
        id: info
        visible: b.site && !b.start && !b.editing
        y: parent.height + 6; width: Math.max(320, Math.min(380, parent.width)); height: ic.height + 28; radius: 14; z: 40
        color: Theme.solid; border.width: 1; border.color: Theme.edge
        readonly property var given: visible && b.page ? (b.again, b.win.profile.listPermissionsForOrigin(b.page.url).filter(p => /* 2 concesso, 3 negato */ p.state > 1)) : []
        Column {
            id: ic
            x: 14; y: 14; width: parent.width - 28; spacing: 10
            Txt { width: parent.width; text: b.start ? "" : Store.pretty(b.page.url); font.pixelSize: 16; font.weight: Font.Bold }
            Txt { width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; font.pixelSize: 13; text: b.page && b.page.secure ? qsTr("Il collegamento è protetto: solo tu e il sito potete leggere quello che scrivi.") : qsTr("Il collegamento non è protetto. Non scrivere password o dati personali.") }
            Txt { width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 13; text: !Store.guard ? qsTr("Il blocco di chi ti segue è spento.") : b.page && b.page.blocked ? b.page.blocked === 1 ? qsTr("Bloccato un tentativo di seguirti.") : qsTr("Bloccati %1 tentativi di seguirti.").arg(b.page.blocked) : qsTr("Nessuno sta cercando di seguirti qui.") }
            Repeater {
                model: info.given
                Item {
                    id: g
                    required property var modelData
                    width: ic.width; height: 32
                    Txt { width: parent.width - 90; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 13; text: (g.modelData.state === 2 ? qsTr("Può %1") : qsTr("Non può %1")).arg(b.win.verb(g.modelData.permissionType)) }
                    Push { anchors.right: parent.right; height: 28; name: qsTr("Annulla"); onClicked: { g.modelData.reset(); b.again++ } }
                }
            }
        }
    }
    Connections { target: b.win; function onPageChanged() { b.site = false } }
}
