import QtQuick
import QtWebEngine
import org.horizon.browser

QtObject {
    id: app
    required property var firstUrls
    required property string firstMode
    required property string dataDir
    property var windows: []
    property bool quitting: false
    readonly property ListModel downloads: ListModel { dynamicRoles: true }

    // I dati dei siti stanno accanto a cronologia e preferiti; le finestre private non scrivono nulla
    readonly property WebEngineProfilePrototype proto: WebEngineProfilePrototype {
        storageName: "horizon"
        persistentStoragePath: app.dataDir + "/siti"
        cachePath: app.dataDir + "/temporanei"
        persistentCookiesPolicy: WebEngineProfile.AllowPersistentCookies
        persistentPermissionsPolicy: WebEngineProfile.StoreOnDisk
        httpCacheType: WebEngineProfile.DiskHttpCache
        httpCacheMaximumSize: 300 * 1024 * 1024
    }
    property WebEngineProfile profile: null
    readonly property Component secret: Component { WebEngineProfilePrototype { } }     // senza nome: tutto resta in memoria
    property var secretProto: null
    property WebEngineProfile secretProfile: null
    readonly property Component wins: Component { Win { } }
    readonly property Binding guarded: Binding { target: Guard; property: "enabled"; value: Store.guard }

    function ready(p) {
        Setup.prepare(p);
        p.downloadRequested.connect(dl => {
            dl.downloadDirectory = Store.downloadDir();
            dl.downloadFileName = Store.freeName(dl.suggestedFileName || dl.downloadFileName);
            dl.accept();
            downloads.insert(0, { file: dl });
            dl.stateChanged.connect(() => {
                if (dl.state === WebEngineDownloadRequest.DownloadCompleted && !windows.some(w => w.active)) Store.notify(qsTr("Scaricamento finito"), dl.downloadFileName);
            });
            const w = windows.find(w => w.active) || windows[0];
            if (w) w.sideTab = "scaricati";
        });
        p.presentNotification.connect(n => { n.show(); Store.notify(n.title, n.message) });
        return p;
    }
    function open(urls, priv) {
        if (priv && !secretProfile) { secretProto = secret.createObject(app); secretProfile = ready(secretProto.instance()) }
        const w = wins.createObject(null, { app: app, priv: priv, profile: priv ? secretProfile : profile });
        windows = windows.concat([w]);
        for (const u of urls.length ? urls : [""]) w.newTab(u, true);
        w.select(urls.length ? w.tabs.count - 1 : 0);
        w.show();
        return w;
    }
    // Chiamata anche quando un'altra app apre un collegamento
    function openUrls(urls, mode) {
        const w = mode === "" ? windows.find(w => w.active && !w.priv) || windows.find(w => !w.priv) : null;
        if (!w) { open(urls, mode === "private"); return }
        for (const u of urls) w.page && w.page.start ? w.page.go(u) : w.newTab(u);
        if (w.visibility === Window.Minimized) w.showNormal();
        w.raise(); w.requestActivate();
    }
    readonly property Timer saver: Timer { interval: 1500; onTriggered: app.save() }
    function save() { Store.saveSession(windows.filter(w => !w.priv).reduce((l, w) => l.concat(w.urls()), [])) }
    function gone(w) {
        const left = windows.filter(x => x !== w);
        // Se ne resta aperta un'altra si ricordano solo le sue schede; l'ultima si ricorda com'era
        if (left.some(x => !x.priv) || w.priv) { windows = left; if (!w.priv) save() } else { save(); windows = left }
        saver.stop();
        w.destroy();
        if (!left.some(x => x.priv) && secretProfile) { secretProfile = null; secretProto.destroy(2000); secretProto = null }
        if (!left.length) Qt.quit();
    }
    Component.onCompleted: {
        profile = ready(proto.instance());
        const old = Store.restore && firstMode === "" ? Store.session() : [];
        open(old.concat(firstUrls), firstMode === "private");
    }
}
