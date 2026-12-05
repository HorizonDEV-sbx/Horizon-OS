import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 980; height: 700
    minimumWidth: 760; minimumHeight: 560
    visible: true
    title: "Horizon Workspace"
    color: Theme.bg

    property var st: backend.state || ({})
    property string page: "devices"
    property var published: st.published || []
    // copia dei profili in modifica (si salva con "Salva profili")
    property var draft: []
    property bool draftDirty: false
    property int selProfile: 0
    property var acct: st.account || ({})
    property var curProf: draft[Math.min(selProfile, draft.length - 1)] || ({ items: [] })

    function copy(v) { return JSON.parse(JSON.stringify(v || [])) }
    function labelOf(id) {
        var c = st.catalog || []
        for (var i = 0; i < c.length; i++) if (c[i].id === id) return c[i].label
        return id
    }
    onStChanged: if (!draftDirty) draft = copy(st.profiles)

    Connections {
        target: backend
        function onMessage(m) { toast.text = m; toast.opacity = 1; toastTimer.restart() }
    }

    component NavButton: Rectangle {
        property string key
        property string label
        property string glyph
        property int badge: 0
        Layout.fillWidth: true; implicitHeight: 46; radius: 12
        color: win.page === key ? Theme.accentSoft : (ma.containsMouse ? Theme.cardHover : "transparent")
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 12; spacing: 12
            Text { text: glyph; font.pixelSize: 18; color: win.page === key ? Theme.accent : Theme.sub }
            Text { text: label; color: Theme.text; font.pixelSize: 15; font.bold: win.page === key; Layout.fillWidth: true }
            Rectangle {
                visible: badge > 0; width: 22; height: 22; radius: 11; color: Theme.accent
                Text { anchors.centerIn: parent; text: badge; color: "#fff"; font.pixelSize: 12; font.bold: true }
            }
        }
        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: win.page = key }
    }

    component Field: TextField {
        id: f
        Layout.fillWidth: true
        implicitHeight: 42
        color: Theme.text; placeholderTextColor: Theme.dim; font.pixelSize: 14
        background: Rectangle { radius: 10; color: Theme.bgAlt; border.width: 1; border.color: f.activeFocus ? Theme.accent : Theme.border }
    }

    component SectionTitle: Text { color: Theme.text; font.pixelSize: 20; font.bold: true }
    component Sub: Text { color: Theme.sub; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ---------- barra laterale ----------
        Rectangle {
            Layout.fillHeight: true; Layout.preferredWidth: 250
            color: Theme.bgAlt
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 6
                RowLayout {
                    spacing: 12; Layout.bottomMargin: 18; Layout.topMargin: 6
                    Image { source: backend.icon; sourceSize.width: 44; sourceSize.height: 44 }
                    ColumnLayout {
                        spacing: 0
                        Text { text: "Horizon Workspace"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Text { text: backend.online ? (st.name || "") : "servizio fermo"; color: backend.online ? Theme.sub : Theme.warn; font.pixelSize: 12 }
                    }
                }
                NavButton { key: "devices"; label: "Dispositivi"; glyph: "📱"; badge: (st.pending || []).length + ((st.account || {}).pending || []).length }
                NavButton { key: "actions"; label: "Azioni pubblicate"; glyph: "⚡" }
                NavButton { key: "profiles"; label: "Profili widget"; glyph: "▦" }
                NavButton { key: "account"; label: "Horizon Account"; glyph: "👤" }
                Item { Layout.fillHeight: true }
                Text {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                    text: backend.online ? "Indirizzo: " + (st.addresses || []).join(", ") + "\nPorta " + st.port + " · versione " + st.version : ""
                }
            }
        }

        // ---------- contenuto ----------
        Item {
            Layout.fillWidth: true; Layout.fillHeight: true

            // servizio fermo
            ColumnLayout {
                visible: !backend.online
                anchors.centerIn: parent; width: Math.min(parent.width - 80, 460); spacing: 14
                Text { text: "Il servizio di Horizon Workspace non è attivo"; color: Theme.text; font.pixelSize: 20; font.bold: true; Layout.alignment: Qt.AlignHCenter }
                Sub { text: "Il servizio fa da ponte tra il PC e i tuoi iPhone e Apple Watch. Avvialo per abbinare i dispositivi."; horizontalAlignment: Text.AlignHCenter }
                HButton { text: "Avvia il servizio"; Layout.alignment: Qt.AlignHCenter; onClicked: backend.startService() }
            }

            Flickable {
                visible: backend.online
                anchors.fill: parent
                contentHeight: pageCol.implicitHeight + 56
                clip: true
                ScrollBar.vertical: ScrollBar {}

                ColumnLayout {
                    id: pageCol
                    x: 32; y: 28; width: parent.width - 64
                    spacing: 16

                    // ===== Dispositivi =====
                    ColumnLayout {
                        visible: win.page === "devices"; spacing: 16; Layout.fillWidth: true
                        SectionTitle { text: "Dispositivi" }
                        Sub { text: "iPhone e Apple Watch abbinati possono usare solo le azioni che pubblichi qui. Installa l'app Horizon Workspace sull'iPhone, poi abbinalo con il codice oppure accedi con lo stesso Horizon Account." }

                        HCard {
                            Layout.fillWidth: true; implicitHeight: pairCol.implicitHeight + 40
                            ColumnLayout {
                                id: pairCol
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 20; spacing: 12
                                Text { text: "Abbina un iPhone"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                                Sub {
                                    text: st.code ? "Nell'app sull'iPhone apri PC → Aggiungi un PC, scegli «" + st.name + "» e scrivi questo codice:"
                                                  : "Il codice vale 5 minuti e per un solo dispositivo. Dopo il codice, il PC ti chiede di approvare l'iPhone."
                                }
                                Text {
                                    visible: !!st.code
                                    text: st.code ? st.code.code.substr(0, 3) + " " + st.code.code.substr(3) : ""
                                    color: Theme.accent; font.pixelSize: 54; font.bold: true; font.family: "monospace"; font.letterSpacing: 6
                                }
                                Text { visible: !!st.code; color: Theme.dim; font.pixelSize: 13; text: st.code ? "Scade tra " + Math.floor(st.code.left / 60) + ":" + ("0" + st.code.left % 60).slice(-2) : "" }
                                RowLayout {
                                    HButton { text: st.code ? "Nuovo codice" : "Abbina un dispositivo"; onClicked: backend.startPairing() }
                                    HButton { visible: !!st.code; primary: false; text: "Annulla"; onClicked: backend.cancelPairing() }
                                }
                            }
                        }

                        Repeater {
                            model: (st.pending || []).concat(((st.account || {}).pending || []).map(function (p) { p.account = true; return p }))
                            delegate: HCard {
                                Layout.fillWidth: true; implicitHeight: 84
                                border.color: Theme.accent
                                RowLayout {
                                    anchors.fill: parent; anchors.margins: 18; spacing: 14
                                    Text { text: modelData.kind === "watch" ? "⌚" : "📱"; font.pixelSize: 28 }
                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 2
                                        Text { text: "«" + modelData.name + "» vuole comandare questo PC"; color: Theme.text; font.pixelSize: 15; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true }
                                        Sub { text: modelData.account ? "Dispositivo del tuo Horizon Account" : "Ha scritto il codice di abbinamento giusto" }
                                    }
                                    HButton { text: "Consenti"; onClicked: modelData.account ? backend.decideAccount(modelData.id, true) : backend.decidePairing(modelData.id, true) }
                                    HButton { text: "Rifiuta"; primary: false; onClicked: modelData.account ? backend.decideAccount(modelData.id, false) : backend.decidePairing(modelData.id, false) }
                                }
                            }
                        }

                        Text { text: "Dispositivi abbinati"; color: Theme.text; font.pixelSize: 16; font.bold: true; Layout.topMargin: 8 }
                        Sub { visible: (st.devices || []).length === 0; text: "Nessun dispositivo abbinato." }
                        Repeater {
                            model: st.devices || []
                            delegate: HCard {
                                Layout.fillWidth: true; implicitHeight: 66
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 14; spacing: 14
                                    Text { text: modelData.kind === "watch" ? "⌚" : "📱"; font.pixelSize: 24 }
                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 0
                                        Text { text: modelData.name; color: Theme.text; font.pixelSize: 15 }
                                        Text { text: modelData.via === "account" ? "Horizon Account" : "Abbinato con il codice"; color: Theme.dim; font.pixelSize: 12 }
                                    }
                                    HButton { text: "Rimuovi"; primary: false; onClicked: backend.revoke(modelData.id) }
                                }
                            }
                        }
                        Sub { text: "L'Apple Watch usa i PC abbinati al suo iPhone: non serve abbinarlo a parte." }
                    }

                    // ===== Azioni pubblicate =====
                    ColumnLayout {
                        visible: win.page === "actions"; spacing: 14; Layout.fillWidth: true
                        SectionTitle { text: "Azioni pubblicate" }
                        Sub { text: "Scegli cosa possono fare iPhone e Apple Watch su questo PC. Tutto il resto viene rifiutato, anche da un dispositivo abbinato." }
                        RowLayout {
                            Layout.fillWidth: true
                            TabBar {
                                id: tabs
                                background: Item {}
                                Repeater {
                                    model: ["Comandi", "App", "Giochi Steam"]
                                    TabButton {
                                        text: modelData; width: implicitWidth + 24
                                        contentItem: Text { text: parent.text; color: tabs.currentIndex === index ? Theme.accent : Theme.sub; font.pixelSize: 15; font.bold: tabs.currentIndex === index; horizontalAlignment: Text.AlignHCenter }
                                        background: Rectangle { color: "transparent"; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: tabs.currentIndex === index ? Theme.accent : "transparent" } }
                                    }
                                }
                            }
                            Item { Layout.fillWidth: true }
                            HSearchField { id: search; placeholderText: "Cerca"; Layout.preferredWidth: 220; visible: tabs.currentIndex > 0 }
                        }
                        Sub {
                            visible: tabs.currentIndex === 2 && (backend.available.games || []).length === 0
                            text: "Nessun gioco Steam installato trovato."
                        }
                        Repeater {
                            model: {
                                var a = backend.available || {}
                                var l = tabs.currentIndex === 0 ? (a.builtin || []) : tabs.currentIndex === 1 ? (a.apps || []) : (a.games || [])
                                var q = search.text.toLowerCase()
                                return tabs.currentIndex === 0 || !q ? l : l.filter(function (x) { return x.label.toLowerCase().indexOf(q) >= 0 })
                            }
                            delegate: HCard {
                                Layout.fillWidth: true; implicitHeight: 54; hoverable: true
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 12
                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 0
                                        Text { text: modelData.label; color: Theme.text; font.pixelSize: 15; elide: Text.ElideRight; Layout.fillWidth: true }
                                        Text { visible: tabs.currentIndex === 0; text: modelData.group + (modelData.confirm ? " · chiede conferma sull'iPhone" : ""); color: Theme.dim; font.pixelSize: 12 }
                                    }
                                    Switch {
                                        checked: win.published.indexOf(modelData.id) >= 0
                                        onToggled: backend.setPublished(modelData.id, checked)
                                    }
                                }
                            }
                        }
                    }

                    // ===== Profili widget =====
                    ColumnLayout {
                        visible: win.page === "profiles"; spacing: 14; Layout.fillWidth: true
                        SectionTitle { text: "Profili widget" }
                        Sub { text: "Un profilo è un gruppo di azioni (Gioco, Musica, Lavoro…). Il profilo attivo è quello che compare nei widget dell'iPhone e sull'Apple Watch; lo puoi cambiare anche da lì." }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            Repeater {
                                model: win.draft
                                delegate: Rectangle {
                                    implicitHeight: 38; implicitWidth: pl.implicitWidth + 32; radius: 19
                                    color: win.selProfile === index ? Theme.accent : Theme.card
                                    border.color: Theme.border
                                    Text {
                                        id: pl; anchors.centerIn: parent
                                        text: modelData.name + (modelData.id === st.active_profile ? "  ●" : "")
                                        color: win.selProfile === index ? "#fff" : Theme.text; font.pixelSize: 14; font.bold: win.selProfile === index
                                    }
                                    MouseArea { anchors.fill: parent; onClicked: win.selProfile = index }
                                }
                            }
                            HButton {
                                text: "+ Nuovo"; primary: false; enabled: win.draft.length < 12
                                onClicked: {
                                    var d = win.copy(win.draft)
                                    d.push({ id: "p-" + Date.now().toString(36), name: "Nuovo profilo", symbol: "star.fill", items: [] })
                                    win.draft = d; win.draftDirty = true; win.selProfile = d.length - 1
                                }
                            }
                            Item { Layout.fillWidth: true }
                        }

                        HCard {
                            visible: win.draft.length > 0
                            Layout.fillWidth: true; implicitHeight: profCol.implicitHeight + 40
                            ColumnLayout {
                                id: profCol
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 20; spacing: 10
                                RowLayout {
                                    Layout.fillWidth: true; spacing: 10
                                    Field {
                                        text: win.curProf.name || ""
                                        onEditingFinished: { var d = win.copy(win.draft); d[win.selProfile].name = text; win.draft = d; win.draftDirty = true }
                                    }
                                    HButton {
                                        text: win.curProf.id === st.active_profile ? "Attivo" : "Rendi attivo"
                                        enabled: win.curProf.id !== st.active_profile && !win.draftDirty
                                        onClicked: backend.setActive(win.curProf.id)
                                    }
                                    HButton {
                                        text: "Elimina"; primary: false; enabled: win.draft.length > 1
                                        onClicked: { var d = win.copy(win.draft); d.splice(win.selProfile, 1); win.draft = d; win.draftDirty = true; win.selProfile = 0 }
                                    }
                                }
                                Repeater {
                                    model: win.curProf.items || []
                                    delegate: Rectangle {
                                        Layout.fillWidth: true; implicitHeight: 44; radius: 10; color: Theme.bgAlt
                                        RowLayout {
                                            anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 6; spacing: 4
                                            Text { text: (index + 1) + "."; color: Theme.dim; font.pixelSize: 13; Layout.preferredWidth: 24 }
                                            Text { text: modelData.label || win.labelOf(modelData.action); color: Theme.text; font.pixelSize: 14; Layout.fillWidth: true; elide: Text.ElideRight }
                                            ToolButton { text: "▲"; enabled: index > 0; onClicked: move(index, -1) }
                                            ToolButton { text: "▼"; enabled: index < win.curProf.items.length - 1; onClicked: move(index, 1) }
                                            ToolButton { text: "✕"; onClicked: { var d = win.copy(win.draft); d[win.selProfile].items.splice(index, 1); win.draft = d; win.draftDirty = true } }
                                        }
                                        function move(i, delta) {
                                            var d = win.copy(win.draft), it = d[win.selProfile].items
                                            var x = it[i]; it[i] = it[i + delta]; it[i + delta] = x
                                            win.draft = d; win.draftDirty = true
                                        }
                                    }
                                }
                                RowLayout {
                                    spacing: 10
                                    ComboBox {
                                        id: addBox
                                        Layout.preferredWidth: 300
                                        textRole: "label"; valueRole: "id"
                                        model: (st.catalog || []).filter(function (a) {
                                            var it = win.curProf.items
                                            for (var i = 0; i < it.length; i++) if (it[i].action === a.id) return false
                                            return true
                                        })
                                    }
                                    HButton {
                                        text: "Aggiungi"; primary: false
                                        enabled: addBox.count > 0 && win.curProf.items.length < 16
                                        onClicked: { var d = win.copy(win.draft); d[win.selProfile].items.push({ action: addBox.currentValue }); win.draft = d; win.draftDirty = true }
                                    }
                                }
                            }
                        }
                        RowLayout {
                            HButton { text: "Salva profili"; enabled: win.draftDirty; onClicked: { backend.saveProfiles(win.draft); win.draftDirty = false } }
                            HButton { text: "Annulla modifiche"; primary: false; enabled: win.draftDirty; onClicked: { win.draftDirty = false; win.draft = win.copy(st.profiles); win.selProfile = 0 } }
                        }
                        Sub { text: "Nell'elenco compaiono solo le azioni pubblicate. Etichette e icone si possono cambiare anche dall'iPhone." }
                    }

                    // ===== Horizon Account =====
                    ColumnLayout {
                        visible: win.page === "account"; spacing: 14; Layout.fillWidth: true
                        SectionTitle { text: "Horizon Account" }
                        Sub { text: "Accedi con lo stesso account sul PC e sull'iPhone: i tuoi PC compaiono da soli nell'app e puoi comandarli anche fuori casa. Ogni iPhone o Apple Watch dell'account va comunque approvato una volta qui." }
                        HCard {
                            visible: win.acct.logged === true
                            Layout.fillWidth: true; implicitHeight: loggedCol.implicitHeight + 40
                            ColumnLayout {
                                id: loggedCol
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 20; spacing: 8
                                Text { text: win.acct.email || ""; color: Theme.text; font.pixelSize: 17; font.bold: true }
                                Text { text: win.acct.server || ""; color: Theme.dim; font.pixelSize: 13 }
                                Text {
                                    text: win.acct.online ? "● Collegato: comandi anche fuori casa" : "● " + (win.acct.error || "Collegamento in corso…")
                                    color: win.acct.online ? Theme.ok : Theme.warn; font.pixelSize: 14
                                    wrapMode: Text.WordWrap; Layout.fillWidth: true
                                }
                                HButton { text: "Esci"; primary: false; onClicked: backend.logout() }
                            }
                        }
                        HCard {
                            visible: win.acct.logged !== true
                            Layout.fillWidth: true; implicitHeight: loginCol.implicitHeight + 40
                            ColumnLayout {
                                id: loginCol
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 20; spacing: 10
                                Text { text: "Server di Horizon Account"; color: Theme.sub; font.pixelSize: 13 }
                                Field { id: server; placeholderText: "https://account.esempio.it"; text: (st.account || {}).server || "" }
                                Text { text: "Email e password"; color: Theme.sub; font.pixelSize: 13 }
                                Field { id: email; placeholderText: "Email"; text: (st.account || {}).email || "" }
                                Field { id: pw; placeholderText: "Password (almeno 8 caratteri per un nuovo account)"; echoMode: TextInput.Password; onAccepted: loginBtn.clicked() }
                                CheckBox {
                                    id: reg
                                    text: "Crea un nuovo account"
                                    contentItem: Text { text: reg.text; color: Theme.text; font.pixelSize: 14; leftPadding: reg.indicator.width + 8; verticalAlignment: Text.AlignVCenter }
                                }
                                HButton {
                                    id: loginBtn
                                    text: reg.checked ? "Crea account e accedi" : "Accedi"
                                    enabled: server.text.length > 0 && email.text.length > 0 && pw.text.length > 0
                                    onClicked: { backend.login(server.text, email.text, pw.text, reg.checked); pw.text = "" }
                                }
                            }
                        }
                        Sub { text: "Il server di Horizon Account lo ospiti tu (un piccolo programma, vedi le istruzioni di Horizon Workspace). Usa sempre un indirizzo https:// se il server è raggiungibile da Internet." }
                    }
                }
            }
        }
    }

    Rectangle {
        id: toast
        property alias text: tt.text
        anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter; anchors.bottomMargin: 24
        width: tt.implicitWidth + 40; height: 44; radius: 22; color: Theme.cardHover; border.color: Theme.border
        opacity: 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Text { id: tt; anchors.centerIn: parent; color: Theme.text; font.pixelSize: 14 }
        Timer { id: toastTimer; interval: 3000; onTriggered: toast.opacity = 0 }
    }
}
