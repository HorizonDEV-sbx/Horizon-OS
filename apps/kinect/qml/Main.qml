import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.horizon.ui
import org.horizon.kinect

ApplicationWindow {
    id: win
    width: 900; height: 640
    minimumWidth: 640; minimumHeight: 520
    visible: true
    title: "Horizon Kinect"
    color: Theme.bg

    property var res: JSON.parse(backend.resolutions)
    property var addrs: JSON.parse(backend.addresses)
    property bool on: backend.state === "on"
    property string page: "share"          // share | watch
    property var pcs: JSON.parse(finder.pcs)
    property string pick: ""                // indirizzo del PC scelto (aspetta il codice)
    property int pickPort: 5900

    onPageChanged: page === "watch" ? finder.start() : finder.stop()

    Connections {
        target: backend
        function onMessage(m) { win.say(m) }
    }
    function say(m) { toast.text = m; toast.opacity = 1; toastTimer.restart() }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // --- intestazione ---
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 170
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#133850" }
                GradientStop { position: 1; color: "#0b1a24" }
            }
            RowLayout {
                anchors.fill: parent; anchors.margins: 28; spacing: 22
                Rectangle {   // icona: PC e tablet
                    width: 92; height: 92; radius: 26
                    color: win.on ? Theme.accent : Qt.rgba(1.000, 1.000, 1.000, 0.08)
                    Behavior on color { ColorAnimation { duration: 250 } }
                    Image {
                        anchors.centerIn: parent; width: 60; height: 60
                        source: "file:///usr/share/icons/hicolor/scalable/apps/horizon-kinect.svg"
                        sourceSize: Qt.size(120, 120)
                    }
                }
                ColumnLayout {
                    spacing: 6; Layout.fillWidth: true
                    Text {
                        color: "#fff"; font.pixelSize: 28; font.bold: true
                        text: win.page === "watch" ? "Guarda lo schermo di un altro PC"
                             : win.on ? (backend.mirror ? "Questo schermo è condiviso" : "Il tablet è il tuo secondo schermo")
                             : backend.state === "starting" ? "Avvio dello schermo virtuale…"
                             : "Usa il tablet come secondo schermo"
                    }
                    Text {
                        color: Theme.sub; font.pixelSize: 14; Layout.fillWidth: true; wrapMode: Text.WordWrap
                        text: win.page === "watch"
                              ? "Vedi e usi un altro PC Horizon OS della stessa rete, con mouse e tastiera di questo PC."
                              : win.on
                              ? (backend.clients > 0 ? "Tablet collegato. Trascina le finestre verso lo schermo \"Horizon Kinect\"."
                                                     : "Apri Horizon Kinect sul tablet e scegli " + backend.hostname + ".")
                              : "PC e tablet devono essere sulla stessa rete Wi-Fi."
                    }
                }
                HButton {
                    visible: win.page === "share"
                    text: win.on || backend.state === "starting" ? "Ferma" : "Avvia"
                    primary: !win.on
                    enabled: backend.available && backend.wayland
                    onClicked: win.on || backend.state === "starting" ? backend.stop() : backend.start()
                }
            }
        }

        Row {   // schede
            Layout.leftMargin: 28; Layout.topMargin: 18
            spacing: 10
            Repeater {
                model: [{ id: "share", label: "Condividi questo PC" }, { id: "watch", label: "Guarda un altro PC" }]
                delegate: Rectangle {
                    required property var modelData
                    width: tabLbl.implicitWidth + 36; height: 38; radius: 19
                    color: win.page === modelData.id ? Theme.accentSoft : "transparent"
                    border.width: 1; border.color: win.page === modelData.id ? Theme.accent : Theme.border
                    Text { id: tabLbl; anchors.centerIn: parent; text: modelData.label; color: Theme.text; font.pixelSize: 14; font.bold: win.page === modelData.id }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: win.page = modelData.id }
                }
            }
        }

        Flickable {   // --- guarda un altro PC ---
            visible: win.page === "watch"
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: wcol.implicitHeight + 48
            clip: true
            ColumnLayout {
                id: wcol
                x: 28; y: 18; width: parent.width - 56
                spacing: 16

                HCard {
                    Layout.fillWidth: true; implicitHeight: pcCol.implicitHeight + 36
                    ColumnLayout {
                        id: pcCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 10
                        Text { text: "PC Horizon nella rete"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Text {
                            visible: win.pcs.length === 0
                            text: "Cerco… Sull'altro PC apri Horizon Kinect, attiva \"Duplica lo schermo\" e premi Avvia."
                            color: Theme.sub; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }
                        Repeater {
                            model: win.pcs
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; implicitHeight: 64; radius: 12
                                color: win.pick === modelData.host ? Theme.cardHover : Theme.bgAlt
                                border.width: 1; border.color: win.pick === modelData.host ? Theme.accent : Theme.border
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 12; spacing: 14
                                    Text { text: "🖥"; font.pixelSize: 26; color: Theme.text }
                                    ColumnLayout {
                                        spacing: 2; Layout.fillWidth: true
                                        Text { text: modelData.name; color: Theme.text; font.pixelSize: 15; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true }
                                        Text { text: modelData.host + (modelData.w ? "  ·  " + modelData.w + " × " + modelData.h : "") + (modelData.account ? "  ·  dal tuo Horizon Account" : ""); color: Theme.dim; font.pixelSize: 12 }
                                    }
                                    HButton {
                                        text: "Collega"; primary: win.pick !== modelData.host
                                        onClicked: { win.pick = modelData.host; win.pickPort = modelData.port; codeField.text = ""; codeField.forceActiveFocus() }
                                    }
                                }
                            }
                        }
                    }
                }

                HCard {   // codice
                    visible: win.pick !== ""
                    Layout.fillWidth: true; implicitHeight: 120
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 20; spacing: 16
                        ColumnLayout {
                            spacing: 6; Layout.fillWidth: true
                            Text { text: "Codice che vedi sull'altro PC"; color: Theme.sub; font.pixelSize: 13 }
                            TextField {
                                id: codeField
                                Layout.preferredWidth: 260; implicitHeight: 48
                                font.pixelSize: 26; font.bold: true; font.letterSpacing: 3
                                color: Theme.text; placeholderText: "0000 0000"; placeholderTextColor: Theme.dim
                                inputMethodHints: Qt.ImhDigitsOnly
                                validator: RegularExpressionValidator { regularExpression: /[0-9 ]{0,9}/ }
                                background: Rectangle { radius: 10; color: Theme.card; border.color: codeField.activeFocus ? Theme.accent : Theme.border }
                                onAccepted: connectBtn.clicked()
                            }
                        }
                        HButton { text: "Annulla"; primary: false; onClicked: win.pick = "" }
                        HButton {
                            id: connectBtn
                            text: view.link === "connecting" ? "Collegamento…" : "Guarda"
                            enabled: codeField.text.replace(/ /g, "").length === 8 && view.link === "off"
                            onClicked: view.connectTo(win.pick, win.pickPort, codeField.text)
                        }
                    }
                }

                HCard {   // indirizzo a mano
                    Layout.fillWidth: true; implicitHeight: manCol.implicitHeight + 36
                    ColumnLayout {
                        id: manCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 10
                        Text { text: "Il PC non compare?"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Text {
                            text: "Scrivi l'indirizzo che l'altro PC mostra sotto il codice (es. 192.168.1.20)."
                            color: Theme.sub; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }
                        RowLayout {
                            spacing: 10
                            TextField {
                                id: addrField
                                Layout.preferredWidth: 260; implicitHeight: 40
                                color: Theme.text; placeholderText: "192.168.1.20"; placeholderTextColor: Theme.dim; font.pixelSize: 14
                                background: Rectangle { radius: 10; color: Theme.card; border.color: addrField.activeFocus ? Theme.accent : Theme.border }
                                onAccepted: useAddr.clicked()
                            }
                            HButton {
                                id: useAddr
                                text: "Usa questo indirizzo"; primary: false
                                enabled: addrField.text.trim().length > 0
                                onClicked: {
                                    finder.ask(addrField.text)
                                    win.pick = addrField.text.trim(); win.pickPort = 5900
                                    codeField.text = ""; codeField.forceActiveFocus()
                                }
                            }
                        }
                    }
                }

                HCard {
                    Layout.fillWidth: true; implicitHeight: wHow.implicitHeight + 36
                    ColumnLayout {
                        id: wHow
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 8
                        Text { text: "Come si usa"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Repeater {
                            model: [
                                "1.  Sull'altro PC: Horizon Kinect → Condividi questo PC → attiva \"Duplica lo schermo\" → Avvia.",
                                "2.  Qui: scegli il PC, scrivi il codice di 8 cifre e premi Guarda.",
                                "3.  Si apre una finestra con lo schermo dell'altro PC: mouse e tastiera funzionano lì dentro.",
                                "In alto nella finestra trovi Schermo intero e Chiudi (sposta il mouse sul bordo in alto)."
                            ]
                            delegate: Text {
                                required property string modelData
                                text: modelData; color: Theme.sub; font.pixelSize: 14
                                wrapMode: Text.WordWrap; Layout.fillWidth: true
                            }
                        }
                    }
                }
            }
        }

        Flickable {   // --- condividi questo PC ---
            visible: win.page === "share"
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: col.implicitHeight + 48
            clip: true
            ColumnLayout {
                id: col
                x: 28; y: 18; width: parent.width - 56
                spacing: 16

                HCard {   // avvisi
                    visible: !backend.available || !backend.wayland
                    Layout.fillWidth: true; implicitHeight: warnText.implicitHeight + 32
                    Text {
                        id: warnText
                        anchors.fill: parent; anchors.margins: 16; wrapMode: Text.WordWrap
                        color: Theme.warn; font.pixelSize: 14
                        text: !backend.available ? "Manca il componente krfb-virtualmonitor: installa \"krfb\" dall'App Store."
                                                 : "Horizon Kinect funziona nella sessione Plasma (Wayland)."
                    }
                }

                HCard {   // codice e indirizzo
                    visible: win.on
                    Layout.fillWidth: true; implicitHeight: 150
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 22; spacing: 30
                        ColumnLayout {
                            spacing: 4
                            Text { text: "Codice da inserire sul tablet"; color: Theme.sub; font.pixelSize: 13 }
                            Text {
                                text: backend.code.substring(0, 4) + " " + backend.code.substring(4)
                                color: Theme.accent; font.pixelSize: 52; font.bold: true; font.letterSpacing: 4
                            }
                        }
                        Rectangle { width: 1; Layout.fillHeight: true; color: Theme.border }
                        ColumnLayout {
                            spacing: 4; Layout.fillWidth: true
                            Text { text: "Se il tablet non trova il PC, scrivi questo indirizzo"; color: Theme.sub; font.pixelSize: 13 }
                            Text {
                                text: win.addrs.length ? win.addrs.join("   ") : "nessuna rete"
                                color: Theme.text; font.pixelSize: 24; font.bold: true
                            }
                            Text { text: backend.hostname; color: Theme.dim; font.pixelSize: 13 }
                        }
                    }
                }

                HCard {   // duplica
                    Layout.fillWidth: true; implicitHeight: 84
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 14; spacing: 14
                        ColumnLayout {
                            spacing: 3; Layout.fillWidth: true
                            Text { text: "Duplica lo schermo"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                            Text {
                                text: "Chi si collega vede lo stesso schermo di questo PC invece di uno schermo in più. Da usare con un altro PC Horizon."
                                color: Theme.sub; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true
                            }
                        }
                        Switch { checked: backend.mirror; onToggled: backend.mirror = checked }
                    }
                }

                HCard {   // risoluzione
                    Layout.fillWidth: true; implicitHeight: resCol.implicitHeight + 36
                    ColumnLayout {
                        id: resCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 10
                        Text { text: "Risoluzione del tablet o del telefono"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Flow {
                            Layout.fillWidth: true; spacing: 10
                            Repeater {
                                model: win.res
                                delegate: Rectangle {
                                    required property var modelData
                                    required property int index
                                    width: lbl.implicitWidth + 32; height: 38; radius: 19
                                    color: backend.resolution === index ? Theme.accentSoft : "transparent"
                                    border.width: 1
                                    border.color: backend.resolution === index ? Theme.accent : Theme.border
                                    opacity: win.on ? 0.5 : 1
                                    Text { id: lbl; anchors.centerIn: parent; text: modelData.label; color: Theme.text; font.pixelSize: 13 }
                                    MouseArea {
                                        anchors.fill: parent; enabled: !win.on && backend.state === "off"
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: backend.resolution = index
                                    }
                                }
                            }
                        }
                        Text {
                            text: "Si cambia a schermo virtuale fermo."
                            color: Theme.dim; font.pixelSize: 12
                        }
                    }
                }

                HCard {   // come si usa
                    Layout.fillWidth: true; implicitHeight: howCol.implicitHeight + 36
                    ColumnLayout {
                        id: howCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 8
                        Text { text: "Come si usa"; color: Theme.text; font.pixelSize: 16; font.bold: true }
                        Repeater {
                            model: [
                                "1.  Premi Avvia: Plasma aggiunge lo schermo \"Horizon Kinect\".",
                                "2.  Sul tablet o sul telefono apri Horizon Kinect, scegli questo PC e scrivi il codice.",
                                "3.  Sposta le finestre sul tablet. Per decidere da che lato sta: Impostazioni → Schermi.",
                                "Sul tablet o sul telefono: tocca = clic, tieni premuto = clic destro, due dita = scorri o zoom."
                            ]
                            delegate: Text {
                                required property string modelData
                                text: modelData; color: Theme.sub; font.pixelSize: 14
                                wrapMode: Text.WordWrap; Layout.fillWidth: true
                            }
                        }
                    }
                }
            }
        }
    }

    Connections {
        target: view
        function onFailed(m) { win.say(m) }
        function onLinkChanged() {
            if (view.link === "on") { win.pick = ""; viewWin.show(); viewWin.raise(); view.forceActiveFocus() }
            if (view.link === "off") viewWin.hide()
        }
    }

    Window {   // finestra con lo schermo dell'altro PC
        id: viewWin
        objectName: "viewWin"
        width: 1280; height: 800
        title: (view.title || "Altro PC") + " — Horizon Kinect"
        color: "#000"
        onClosing: view.disconnect()
        RfbView {
            id: view
            objectName: "view"
            anchors.fill: parent
            focus: true
        }
        Item {   // barra in alto: compare con il mouse sul bordo
            id: bar
            anchors.top: parent.top; anchors.horizontalCenter: parent.horizontalCenter
            width: barRow.implicitWidth + 24; height: 52
            property bool shown: barHover.hovered || hotHover.hovered || view.link === "connecting"
            HoverHandler { id: barHover }
            Rectangle {
                width: parent.width; height: 44; y: bar.shown ? 6 : -60; radius: 14
                color: Qt.rgba(0.040, 0.076, 0.100, 0.92); border.color: Theme.border
                Behavior on y { NumberAnimation { duration: 150 } }
                Row {
                    id: barRow
                    anchors.centerIn: parent; spacing: 8
                    Text { text: view.title; color: Theme.text; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter; rightPadding: 8 }
                    HButton { text: viewWin.visibility === Window.FullScreen ? "Finestra" : "Schermo intero"; primary: false; implicitHeight: 32
                              onClicked: { viewWin.visibility === Window.FullScreen ? viewWin.showNormal() : viewWin.showFullScreen(); view.forceActiveFocus() } }
                    HButton { text: "Chiudi"; implicitHeight: 32; onClicked: view.disconnect() }
                }
            }
        }
        Item {   // striscia sensibile sul bordo in alto
            anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 4
            HoverHandler { id: hotHover }
        }
    }

    Rectangle {
        id: toast
        property alias text: tt.text
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 24
        width: Math.min(parent.width - 48, tt.implicitWidth + 40); height: tt.implicitHeight + 22; radius: height / 2
        color: Theme.cardHover; border.color: Theme.border; opacity: 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Text { id: tt; anchors.centerIn: parent; width: parent.width - 40; color: Theme.text; font.pixelSize: 13; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
        Timer { id: toastTimer; interval: 5000; onTriggered: toast.opacity = 0 }
    }
}
