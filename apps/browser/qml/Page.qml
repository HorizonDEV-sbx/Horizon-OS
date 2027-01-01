// Una scheda: la pagina web, oppure la pagina iniziale finché non si va da qualche parte
import QtQuick
import QtWebEngine
import org.horizon.browser

Item {
    id: p
    required property var win
    property url wanted                     // indirizzo da aprire quando la scheda si guarda per la prima volta
    property var view: null
    readonly property url url: view && view.url.toString() !== "" ? view.url : wanted
    readonly property bool start: url.toString() === "" || url.toString() === "about:blank" && !popup
    property bool popup: false              // aperta da un sito: niente pagina iniziale
    readonly property string title: view && view.title && !start ? view.title : start ? qsTr("Nuova scheda") : Store.titleOf(url) || Store.pretty(url)
    readonly property string icon: start ? "" : view && view.icon.toString() || Store.iconOf(url)
    readonly property bool loading: view !== null && view.loading
    readonly property bool secure: url.toString().startsWith("https:") && !badCert
    property bool badCert: false
    property var ask: null                  // richiesta in sospeso: { text, yes, no }
    property var cert: null
    property var dialog: null               // domanda scritta dalla pagina (alert, confirm, prompt)
    property bool crashed: false
    property int blocked: 0
    property string hovered
    anchors.fill: parent
    visible: win.page === p

    function make() {
        if (!view) view = engine.createObject(p, { profile: win.profile });
        return view;
    }
    function go(u) { crashed = false; cert = null; badCert = false; wanted = u; make().url = u; if (visible) view.forceActiveFocus() }
    function wake() { if (!view && wanted.toString() !== "") go(wanted); if (view && !start) view.forceActiveFocus() }
    function answer(ok) { const a = ask; ask = null; if (a) ok ? a.yes() : a.no() }
    onVisibleChanged: if (visible) wake()

    Connections { target: Guard; function onBlockedChanged(host) { if (host === new URL(p.url.toString() || "about:blank").hostname) p.blocked = Guard.blocked(p.url) } }

    Component {
        id: engine
        WebEngineView {
            id: v
            anchors.fill: parent
            visible: !p.start && !p.cert && !p.crashed
            backgroundColor: "white"
            settings.pluginsEnabled: true
            settings.pdfViewerEnabled: true
            settings.fullScreenSupportEnabled: true
            settings.screenCaptureEnabled: true
            settings.scrollAnimatorEnabled: !Theme.calm
            settings.focusOnNavigationEnabled: false
            onLoadingChanged: info => {
                if (info.status === WebEngineView.LoadStartedStatus) { p.crashed = false; p.ask = null; p.blocked = 0 }
                if (info.status === WebEngineView.LoadSucceededStatus) remember.restart();
            }
            onUrlChanged: { p.wanted = url; p.win.changed() }
            onTitleChanged: if (!loading) remember.restart()
            // La cronologia aspetta un attimo: molte pagine cambiano titolo mentre si aprono
            Timer { id: remember; interval: 900; onTriggered: if (!p.win.priv) Store.visit(v.url, v.title || Store.pretty(v.url), v.icon.toString()) }
            onLinkHovered: u => p.hovered = u.toString()
            onNewWindowRequested: request => {
                if (!request.userInitiated) { p.ask = { text: qsTr("%1 vuole aprire un'altra pagina: %2").arg(Store.pretty(p.url)).arg(Store.pretty(request.requestedUrl)), yes: (u => () => p.win.newTab(u))(request.requestedUrl), no: () => {} }; return }
                const t = p.win.newTab("", request.destination === WebEngineNewWindowRequest.InNewBackgroundTab, true);
                request.openIn(t.make());
            }
            onWindowCloseRequested: p.win.closePage(p)
            onFullScreenRequested: request => { p.win.setFull(request.toggleOn); request.accept() }
            onContextMenuRequested: request => {
                request.accepted = true;
                p.win.context(request, p);
            }
            onPermissionRequested: perm => {
                const T = WebEnginePermission.PermissionType;
                if (perm.permissionType === T.MouseLock) { perm.grant(); return }
                p.ask = { text: qsTr("%1 chiede di %2").arg(Store.pretty(perm.origin)).arg(p.win.verb(perm.permissionType)), yes: () => perm.grant(), no: () => perm.deny() };
            }
            onJavaScriptDialogRequested: request => { request.accepted = true; p.dialog = request }
            onDesktopMediaRequested: request => request.selectScreen(request.screensModel.index(0, 0))
            onCertificateError: error => {
                if (!error.isMainFrame) { error.rejectCertificate(); return }
                error.defer(); p.cert = error;
            }
            onRenderProcessTerminated: (status, code) => { if (status !== WebEngineView.NormalTerminationStatus) p.crashed = true }
            onPrintRequested: p.win.savePdf()
            onPdfPrintingFinished: (path, ok) => p.win.toast(ok ? qsTr("PDF salvato in Scaricati") : qsTr("Non è stato possibile salvare il PDF"), ok ? path : "")
            onFindTextFinished: r => p.win.found(r.numberOfMatches, r.activeMatch)
        }
    }

    Loader { anchors.fill: parent; active: p.start; sourceComponent: Start { win: p.win } }

    // Il certificato del sito non va bene, o la pagina si è chiusa da sola
    Rectangle {
        anchors.fill: parent; visible: p.cert !== null || p.crashed; z: 1; color: Theme.bg
        Column {
            anchors.centerIn: parent; width: Math.min(520, parent.width - 48); spacing: 14
            Glyph { size: 52; color: p.cert ? "#ff8a7a" : Theme.sun; path: p.cert ? "M12 3l9 16H3ZM12 9v5M12 16.500v.2" : "M4 5h16v14H4ZM9 10v.5M15 10v.5M9 15.500c2-1.500 4-1.500 6 0" }
            Txt { width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 24; font.weight: Font.Bold; text: p.cert ? qsTr("Questo sito potrebbe non essere quello vero") : qsTr("La pagina si è bloccata") }
            Txt {
                width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; lineHeight: 1.3
                text: p.cert ? qsTr("Non si riesce a verificare l'identità di %1. Qualcuno potrebbe leggere quello che scrivi, comprese le password.\n\n%2").arg(Store.pretty(p.cert.url)).arg(p.cert.description)
                             : qsTr("Le altre schede funzionano ancora. Prova a ricaricarla.")
            }
            Row {
                spacing: 10
                Push { main: true; name: p.cert ? qsTr("Torna indietro") : qsTr("Ricarica"); onClicked: { if (p.cert) { p.cert.rejectCertificate(); p.cert = null; if (p.view.canGoBack) p.view.goBack(); else { p.wanted = ""; p.view.url = "about:blank" } } else { p.crashed = false; p.view.reload() } } }
                Push { visible: p.cert !== null && p.cert.overridable; name: qsTr("Apri lo stesso"); onClicked: { p.badCert = true; p.cert.acceptCertificate(); p.cert = null } }
            }
        }
    }

    Rectangle {
        id: dlg
        anchors.fill: parent; visible: p.dialog !== null; z: 3; color: Qt.rgba(0, 0, 0, .45)
        readonly property int kind: p.dialog ? p.dialog.type : 0
        onVisibleChanged: if (visible) { answer.text = p.dialog.defaultText; kind === JavaScriptDialogRequest.DialogTypePrompt ? answer.forceActiveFocus() : ok.forceActiveFocus() }
        function end(yes) { const d = p.dialog; p.dialog = null; yes ? d.dialogAccept(answer.text) : d.dialogReject(); if (p.view) p.view.forceActiveFocus() }
        MouseArea { anchors.fill: parent; onWheel: e => e.accepted = true }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter; y: Math.min(90, parent.height * .12)
            width: Math.min(420, parent.width - 32); height: dc.height + 36; radius: 18; color: Theme.solid; border.width: 1; border.color: Theme.edge
            Column {
                id: dc
                x: 20; y: 18; width: parent.width - 40; spacing: 14
                Txt { width: parent.width; font.weight: Font.Bold; text: dlg.kind === JavaScriptDialogRequest.DialogTypeBeforeUnload ? qsTr("Vuoi lasciare questa pagina?") : p.dialog ? qsTr("%1 dice:").arg(Store.pretty(p.dialog.securityOrigin)) : "" }
                Txt { width: parent.width; wrapMode: Text.Wrap; maximumLineCount: 14; color: Theme.sub; text: dlg.kind === JavaScriptDialogRequest.DialogTypeBeforeUnload ? qsTr("Quello che hai scritto potrebbe andare perso.") : p.dialog ? p.dialog.message : "" }
                Field { id: answer; visible: dlg.kind === JavaScriptDialogRequest.DialogTypePrompt; width: parent.width; height: 36; Keys.onReturnPressed: dlg.end(true) }
                Row {
                    anchors.right: parent.right; spacing: 8
                    Push { visible: dlg.kind !== JavaScriptDialogRequest.DialogTypeAlert; name: dlg.kind === JavaScriptDialogRequest.DialogTypeBeforeUnload ? qsTr("Resta") : qsTr("Annulla"); onClicked: dlg.end(false) }
                    Push { id: ok; main: true; name: dlg.kind === JavaScriptDialogRequest.DialogTypeBeforeUnload ? qsTr("Lascia") : qsTr("Va bene"); onClicked: dlg.end(true) }
                }
            }
        }
    }

    // Domanda di un sito
    Rectangle {
        visible: p.ask !== null; z: 2
        anchors { top: parent.top; topMargin: 10; horizontalCenter: parent.horizontalCenter }
        width: Math.min(parent.width - 24, 640); height: q.height + 24; radius: 14
        color: Theme.solid; border.width: 1; border.color: Theme.edge
        Txt { id: q; x: 16; y: 12; width: parent.width - buttons.width - 44; height: Math.max(implicitHeight, 34); verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; maximumLineCount: 3; text: p.ask ? p.ask.text : "" }
        Row {
            id: buttons
            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 8
            Push { name: qsTr("Blocca"); onClicked: p.answer(false) }
            Push { name: qsTr("Consenti"); onClicked: p.answer(true) }
        }
    }
    Rectangle {   // indirizzo del collegamento sotto il puntatore
        visible: p.hovered !== "" && !p.start; z: 2
        anchors { left: parent.left; bottom: parent.bottom; margins: 6 }
        width: Math.min(link.implicitWidth + 18, parent.width * .7); height: 24; radius: 7; color: Theme.solid
        Txt { id: link; x: 9; width: parent.width - 18; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; text: p.hovered }
    }
}
