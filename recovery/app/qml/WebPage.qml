// Pagina ufficiale di Microsoft: la persona sceglie edizione e lingua, noi prendiamo l'indirizzo del download
import QtQuick
import QtWebEngine

WebEngineView {
    id: view
    property string start
    signal picked(string url, string name)
    url: start
    profile: WebEngineProfile { offTheRecord: true; httpAcceptLanguage: "it-IT,it" }
    onNewWindowRequested: function(r) { view.url = r.requestedUrl }
    Connections {
        target: view.profile
        function onDownloadRequested(d) { var u = d.url.toString(), n = d.downloadFileName; d.cancel(); view.picked(u, n) }
    }
}
