// La finestra: una barra sola, come in macOS: pulsanti colorati, frecce, indirizzo al centro. Le schede stanno sotto quando sono più di una.
import QtQuick
import QtQuick.Window
import QtWebEngine
import org.horizon.browser

Window {
    id: w
    required property var app
    required property bool priv
    required property WebEngineProfile profile
    readonly property ListModel tabs: ListModel { dynamicRoles: true }
    property int current: -1
    property var page: null
    property var closedUrls: []
    property bool full: false                  // un video o un sito a tutto schermo
    property bool wasMax: false
    property alias sideTab: side.tab
    readonly property bool flat: visibility === Window.Maximized || visibility === Window.FullScreen
    readonly property real corner: flat ? 0 : 14
    readonly property real barHeight: full ? 0 : 50 + (tabs.count > 1 ? 36 : 0)
    width: Math.min(1180, screen.desktopAvailableWidth * .86); height: Math.min(780, screen.desktopAvailableHeight * .88)
    minimumWidth: 480; minimumHeight: 360
    flags: Qt.Window | Qt.FramelessWindowHint
    color: "transparent"
    title: (page ? page.title : "") + " - Horizon Browser" + (priv ? qsTr(" (privata)") : "")

    function blur() { Store.blur(w, Theme.glass && !full ? Qt.rect(0, 0, width, barHeight) : Qt.rect(0, 0, 0, 0), corner) }
    onWidthChanged: blur()
    onBarHeightChanged: blur()
    onCornerChanged: blur()
    readonly property bool isGlass: Theme.glass
    onIsGlassChanged: blur()
    Component.onCompleted: blur()
    onClosing: app.gone(w)

    // ---------- schede ----------
    Component { id: pages; Page { } }
    function newTab(u, back, popup) {
        const p = pages.createObject(holder, { win: w, wanted: u || "", popup: popup === true });
        const at = back || current < 0 ? tabs.count : current + 1;
        tabs.insert(at, { page: p });
        if (!back) { select(at); if (!u && !popup) focusBar() }
        changed();
        return p;
    }
    function select(i) { if (i < 0 || i >= tabs.count) return; current = i; page = tabs.get(i).page; side.tab = ""; bar.editing = false; finder.visible = false; page.wake() }
    function indexOf(p) { for (let i = 0; i < tabs.count; i++) if (tabs.get(i).page === p) return i; return -1 }
    function closePage(p) {
        const i = indexOf(p);
        if (i < 0) return;
        if (!p.start) closedUrls.push(p.url.toString());
        if (tabs.count === 1) { close(); return }
        const next = i === current ? (i === tabs.count - 1 ? i - 1 : i) : i < current ? current - 1 : current;
        page = null; tabs.remove(i); select(next); p.destroy(50); changed();
    }
    function moveTab(a, b) { if (a === b || b < 0 || b >= tabs.count) return; tabs.move(a, b, 1); current = indexOf(page); changed() }
    function urls() { const l = []; for (let i = 0; i < tabs.count; i++) { const p = tabs.get(i).page; if (!p.start) l.push(p.url.toString()) } return l }
    function changed() { if (!priv) app.saver.restart() }
    function go(u) { side.tab = ""; page.go(u) }
    function focusBar() { bar.edit() }
    function setFull(on) { if (on === full) return; if (on) { wasMax = visibility === Window.Maximized; full = true; showFullScreen() } else { full = false; wasMax ? showMaximized() : showNormal() } }
    function zoom(d) { const v = page.view; if (!v) return; v.zoomFactor = d === 0 ? 1 : Math.max(.3, Math.min(4, Math.round((v.zoomFactor + d) * 10) / 10)); toast(qsTr("Ingrandimento %1%").arg(Math.round(v.zoomFactor * 100)), "") }
    function savePdf() { if (page.view && !page.start) page.view.printToPdf(Store.downloadDir() + "/" + Store.freeName((page.title.replace(/[\/\\:*?"<>|]/g, " ").trim().slice(0, 80) || "pagina") + ".pdf")) }
    function toast(text, path) { note.path = path; note.text = text; note.opacity = 1; noteTimer.restart() }
    function found(n, i) { finder.count = n; finder.at = i }
    function star() { if (!page.start) Store.toggleBookmark(page.url, page.title, page.icon) }
    function verb(t) {
        const T = WebEnginePermission.PermissionType;
        return ({ [T.MediaAudioCapture]: qsTr("usare il microfono"), [T.MediaVideoCapture]: qsTr("usare la videocamera"), [T.MediaAudioVideoCapture]: qsTr("usare videocamera e microfono"),
            [T.DesktopVideoCapture]: qsTr("vedere il tuo schermo"), [T.DesktopAudioVideoCapture]: qsTr("vedere il tuo schermo e sentire l'audio"), [T.Notifications]: qsTr("mandarti notifiche"),
            [T.Geolocation]: qsTr("sapere dove ti trovi"), [T.ClipboardReadWrite]: qsTr("leggere gli appunti"), [T.LocalFontsAccess]: qsTr("vedere i caratteri installati") })[t] || qsTr("usare una funzione del PC");
    }
    function context(r, p) {
        const v = p.view, l = [], link = r.linkUrl.toString(), media = r.mediaUrl.toString(), sel = r.selectedText.trim(), A = WebEngineView;
        if (link) l.push({ name: qsTr("Apri in una nuova scheda"), run: () => newTab(link, true) }, { name: qsTr("Apri in una finestra privata"), run: () => app.open([link], true) }, { name: qsTr("Copia indirizzo"), run: () => Store.copy(link) }, { name: qsTr("Scarica file collegato"), run: () => v.triggerWebAction(A.DownloadLinkToDisk) }, null);
        if (media && r.mediaType === ContextMenuRequest.MediaTypeImage) l.push({ name: qsTr("Apri immagine in una nuova scheda"), run: () => newTab(media, true) }, { name: qsTr("Salva immagine"), run: () => v.triggerWebAction(A.DownloadImageToDisk) }, { name: qsTr("Copia immagine"), run: () => v.triggerWebAction(A.CopyImageToClipboard) }, null);
        if (r.isContentEditable) l.push({ name: qsTr("Annulla"), keys: "Ctrl+Z", run: () => v.triggerWebAction(A.Undo) }, { name: qsTr("Taglia"), keys: "Ctrl+X", off: !sel, run: () => v.triggerWebAction(A.Cut) }, { name: qsTr("Copia"), keys: "Ctrl+C", off: !sel, run: () => v.triggerWebAction(A.Copy) }, { name: qsTr("Incolla"), keys: "Ctrl+V", run: () => v.triggerWebAction(A.Paste) }, { name: qsTr("Seleziona tutto"), keys: "Ctrl+A", run: () => v.triggerWebAction(A.SelectAll) }, null);
        else if (sel) l.push({ name: qsTr("Copia"), keys: "Ctrl+C", run: () => v.triggerWebAction(A.Copy) }, { name: qsTr("Cerca “%1”").arg(sel.length > 22 ? sel.slice(0, 22) + "…" : sel), run: () => newTab(Store.resolve(sel + " ")) }, null);
        l.push({ name: qsTr("Indietro"), keys: "Alt+Sinistra", off: !v.canGoBack, run: () => v.goBack() }, { name: qsTr("Avanti"), keys: "Alt+Destra", off: !v.canGoForward, run: () => v.goForward() }, { name: qsTr("Ricarica"), keys: "Ctrl+R", run: () => v.reload() }, null,
            { name: qsTr("Salva come PDF"), keys: "Ctrl+P", run: savePdf }, { name: qsTr("Ispeziona"), run: () => { const t = newTab("", false, true); t.make().inspectedView = v; v.triggerWebAction(A.InspectElement) } });
        menu.open(l, r.position.x, r.position.y + barHeight);
    }
    function mainMenu() {
        menu.open([{ name: qsTr("Nuova scheda"), keys: "Ctrl+T", run: () => newTab("") }, { name: qsTr("Nuova finestra"), keys: "Ctrl+N", run: () => app.open([], false) }, { name: qsTr("Nuova finestra privata"), keys: "Ctrl+Maiusc+N", run: () => app.open([], true) },
            { name: qsTr("Riapri scheda chiusa"), keys: "Ctrl+Maiusc+T", off: !closedUrls.length, run: reopen }, null,
            { name: qsTr("Preferiti"), keys: "Ctrl+B", run: () => side.tab = "preferiti" }, { name: qsTr("Cronologia"), keys: "Ctrl+H", run: () => side.tab = "cronologia" }, { name: qsTr("Scaricati"), keys: "Ctrl+J", run: () => side.tab = "scaricati" }, null,
            { name: qsTr("Trova nella pagina"), keys: "Ctrl+F", off: page.start, run: () => finder.show() }, { name: qsTr("Ingrandisci"), keys: "Ctrl++", off: page.start, run: () => zoom(.1) }, { name: qsTr("Rimpicciolisci"), keys: "Ctrl+-", off: page.start, run: () => zoom(-.1) }, { name: qsTr("Salva come PDF"), keys: "Ctrl+P", off: page.start, run: savePdf }, null,
            { name: qsTr("Opzioni"), run: () => side.tab = "impostazioni" }], width - 290, 46);
    }
    function reopen() { const u = closedUrls.pop(); if (u) newTab(u) }

    Shortcut { sequences: ["Ctrl+T"]; onActivated: w.newTab("") }
    Shortcut { sequences: ["Ctrl+W", "Ctrl+F4"]; onActivated: w.closePage(w.page) }
    Shortcut { sequence: "Ctrl+Shift+T"; onActivated: w.reopen() }
    Shortcut { sequence: "Ctrl+N"; onActivated: w.app.open([], false) }
    Shortcut { sequence: "Ctrl+Shift+N"; onActivated: w.app.open([], true) }
    Shortcut { sequences: ["Ctrl+L", "Alt+D", "F6"]; onActivated: w.focusBar() }
    Shortcut { sequences: ["Ctrl+R", "F5"]; onActivated: w.page.view && w.page.view.reload() }
    Shortcut { sequences: ["Ctrl+Shift+R", "Ctrl+F5"]; onActivated: w.page.view && w.page.view.reloadAndBypassCache() }
    Shortcut { sequence: "Ctrl+F"; onActivated: if (!w.page.start) finder.show() }
    Shortcut { sequence: "Ctrl+D"; onActivated: w.star() }
    Shortcut { sequence: "Ctrl+B"; onActivated: side.tab = side.tab === "preferiti" ? "" : "preferiti" }
    Shortcut { sequence: "Ctrl+H"; onActivated: side.tab = side.tab === "cronologia" ? "" : "cronologia" }
    Shortcut { sequence: "Ctrl+J"; onActivated: side.tab = side.tab === "scaricati" ? "" : "scaricati" }
    Shortcut { sequence: "Ctrl+P"; onActivated: w.savePdf() }
    Shortcut { sequences: ["Ctrl++", "Ctrl+="]; onActivated: w.zoom(.1) }
    Shortcut { sequence: "Ctrl+-"; onActivated: w.zoom(-.1) }
    Shortcut { sequence: "Ctrl+0"; onActivated: w.zoom(0) }
    Shortcut { sequence: "Alt+Left"; onActivated: w.page.view && w.page.view.goBack() }
    Shortcut { sequence: "Alt+Right"; onActivated: w.page.view && w.page.view.goForward() }
    Shortcut { sequences: ["Ctrl+Tab", "Ctrl+PgDown"]; onActivated: w.select((w.current + 1) % w.tabs.count) }
    Shortcut { sequences: ["Ctrl+Shift+Tab", "Ctrl+PgUp"]; onActivated: w.select((w.current + w.tabs.count - 1) % w.tabs.count) }
    Instantiator { model: 9; Shortcut { required property int index; sequence: "Ctrl+" + (index + 1); onActivated: w.select(index === 8 ? w.tabs.count - 1 : index) } }
    Shortcut { sequence: "F11"; onActivated: w.full && w.page.view && w.page.view.isFullScreen ? w.page.view.fullScreenCancelled() : w.setFull(!w.full) }
    Shortcut { sequence: "Escape"; enabled: w.full || side.shown || finder.visible || w.page !== null && w.page.loading; onActivated: { if (w.full) { if (w.page.view) w.page.view.fullScreenCancelled(); w.setFull(false) } else if (finder.visible) finder.hide(); else if (side.shown) side.tab = ""; else w.page.view.stop() } }

    // ---------- barra ----------
    Rectangle {
        id: chrome
        width: parent.width; height: w.barHeight; visible: !w.full; z: 20
        topLeftRadius: w.corner; topRightRadius: w.corner
        color: Theme.bar(w.priv)
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton; onPressed: { bar.editing = false; w.startSystemMove() } onDoubleClicked: w.visibility === Window.Maximized ? w.showNormal() : w.showMaximized() }
        HoverHandler { id: lightsHover; parent: lights }
        Row {
            id: lights
            x: 18; y: 18; spacing: 8
            Repeater {
                model: [{ c: "#ff6a5f", name: qsTr("Chiudi"), p: "M8 8l8 8M16 8l-8 8" }, { c: "#ffc145", name: qsTr("Riduci"), p: "M7 12h10" }, { c: "#3fcf6a", name: qsTr("Ingrandisci"), p: "M12 7v10M7 12h10" }]
                Rectangle {
                    id: light
                    required property var modelData
                    required property int index
                    width: 14; height: 14; radius: 7; color: w.active || lightsHover.hovered ? modelData.c : Theme.edge
                    Glyph { visible: lightsHover.hovered; anchors.centerIn: parent; size: 12; color: "#8a000000"; path: light.modelData.p }
                    MouseArea { anchors.fill: parent; anchors.margins: -3; onClicked: light.press() }
                    function press() { index === 0 ? w.close() : index === 1 ? w.showMinimized() : w.visibility === Window.Maximized ? w.showNormal() : w.showMaximized() }
                    Accessible.role: Accessible.Button; Accessible.name: modelData.name; Accessible.onPressAction: press()
                }
            }
        }
        Row {
            id: left
            x: 92; y: 9; spacing: 2
            Ico { name: qsTr("Indietro"); path: "M14.500 5.500L8 12l6.500 6.500"; enabled: w.page !== null && w.page.view !== null && w.page.view.canGoBack; onClicked: w.page.view.goBack() }
            Ico { name: qsTr("Avanti"); path: "M9.500 5.500L16 12l-6.500 6.500"; enabled: w.page !== null && w.page.view !== null && w.page.view.canGoForward; onClicked: w.page.view.goForward() }
            Txt { visible: w.priv && w.width > 760; anchors.verticalCenter: parent.verticalCenter; leftPadding: 8; text: qsTr("Privata"); font.pixelSize: 12; font.weight: Font.Bold; color: "#e6b8ff" }
        }
        Bar {
            id: bar
            win: w; z: 5
            readonly property real side: Math.max(left.x + left.width, w.width - right.x) + 14
            width: Math.min(620, w.width - side * 2 > 260 ? w.width - side * 2 : w.width - left.x - left.width - (w.width - right.x) - 28)
            x: w.width - side * 2 > 260 ? (w.width - width) / 2 : left.x + left.width + 14
            y: 8
        }
        Row {
            id: right
            anchors { right: parent.right; rightMargin: 10 } y: 9; spacing: 2
            Ico { id: dlb; visible: w.app.downloads.count > 0; name: qsTr("Scaricati"); path: "M12 4v11M7.500 11l4.500 4.500L16.500 11M5 20h14"; on: side.tab === "scaricati"; onClicked: side.tab = side.tab === "scaricati" ? "" : "scaricati" }
            Ico { name: qsTr("Preferiti e cronologia"); path: "M4 5h16v14H4ZM14 5v14"; on: side.shown && side.tab !== "scaricati"; onClicked: side.tab = side.shown ? "" : "preferiti" }
            Ico { name: qsTr("Nuova scheda"); path: "M12 5v14M5 12h14"; onClicked: w.newTab("") }
            Ico { name: qsTr("Menu"); path: "M5 7h14M5 12h14M5 17h14"; on: menu.shown; onClicked: w.mainMenu() }
        }
        ListView {
            id: strip
            visible: w.tabs.count > 1
            x: 10; y: 50; width: parent.width - 20; height: 30
            orientation: ListView.Horizontal; spacing: 4; clip: true; interactive: contentWidth > width
            boundsBehavior: Flickable.StopAtBounds
            model: w.tabs; currentIndex: w.current
            highlightFollowsCurrentItem: true; highlightMoveDuration: Theme.ms
            readonly property real each: Math.max(120, (width - spacing * (count - 1)) / Math.max(1, count))
            move: Transition { NumberAnimation { property: "x"; duration: Theme.ms; easing.type: Easing.OutCubic } }
            moveDisplaced: Transition { NumberAnimation { property: "x"; duration: Theme.ms; easing.type: Easing.OutCubic } }
            removeDisplaced: Transition { NumberAnimation { property: "x"; duration: Theme.ms; easing.type: Easing.OutCubic } }
            delegate: Rectangle {
                id: tab
                required property var page
                required property int index
                readonly property bool mine: w.current === index
                width: strip.each; height: 30; radius: 9
                color: mine ? Theme.hover : tm.containsMouse ? Theme.card : "transparent"
                border.width: mine ? 1 : 0; border.color: Theme.edge
                MouseArea {
                    id: tm
                    anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.MiddleButton; preventStealing: true
                    onPressed: e => { if (e.button === Qt.LeftButton) w.select(tab.index) }
                    onClicked: e => { if (e.button === Qt.MiddleButton) w.closePage(tab.page) }
                    onPositionChanged: e => { if (!pressed) return; const at = strip.indexAt(mapToItem(strip.contentItem, e.x, 0).x, 10); if (at >= 0 && at !== tab.index) w.moveTab(tab.index, at) }
                }
                Row {
                    anchors.centerIn: parent; spacing: 7
                    Fav { visible: tab.page && !tab.page.start; icon: tab.page ? tab.page.icon : ""; url: tab.page ? tab.page.url.toString() : ""; opacity: tab.page && tab.page.loading ? .5 : 1 }
                    Txt { text: tab.page ? tab.page.title : ""; font.pixelSize: 12; width: Math.min(implicitWidth, tab.width - 84); font.weight: tab.mine ? Font.DemiBold : Font.Normal; anchors.verticalCenter: parent.verticalCenter }
                }
                Ico { visible: tab.page && tab.page.view !== null && (tab.page.view.recentlyAudible || tab.page.view.audioMuted); x: 4; y: 3; width: 24; height: 24; name: qsTr("Audio"); path: tab.page && tab.page.view && tab.page.view.audioMuted ? "M4 9.500v5h3.500L12 18.500v-13L7.500 9.500ZM16 9.500l5 5M21 9.500l-5 5" : "M4 9.500v5h3.500L12 18.500v-13L7.500 9.500ZM15.500 9a4.500 4.500 0 0 1 0 6M18 6.500a8 8 0 0 1 0 11"; onClicked: tab.page.view.audioMuted = !tab.page.view.audioMuted }
                Ico { visible: tm.containsMouse || hovered; anchors { right: parent.right; rightMargin: 3 } y: 3; width: 24; height: 24; name: qsTr("Chiudi scheda"); path: "M8 8l8 8M16 8l-8 8"; onClicked: w.closePage(tab.page) }
            }
        }
        Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: Theme.edge }
        Rectangle {   // avanzamento: una linea di luce, come l'orizzonte
            anchors { left: parent.left; bottom: parent.bottom } height: 2; color: Theme.sun
            visible: w.page !== null && w.page.loading
            width: w.page && w.page.view ? parent.width * Math.max(.08, w.page.view.loadProgress / 100) : 0
            Behavior on width { NumberAnimation { duration: 200 } }
        }
    }

    Rectangle { anchors.fill: holder; color: Theme.bg }
    Item { id: holder; y: w.barHeight; width: parent.width; height: parent.height - y }
    Side { id: side; win: w; y: w.barHeight; height: parent.height - y; z: 15 }
    MouseArea { z: 14; visible: side.shown; anchors.fill: holder; anchors.rightMargin: side.width; onPressed: side.tab = "" }

    // ---------- trova nella pagina ----------
    Rectangle {
        id: finder
        property int count: 0
        property int at: 0
        function show() { visible = true; what.forceActiveFocus(); what.selectAll(); run(0) }
        function hide() { visible = false; if (w.page.view) { w.page.view.findText(""); w.page.view.forceActiveFocus() } }
        function run(f) { if (w.page.view) w.page.view.findText(what.text, f) }
        visible: false; z: 18
        anchors { right: parent.right; rightMargin: 16 } y: w.barHeight + 10
        width: 380; height: 48; radius: 14; color: Theme.solid; border.width: 1; border.color: Theme.edge
        Field { id: what; x: 8; y: 7; width: 200; height: 34; placeholderText: qsTr("Trova nella pagina"); onTextChanged: finder.run(0); Keys.onReturnPressed: e => finder.run(e.modifiers & Qt.ShiftModifier ? WebEngineView.FindBackward : 0); Keys.onEscapePressed: finder.hide() }
        Txt { x: 214; width: 58; height: parent.height; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 12; color: Theme.sub; text: what.text === "" ? "" : finder.count ? finder.at + "/" + finder.count : qsTr("Nessuno") }
        Row { x: 274; y: 8; Ico { name: qsTr("Precedente"); path: "M6 15l6-6l6 6"; onClicked: finder.run(WebEngineView.FindBackward) } Ico { name: qsTr("Successivo"); path: "M6 9l6 6l6-6"; onClicked: finder.run(0) } Ico { name: qsTr("Chiudi"); path: "M7 7l10 10M17 7L7 17"; onClicked: finder.hide() } }
    }
    Menu_ { id: menu }
    Rectangle {
        id: note
        property alias text: noteText.text
        property string path
        anchors { bottom: parent.bottom; bottomMargin: 20; horizontalCenter: parent.horizontalCenter }
        width: noteRow.width + 32; height: 42; radius: 21; z: 50; color: Theme.solid; border.width: 1; border.color: Theme.edge
        opacity: 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.ms } }
        Timer { id: noteTimer; interval: note.path ? 6000 : 1600; onTriggered: note.opacity = 0 }
        Row { id: noteRow; anchors.centerIn: parent; spacing: 12; Txt { id: noteText; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 13 } Push { visible: note.path !== ""; height: 28; name: qsTr("Apri"); onClicked: Store.open(note.path) } }
    }
    Rectangle { anchors.fill: parent; z: 70; visible: !w.flat; color: "transparent"; topLeftRadius: w.corner; topRightRadius: w.corner; border.width: 1; border.color: Qt.rgba(1, 1, 1, .2) }

    // ---------- bordi per ridimensionare ----------
    Repeater {
        model: w.flat ? [] : [Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge, Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge, Qt.RightEdge | Qt.BottomEdge]
        MouseArea {
            required property int modelData
            readonly property bool l: modelData & Qt.LeftEdge
            readonly property bool r: modelData & Qt.RightEdge
            readonly property bool t: modelData & Qt.TopEdge
            readonly property bool b: modelData & Qt.BottomEdge
            readonly property bool angle: (l || r) && (t || b)
            z: 80; width: angle ? 12 : l || r ? 5 : w.width; height: angle ? 12 : t || b ? 5 : w.height
            x: r ? w.width - width : 0; y: b ? w.height - height : 0
            cursorShape: angle ? (l === t ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor) : l || r ? Qt.SizeHorCursor : Qt.SizeVerCursor
            onPressed: w.startSystemResize(modelData)
        }
    }
}
