import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 1280; height: 820
    minimumWidth: 900; minimumHeight: 600
    visible: true
    title: "App Store"
    color: Theme.bg

    property var cat: JSON.parse(store.catalog)
    property var inst: JSON.parse(store.installed)
    property var jobs: JSON.parse(store.busyJobs)
    property var upd: JSON.parse(store.updates)
    property var prog: ({})
    property var results: []
    property var mgr: JSON.parse(store.managers)
    property var deb: null          // file .deb aperto

    // Navigazione: discover | category | search | installed | updates | detail | managers | deb
    property string page: "discover"
    property string category: ""
    property var current: null
    property string backPage: "discover"

    function appsIn(c) { return cat.apps.filter(function(a) { return a.category === c }) }
    function byId(id) { for (var i = 0; i < cat.apps.length; i++) if (cat.apps[i].id === id) return cat.apps[i]; return null }
    function catName(c) { for (var i = 0; i < cat.categories.length; i++) if (cat.categories[i].id === c) return cat.categories[i].name; return "" }
    function isInst(a) { return inst[a.id] === true }
    function isBusy(a) { return jobs.indexOf(a.id) >= 0 }
    function openDetail(a) { backPage = page === "detail" ? backPage : page; current = a; page = "detail" }
    function go(p, c) { page = p; category = c || ""; current = null }
    function get(a) { store.install(a.id, a.source, a.pkg || "") }

    Connections {
        target: store
        function onProgress(id, pct, msg) { var p = Object.assign({}, win.prog); p[id] = pct; win.prog = p }
        function onFinished(id, ok, msg) {
            var p = Object.assign({}, win.prog); delete p[id]; win.prog = p
            var a = win.byId(id)
            var label = a ? a.name : id === "__update__" ? "Aggiornamento" : id === "__deb__" ? (win.deb ? win.deb.name : "Pacchetto")
                      : id.indexOf("__mgr__") === 0 ? "Gestore di pacchetti" : id.indexOf(":") > 0 ? id.split(":")[1] : id
            toast.show(ok ? label + ": completato" : "Operazione non riuscita: " + msg)
            if (id === "__deb__" && win.deb) store.loadDeb(win.deb.path)
            if (ok && id.indexOf(":") > 0 && win.page === "search") store.search(searchField.text)
        }
        function onSearchResults(js) { win.results = JSON.parse(js) }
        function onDebLoaded(js) { win.deb = JSON.parse(js); win.page = "deb" }
    }
    Component.onCompleted: if (store.startDeb !== "") store.loadDeb(store.startDeb)

    FileDialog {
        id: debDialog
        title: "Scegli un pacchetto .deb"
        nameFilters: ["Pacchetti Debian (*.deb)"]
        onAccepted: store.loadDeb(selectedFile.toString())
    }
    function origin(a) {
        if (!a) return ""
        if (a.origin) return a.origin
        return a.source === "apt" ? "Repository Ubuntu (APT)" : a.source === "flatpak" ? "Flathub (Flatpak)" : a.source
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ---------------- Barra laterale ----------------
        Rectangle {
            Layout.preferredWidth: 236; Layout.fillHeight: true
            color: Theme.bgAlt
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 6
                RowLayout {
                    spacing: 10; Layout.bottomMargin: 10
                    Rectangle { width: 34; height: 34; radius: 10; color: Theme.accent
                        Text { anchors.centerIn: parent; text: "A"; color: "#fff"; font.pixelSize: 18; font.bold: true } }
                    Text { text: "App Store"; color: Theme.text; font.pixelSize: 20; font.bold: true }
                }
                HSearchField {
                    id: searchField
                    Layout.fillWidth: true
                    placeholderText: "Cerca app"
                    onTextEdited: searchTimer.restart()
                    onAccepted: { searchTimer.stop(); win.page = "search"; store.search(text) }
                    Timer { id: searchTimer; interval: 450; onTriggered: { win.page = searchField.text.length > 1 ? "search" : "discover"; store.search(searchField.text) } }
                }
                Item { height: 8 }
                component NavItem: Rectangle {
                    property string label; property string target; property string tcat: ""; property int badge: 0
                    readonly property bool active: win.page === target && (tcat === "" || win.category === tcat)
                    Layout.fillWidth: true; height: 36; radius: 10
                    color: active ? Theme.accentSoft : (ma.containsMouse ? Theme.card : "transparent")
                    Behavior on color { ColorAnimation { duration: 120 } }
                    Text { anchors.verticalCenter: parent.verticalCenter; x: 12; text: parent.label; color: parent.active ? Theme.accent : Theme.text; font.pixelSize: 14; font.bold: parent.active }
                    Rectangle { visible: parent.badge > 0; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                        radius: 9; height: 18; width: Math.max(18, bt.implicitWidth + 10); color: Theme.accent
                        Text { id: bt; anchors.centerIn: parent; text: parent.parent.badge; color: "#fff"; font.pixelSize: 11; font.bold: true } }
                    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.go(parent.target, parent.tcat) }
                }
                NavItem { label: "Scopri"; target: "discover" }
                Text { text: "CATEGORIE"; color: Theme.dim; font.pixelSize: 11; font.bold: true; Layout.topMargin: 10; Layout.leftMargin: 12 }
                Repeater {
                    model: win.cat.categories
                    delegate: NavItem { label: modelData.name; target: "category"; tcat: modelData.id }
                }
                Item { Layout.fillHeight: true }
                NavItem { label: "Gestori di pacchetti"; target: "managers" }
                Rectangle {
                    Layout.fillWidth: true; height: 36; radius: 10
                    color: debMa.containsMouse ? Theme.card : "transparent"
                    Text { anchors.verticalCenter: parent.verticalCenter; x: 12; text: "Installa un file .deb…"; color: Theme.text; font.pixelSize: 14 }
                    MouseArea { id: debMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: debDialog.open() }
                }
                NavItem { label: "Installate"; target: "installed" }
                NavItem { label: "Aggiornamenti"; target: "updates"; badge: win.upd.apt + win.upd.flatpak }
            }
        }

        // ---------------- Contenuto ----------------
        Item {
            Layout.fillWidth: true; Layout.fillHeight: true

            // ===== Scopri =====
            Flickable {
                anchors.fill: parent; visible: win.page === "discover"
                contentHeight: disc.implicitHeight + 48; clip: true
                ScrollBar.vertical: ScrollBar {}
                ColumnLayout {
                    id: disc
                    x: 32; y: 28; width: parent.width - 64; spacing: 28
                    Text { text: "Scopri"; color: Theme.text; font.pixelSize: 34; font.bold: true }

                    // Banner in evidenza (scorre da solo)
                    Item {
                        id: hero
                        Layout.fillWidth: true; Layout.preferredHeight: 260
                        property int idx: 0
                        property var app: win.byId(win.cat.featured[idx])
                        Timer { interval: 6000; running: win.page === "discover"; repeat: true; onTriggered: { heroFade.restart() } }
                        SequentialAnimation {
                            id: heroFade
                            NumberAnimation { target: heroCard; property: "opacity"; to: 0; duration: 250 }
                            ScriptAction { script: hero.idx = (hero.idx + 1) % win.cat.featured.length }
                            NumberAnimation { target: heroCard; property: "opacity"; to: 1; duration: 350 }
                        }
                        Rectangle {
                            id: heroCard
                            anchors.fill: parent; radius: 26
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: hero.app ? Qt.lighter(hero.app.color, 1.6) : Theme.card }
                                GradientStop { position: 1; color: "#133850" }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: if (hero.app) win.openDetail(hero.app) }
                            RowLayout {
                                anchors.fill: parent; anchors.margins: 36; spacing: 28
                                AppIcon { app: hero.app; size: 140 }
                                ColumnLayout {
                                    spacing: 8; Layout.fillWidth: true
                                    Text { text: "IN EVIDENZA"; color: Qt.rgba(1.000, 1.000, 1.000, 0.7); font.pixelSize: 12; font.bold: true }
                                    Text { text: hero.app ? hero.app.name : ""; color: "#fff"; font.pixelSize: 36; font.bold: true }
                                    Text { text: hero.app ? hero.app.summary : ""; color: Qt.rgba(1.000, 1.000, 1.000, 0.85); font.pixelSize: 17; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                    GetButton {
                                        Layout.topMargin: 8
                                        app: hero.app; installed: hero.app ? win.isInst(hero.app) : false
                                        busy: hero.app ? win.isBusy(hero.app) : false; progress: hero.app ? (win.prog[hero.app.id] || 0) : 0
                                        onGetClicked: win.get(hero.app); onOpenClicked: store.launch(hero.app.id, hero.app.source, hero.app.pkg || "")
                                    }
                                }
                            }
                        }
                        Row {
                            anchors.bottom: parent.bottom; anchors.bottomMargin: 14; anchors.horizontalCenter: parent.horizontalCenter; spacing: 8
                            Repeater { model: win.cat.featured.length
                                Rectangle { width: index === hero.idx ? 22 : 8; height: 8; radius: 4; color: index === hero.idx ? "#fff" : Qt.rgba(1.000, 1.000, 1.000, 0.35)
                                    Behavior on width { NumberAnimation { duration: 250 } } } }
                        }
                    }

                    // Una sezione per categoria
                    Repeater {
                        model: win.cat.categories
                        delegate: ColumnLayout {
                            Layout.fillWidth: true; spacing: 12
                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: modelData.name; color: Theme.text; font.pixelSize: 22; font.bold: true }
                                Item { Layout.fillWidth: true }
                                Text { text: "Vedi tutto ›"; color: Theme.accent; font.pixelSize: 14
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: win.go("category", modelData.id) } }
                            }
                            GridLayout {
                                Layout.fillWidth: true; columns: Math.max(1, Math.floor(disc.width / 380)); columnSpacing: 14; rowSpacing: 14
                                Repeater {
                                    model: win.appsIn(modelData.id).slice(0, Math.max(1, Math.floor(disc.width / 380)) * 2)
                                    delegate: AppTile {
                                        Layout.fillWidth: true; order: index
                                        app: modelData; installed: win.isInst(modelData); busy: win.isBusy(modelData); progress: win.prog[modelData.id] || 0
                                        onClicked: win.openDetail(modelData); onGetClicked: win.get(modelData)
                                        onOpenClicked: store.launch(modelData.id, modelData.source, modelData.pkg || "")
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // ===== Elenco (categoria / ricerca / installate) =====
            Flickable {
                id: listFlick
                anchors.fill: parent
                visible: win.page === "category" || win.page === "search" || win.page === "installed"
                contentHeight: listCol.implicitHeight + 48; clip: true
                ScrollBar.vertical: ScrollBar {}
                property var items: win.page === "category" ? win.appsIn(win.category)
                                  : win.page === "search" ? win.results
                                  : win.cat.apps.filter(function(a) { return win.isInst(a) })
                ColumnLayout {
                    id: listCol
                    x: 32; y: 28; width: parent.width - 64; spacing: 18
                    Text {
                        text: win.page === "category" ? win.catName(win.category) : win.page === "search" ? "Risultati per “" + searchField.text + "”" : "Installate"
                        color: Theme.text; font.pixelSize: 32; font.bold: true
                    }
                    Text {
                        visible: listFlick.items.length === 0
                        text: win.page === "search" ? "Nessun risultato (la ricerca su Flathub richiede Internet)" : "Nessuna app"
                        color: Theme.dim; font.pixelSize: 15
                    }
                    GridLayout {
                        Layout.fillWidth: true; columns: Math.max(1, Math.floor(listCol.width / 380)); columnSpacing: 14; rowSpacing: 14
                        Repeater {
                            model: listFlick.items
                            delegate: AppTile {
                                Layout.fillWidth: true; order: Math.min(index, 12)
                                app: modelData; installed: win.isInst(modelData); busy: win.isBusy(modelData); progress: win.prog[modelData.id] || 0
                                onClicked: win.openDetail(modelData); onGetClicked: win.get(modelData)
                                onOpenClicked: store.launch(modelData.id, modelData.source, modelData.pkg || "")
                            }
                        }
                    }
                }
            }

            // ===== Aggiornamenti =====
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 32; visible: win.page === "updates"; spacing: 18
                Text { text: "Aggiornamenti"; color: Theme.text; font.pixelSize: 32; font.bold: true }
                HCard {
                    Layout.fillWidth: true; Layout.preferredHeight: 130
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 24; spacing: 20
                        ColumnLayout {
                            spacing: 6
                            Text { color: Theme.text; font.pixelSize: 20; font.bold: true
                                text: (win.upd.apt + win.upd.flatpak) === 0 ? "Il sistema è aggiornato" : (win.upd.apt + win.upd.flatpak) + " aggiornamenti disponibili" }
                            Text { color: Theme.sub; font.pixelSize: 14; text: "Sistema e programmi (APT): " + win.upd.apt + "   ·   App Flatpak: " + win.upd.flatpak }
                        }
                        Item { Layout.fillWidth: true }
                        HButton { text: "Controlla"; primary: false; onClicked: store.refreshUpdates() }
                        GetButton {
                            visible: win.jobs.indexOf("__update__") >= 0
                            busy: true; progress: win.prog["__update__"] || 0
                        }
                        HButton {
                            visible: win.jobs.indexOf("__update__") < 0
                            text: "Aggiorna tutto"; enabled: (win.upd.apt + win.upd.flatpak) > 0; onClicked: store.updateAll()
                        }
                    }
                }
                Item { Layout.fillHeight: true }
            }

            // ===== Dettaglio =====
            Flickable {
                anchors.fill: parent; visible: win.page === "detail" && win.current
                contentHeight: det.implicitHeight + 48; clip: true
                ColumnLayout {
                    id: det
                    x: 40; y: 24; width: parent.width - 80; spacing: 22
                    property var a: win.current
                    Text { text: "‹ Indietro"; color: Theme.accent; font.pixelSize: 15
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: win.page = win.backPage } }
                    RowLayout {
                        spacing: 28
                        AppIcon { app: det.a; size: 150 }
                        ColumnLayout {
                            spacing: 8; Layout.fillWidth: true
                            Text { text: det.a ? det.a.name : ""; color: Theme.text; font.pixelSize: 36; font.bold: true }
                            Text { text: det.a ? det.a.summary : ""; color: Theme.sub; font.pixelSize: 17; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            RowLayout {
                                spacing: 10; Layout.topMargin: 10
                                GetButton {
                                    implicitWidth: 140; implicitHeight: 40
                                    app: det.a; installed: det.a ? win.isInst(det.a) : false
                                    busy: det.a ? win.isBusy(det.a) : false; progress: det.a ? (win.prog[det.a.id] || 0) : 0
                                    onGetClicked: win.get(det.a); onOpenClicked: store.launch(det.a.id, det.a.source, det.a.pkg || "")
                                }
                                HButton {
                                    visible: det.a && win.isInst(det.a) && !win.isBusy(det.a)
                                    text: "Rimuovi"; primary: false
                                    onClicked: store.remove(det.a.id, det.a.source, det.a.pkg || "")
                                }
                            }
                        }
                    }
                    HCard {
                        Layout.fillWidth: true; Layout.preferredHeight: descText.implicitHeight + 40
                        Text { id: descText; anchors.fill: parent; anchors.margins: 20; wrapMode: Text.WordWrap
                            text: det.a ? det.a.description : ""; color: Theme.text; font.pixelSize: 15; lineHeight: 1.3 }
                    }
                    GridLayout {
                        columns: 3; columnSpacing: 14; rowSpacing: 14; Layout.fillWidth: true
                        Repeater {
                            model: det.a ? [["Origine", win.origin(det.a)],
                                            ["Pacchetto", det.a.source === "flatpak" ? det.a.id : det.a.pkg],
                                            ["Categoria", win.catName(det.a.category) || "—"]] : []
                            delegate: HCard {
                                Layout.fillWidth: true; Layout.preferredHeight: 78; order: index
                                Column { anchors.fill: parent; anchors.margins: 16; spacing: 4
                                    Text { text: modelData[0]; color: Theme.dim; font.pixelSize: 12 }
                                    Text { text: modelData[1]; color: Theme.text; font.pixelSize: 14; elide: Text.ElideRight; width: parent.width } }
                            }
                        }
                    }
                }
            }

            // ===== Gestori di pacchetti =====
            Flickable {
                anchors.fill: parent; visible: win.page === "managers"
                contentHeight: mgrCol.implicitHeight + 48; clip: true
                ScrollBar.vertical: ScrollBar {}
                ColumnLayout {
                    id: mgrCol
                    x: 32; y: 28; width: parent.width - 64; spacing: 16
                    Text { text: "Gestori di pacchetti"; color: Theme.text; font.pixelSize: 32; font.bold: true }
                    Text {
                        Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.sub; font.pixelSize: 14
                        text: "Aggiungi altri gestori di pacchetti: le loro app compaiono nella ricerca dell'App Store e nel menu. "
                            + "Ognuno vive in un contenitore separato (Distrobox), così non può rovinare il sistema."
                    }
                    component MgrCard: HCard {
                        id: mc
                        property string title; property string detail; property string badge; property color tint: Theme.accent
                        property bool fixed: false; property bool active: false; property string key: ""
                        readonly property bool busy: win.jobs.indexOf("__mgr__" + key) >= 0
                        signal add(); signal drop()
                        Layout.fillWidth: true; implicitHeight: 96
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 18; spacing: 16
                            Rectangle { width: 58; height: 58; radius: 16; color: mc.tint
                                Text { anchors.centerIn: parent; text: mc.badge; color: "#fff"; font.pixelSize: mc.badge.length > 4 ? 12 : 15; font.bold: true } }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 3
                                Text { text: mc.title; color: Theme.text; font.pixelSize: 17; font.bold: true }
                                Text { text: mc.detail; color: Theme.sub; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            }
                            Text { visible: mc.fixed; text: "Incluso"; color: Theme.ok; font.pixelSize: 14; font.bold: true }
                            GetButton { visible: mc.busy; busy: true; progress: win.prog["__mgr__" + mc.key] || 0; implicitWidth: 120 }
                            HButton {
                                visible: !mc.fixed && !mc.busy
                                text: mc.active ? "Rimuovi" : "Aggiungi"; primary: !mc.active
                                onClicked: mc.active ? mc.drop() : mc.add()
                            }
                        }
                    }
                    MgrCard { title: "APT (Ubuntu)"; badge: "apt"; tint: "#e95420"; fixed: true
                              detail: "Il gestore di sistema di Horizon OS: programmi e aggiornamenti di Ubuntu" }
                    MgrCard { title: "Flatpak (Flathub)"; badge: "FP"; tint: "#4a86cf"; fixed: true
                              detail: "Migliaia di app in ambienti isolati, sempre aggiornate" }
                    Repeater {
                        model: win.mgr.managers
                        delegate: MgrCard {
                            required property var modelData
                            title: modelData.name + " (" + modelData.pm + ")"; badge: modelData.pm; tint: modelData.color
                            detail: modelData.summary + (modelData.active ? " — attivo" : "")
                            active: modelData.active; key: modelData.id
                            onAdd: store.addManager(modelData.id)
                            onDrop: store.removeManager(modelData.id)
                        }
                    }
                    Text {
                        Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "La prima volta servono la password (per installare Distrobox e Podman) e qualche minuto per scaricare il contenitore (circa 300-500 MB). "
                            + "Rimuovendo un gestore si eliminano anche le app installate con lui."
                    }
                }
            }

            // ===== File .deb =====
            Flickable {
                anchors.fill: parent; visible: win.page === "deb"
                contentHeight: debCol.implicitHeight + 48; clip: true
                ColumnLayout {
                    id: debCol
                    x: 40; y: 28; width: parent.width - 80; spacing: 22
                    property var d: win.deb
                    property bool busy: win.jobs.indexOf("__deb__") >= 0
                    Text { text: "‹ Indietro"; color: Theme.accent; font.pixelSize: 15
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: win.go("discover") } }
                    Text {
                        visible: debCol.d && !debCol.d.ok
                        text: "Questo file non è un pacchetto .deb valido"; color: Theme.bad; font.pixelSize: 20; font.bold: true
                    }
                    RowLayout {
                        visible: debCol.d && debCol.d.ok
                        spacing: 28
                        AppIcon { app: debCol.d && debCol.d.ok ? { "source": "apt", "pkg": debCol.d.pkg, "icon": debCol.d.pkg, "name": debCol.d.name, "color": "#1a2b36" } : null; size: 150 }
                        ColumnLayout {
                            spacing: 8; Layout.fillWidth: true
                            Text { text: "PACCHETTO DEBIAN"; color: Theme.dim; font.pixelSize: 12; font.bold: true }
                            Text { text: debCol.d ? debCol.d.name : ""; color: Theme.text; font.pixelSize: 36; font.bold: true }
                            Text { text: debCol.d ? debCol.d.summary : ""; color: Theme.sub; font.pixelSize: 17; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            Text {
                                visible: debCol.d && debCol.d.installed !== ""
                                text: debCol.d ? (debCol.d.installed === debCol.d.version ? "Questa versione è già installata"
                                      : "Installata: versione " + debCol.d.installed) : ""
                                color: Theme.ok; font.pixelSize: 14
                            }
                            Text {
                                visible: debCol.d && !debCol.d.archOk
                                text: "Questo pacchetto è per un altro tipo di processore (" + (debCol.d ? debCol.d.arch : "") + ") e non funziona su questo PC"
                                color: Theme.bad; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true
                            }
                            RowLayout {
                                spacing: 10; Layout.topMargin: 10
                                GetButton { visible: debCol.busy; busy: true; progress: win.prog["__deb__"] || 0; implicitWidth: 160; implicitHeight: 40 }
                                HButton {
                                    visible: !debCol.busy
                                    enabled: debCol.d && debCol.d.archOk
                                    text: debCol.d && debCol.d.installed !== "" ? (debCol.d.installed === debCol.d.version ? "Reinstalla" : "Aggiorna") : "Installa"
                                    onClicked: store.installDeb(debCol.d.path)
                                }
                                HButton {
                                    visible: !debCol.busy && debCol.d && debCol.d.installed !== ""
                                    text: "Apri"; primary: false
                                    onClicked: store.launch(debCol.d.pkg, "apt", debCol.d.pkg)
                                }
                            }
                        }
                    }
                    HCard {
                        visible: debCol.d && debCol.d.ok
                        Layout.fillWidth: true; Layout.preferredHeight: debDesc.implicitHeight + 40
                        Text { id: debDesc; anchors.fill: parent; anchors.margins: 20; wrapMode: Text.WordWrap
                            text: debCol.d ? debCol.d.description : ""; color: Theme.text; font.pixelSize: 15; lineHeight: 1.3 }
                    }
                    GridLayout {
                        visible: debCol.d && debCol.d.ok
                        columns: 3; columnSpacing: 14; rowSpacing: 14; Layout.fillWidth: true
                        Repeater {
                            model: debCol.d && debCol.d.ok ? [["Versione", debCol.d.version], ["Spazio occupato", win.size(debCol.d.size)],
                                                               ["File", debCol.d.file], ["Autore", debCol.d.maintainer || "—"],
                                                               ["Processore", debCol.d.arch], ["Sito", debCol.d.homepage || "—"]] : []
                            delegate: HCard {
                                Layout.fillWidth: true; Layout.preferredHeight: 78; order: index
                                Column { anchors.fill: parent; anchors.margins: 16; spacing: 4
                                    Text { text: modelData[0]; color: Theme.dim; font.pixelSize: 12 }
                                    Text { text: modelData[1]; color: Theme.text; font.pixelSize: 14; elide: Text.ElideRight; width: parent.width } }
                            }
                        }
                    }
                    Text {
                        visible: debCol.d && debCol.d.ok
                        Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.warn; font.pixelSize: 13
                        text: "Installa solo file .deb di cui ti fidi: un pacchetto ha accesso completo al sistema. Le dipendenze mancanti vengono scaricate dai repository di Ubuntu."
                    }
                }
            }
        }
    }

    function size(n) {
        if (!n) return "—"
        var u = ["B", "KB", "MB", "GB"], i = 0
        while (n >= 1024 && i < u.length - 1) { n /= 1024; i++ }
        return (i < 2 ? Math.round(n) : n.toFixed(1)) + " " + u[i]
    }

    Rectangle {
        id: toast
        function show(t) { toastText.text = t; opacity = 1; hideTimer.restart() }
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 24
        radius: 20; color: Theme.cardHover; border.color: Theme.accent
        implicitWidth: toastText.implicitWidth + 40; implicitHeight: 40; opacity: 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Text { id: toastText; anchors.centerIn: parent; color: Theme.text; font.pixelSize: 14 }
        Timer { id: hideTimer; interval: 3500; onTriggered: toast.opacity = 0 }
    }
}
