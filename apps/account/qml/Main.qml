import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 820; height: 760
    minimumWidth: 600; minimumHeight: 600
    visible: true
    title: backend.welcome ? "Benvenuto in Horizon OS" : "Horizon Account"
    color: Theme.bg

    property string mode: "login"          // login | register | reset
    property bool otherServer: backend.defaultServer === ""
    property bool codeSent: false
    property string serverText: otherServer ? serverField.text : backend.defaultServer

    Connections {
        target: backend
        function onMessage(m) { toast.text = m; toast.opacity = 1; toastTimer.restart() }
        function onCodeSent() { win.codeSent = true }
        function onDone(m) {
            pw.text = ""; pw2.text = ""; code.text = ""; oldPw.text = ""; newPw.text = ""; newPw2.text = ""; delPw.text = ""
            if (win.mode === "reset" && m.indexOf("Nuova password") === 0) { win.mode = "login"; win.codeSent = false }
            if (backend.welcome && backend.logged) closeTimer.start()
        }
    }
    Timer { id: closeTimer; interval: 2500; onTriggered: Qt.quit() }

    component Field: TextField {
        id: f
        Layout.fillWidth: true
        implicitHeight: 44
        color: Theme.text; placeholderTextColor: Theme.dim; font.pixelSize: 15
        enabled: backend.busy === ""
        background: Rectangle { radius: 12; color: Theme.bgAlt; border.width: 1; border.color: f.activeFocus ? Theme.accent : Theme.border }
    }
    component Sub: Text { color: Theme.sub; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    component Title: Text { color: Theme.text; font.pixelSize: 17; font.bold: true; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    component Link: Text {
        property string label
        signal clicked
        text: "<a href='#'>" + label + "</a>"; color: Theme.accent; linkColor: Theme.accent; font.pixelSize: 13
        onLinkActivated: clicked()
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.NoButton; cursorShape: Qt.PointingHandCursor }
    }
    component Card: HCard {
        default property alias content: inner.data
        Layout.fillWidth: true; implicitHeight: inner.implicitHeight + 40
        ColumnLayout {
            id: inner
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 20
            spacing: 10
        }
    }
    component Avatar: Rectangle {
        property int size: 96
        width: size; height: size; radius: size / 2
        color: Theme.accentSoft; border.width: 2; border.color: Theme.accent
        clip: true
        Image {
            anchors.fill: parent; anchors.margins: 2
            visible: backend.photo !== ""; source: backend.photo; fillMode: Image.PreserveAspectCrop
            layer.enabled: false
        }
        Text {
            visible: backend.photo === ""
            anchors.centerIn: parent; color: Theme.accent; font.pixelSize: size * 0.42; font.bold: true
            text: (backend.name || backend.email || "?").charAt(0).toUpperCase()
        }
    }

    FileDialog {
        id: photoDialog
        title: "Scegli la foto del profilo"
        nameFilters: ["Immagini (*.png *.jpg *.jpeg *.webp)"]
        onAccepted: backend.setPhoto(selectedFile.toString())
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {   // intestazione
            Layout.fillWidth: true; Layout.preferredHeight: backend.logged ? 200 : 170
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#3b1350" }
                GradientStop { position: 1; color: "#1a0b24" }
            }
            ColumnLayout {
                anchors.centerIn: parent; spacing: 8
                Avatar { visible: backend.logged; Layout.alignment: Qt.AlignHCenter; size: 92 }
                Image { visible: !backend.logged; Layout.alignment: Qt.AlignHCenter; source: backend.icon; sourceSize.width: 72; sourceSize.height: 72 }
                Text {
                    Layout.alignment: Qt.AlignHCenter; color: "#fff"; font.pixelSize: 24; font.bold: true
                    text: backend.logged ? (backend.name || "Horizon Account")
                        : backend.welcome ? "Benvenuto in Horizon OS" : "Horizon Account"
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter; color: Theme.sub; font.pixelSize: 14
                    text: backend.busy !== "" ? backend.busy + "…"
                        : backend.logged ? backend.email
                        : "Un account per tutti i tuoi PC Horizon, iPhone e Apple Watch"
                }
            }
        }

        Flickable {
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: col.implicitHeight + 56
            clip: true
            ScrollBar.vertical: ScrollBar {}

            ColumnLayout {
                id: col
                x: 32; y: 24; width: parent.width - 64
                spacing: 16

                // =================== senza accesso ===================

                Card {
                    visible: !backend.logged && win.mode !== "reset"
                    Title { text: backend.welcome ? "Accedi o crea il tuo Horizon Account" : (win.mode === "register" ? "Crea un nuovo account" : "Accedi") }
                    GridLayout {
                        columns: width > 560 ? 2 : 1; columnSpacing: 14; rowSpacing: 6; Layout.fillWidth: true
                        Repeater {
                            model: [["🎨", "Le tue impostazioni su ogni PC", "tema, colori, sfondo"],
                                    ["📱", "Horizon Workspace", "comandi il PC da iPhone e Apple Watch, anche fuori casa"],
                                    ["🖥", "Horizon Kinect", "trova da solo i tuoi PC con lo schermo condiviso"],
                                    ["🔒", "Cassaforte", "se dimentichi la password, un codice via email"]]
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true; spacing: 10
                                Text { text: modelData[0]; font.pixelSize: 20 }
                                ColumnLayout {
                                    spacing: 0; Layout.fillWidth: true
                                    Text { text: modelData[1]; color: Theme.text; font.pixelSize: 14; font.bold: true }
                                    Text { text: modelData[2]; color: Theme.dim; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                }
                            }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border; Layout.topMargin: 4; Layout.bottomMargin: 4 }
                    ColumnLayout {
                        visible: win.otherServer; spacing: 6; Layout.fillWidth: true
                        Text { text: "Server di Horizon Account"; color: Theme.sub; font.pixelSize: 13 }
                        Field { id: serverField; placeholderText: "https://account.esempio.it"; inputMethodHints: Qt.ImhUrlCharactersOnly }
                    }
                    Field { id: email; placeholderText: "Email"; inputMethodHints: Qt.ImhEmailCharactersOnly }
                    Field { id: pw; placeholderText: win.mode === "register" ? "Password (almeno 8 caratteri)" : "Password"; echoMode: TextInput.Password; onAccepted: loginBtn.clicked() }
                    Field { id: pw2; visible: win.mode === "register"; placeholderText: "Ripeti la password"; echoMode: TextInput.Password; onAccepted: loginBtn.clicked() }
                    Text {
                        visible: win.mode === "register" && pw2.text.length > 0 && pw.text !== pw2.text
                        text: "Le due password non sono uguali"; color: Theme.bad; font.pixelSize: 13
                    }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 12
                        Link { label: win.mode === "register" ? "Ho già un account" : "Crea un nuovo account"; onClicked: win.mode = (win.mode === "register" ? "login" : "register") }
                        Link { visible: win.mode === "login"; label: "Password dimenticata?"; onClicked: { win.mode = "reset"; win.codeSent = false; resetEmail.text = email.text } }
                        Item { Layout.fillWidth: true }
                        HButton {
                            visible: backend.welcome; text: "Più tardi"; primary: false
                            onClicked: backend.later()
                        }
                        HButton {
                            id: loginBtn
                            text: win.mode === "register" ? "Crea l'account" : "Accedi"
                            enabled: backend.busy === "" && win.serverText.length > 0 && email.text.indexOf("@") > 0
                                     && (win.mode === "register" ? pw.text.length >= 8 && pw.text === pw2.text : pw.text.length > 0)
                            onClicked: backend.login(win.serverText, email.text, pw.text, win.mode === "register")
                        }
                    }
                    Link {
                        visible: backend.defaultServer !== ""
                        label: win.otherServer ? "Usa il server di Horizon OS" : "Usa un altro server (self-hosted)"
                        onClicked: win.otherServer = !win.otherServer
                    }
                    Sub {
                        visible: win.otherServer
                        font.pixelSize: 12; color: Theme.dim
                        text: backend.defaultServer === ""
                            ? "Questo Horizon OS non ha ancora un server predefinito: scrivi l'indirizzo del tuo (le istruzioni sono nel progetto Horizon Workspace, cartella server). Da Internet serve https://; http:// va bene solo in casa."
                            : "Il server lo ospiti tu: scrivi il suo indirizzo. Da Internet serve https://."
                    }
                }

                // password dimenticata
                Card {
                    visible: !backend.logged && win.mode === "reset"
                    Title { text: "Password dimenticata" }
                    Sub { text: win.codeSent ? "Scrivi il codice di 6 cifre che ti è arrivato via email e la nuova password." : "Ti mandiamo un codice via email per scegliere una nuova password." }
                    ColumnLayout {
                        visible: win.otherServer; spacing: 6; Layout.fillWidth: true
                        Text { text: "Server di Horizon Account"; color: Theme.sub; font.pixelSize: 13 }
                        Field { text: serverField.text; onTextEdited: serverField.text = text; placeholderText: "https://account.esempio.it" }
                    }
                    Field { id: resetEmail; placeholderText: "Email dell'account"; enabled: !win.codeSent && backend.busy === "" }
                    ColumnLayout {
                        visible: win.codeSent; spacing: 10; Layout.fillWidth: true
                        Field { id: code; placeholderText: "Codice di 6 cifre"; maximumLength: 6; inputMethodHints: Qt.ImhDigitsOnly }
                        Field { id: newPw; placeholderText: "Nuova password (almeno 8 caratteri)"; echoMode: TextInput.Password }
                        Field { id: newPw2; placeholderText: "Ripeti la nuova password"; echoMode: TextInput.Password }
                        CheckBox {
                            id: logoutAll
                            text: "Esci da tutti i dispositivi (se temi che qualcuno usi il tuo account)"
                            contentItem: Text { text: logoutAll.text; color: Theme.text; font.pixelSize: 13; leftPadding: logoutAll.indicator.width + 8; verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 12
                        Link { label: "Torna all'accesso"; onClicked: { win.mode = "login"; win.codeSent = false } }
                        Item { Layout.fillWidth: true }
                        HButton {
                            text: win.codeSent ? "Manda un altro codice" : "Mandami il codice"
                            primary: !win.codeSent
                            enabled: backend.busy === "" && win.serverText.length > 0 && resetEmail.text.indexOf("@") > 0
                            onClicked: backend.resetRequest(win.serverText, resetEmail.text)
                        }
                        HButton {
                            visible: win.codeSent
                            text: "Imposta la password"
                            enabled: backend.busy === "" && code.text.length === 6 && newPw.text.length >= 8 && newPw.text === newPw2.text
                            onClicked: backend.resetConfirm(win.serverText, resetEmail.text, code.text, newPw.text, logoutAll.checked)
                        }
                    }
                }

                // =================== con accesso ===================

                Card {
                    visible: backend.logged && backend.welcome
                    Title { text: "Fatto! Il tuo Horizon Account è pronto su questo PC." }
                    Sub { text: "Trovi queste impostazioni in Impostazioni → Sistema → Horizon Account." }
                }

                Card {
                    visible: backend.logged && backend.error !== ""
                    Text { text: "⚠ " + backend.error; color: Theme.warn; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                    HButton { text: "Riprova"; primary: false; onClicked: backend.reload() }
                }

                Card {   // profilo
                    visible: backend.logged
                    Title { text: "Profilo" }
                    Sub { text: "Nome e foto compaiono nella schermata di accesso e nel menu Start di tutti i PC dove usi questo account." }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 18
                        ColumnLayout {
                            spacing: 6
                            Avatar { size: 84 }
                            Link { Layout.alignment: Qt.AlignHCenter; label: "Cambia"; onClicked: photoDialog.open() }
                            Link { visible: backend.photo !== ""; Layout.alignment: Qt.AlignHCenter; label: "Togli"; onClicked: backend.setPhoto("") }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 8
                            Text { text: "Nome"; color: Theme.sub; font.pixelSize: 13 }
                            RowLayout {
                                Layout.fillWidth: true; spacing: 10
                                Field { id: nameField; text: backend.name; placeholderText: "Come ti chiami?"; onAccepted: saveName.clicked() }
                                HButton { id: saveName; text: "Salva"; enabled: backend.busy === "" && nameField.text !== backend.name; onClicked: backend.setName(nameField.text) }
                            }
                        }
                    }
                }

                Card {   // sincronizzazione
                    visible: backend.logged
                    RowLayout {
                        Layout.fillWidth: true
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 4
                            Title { text: "Sincronizza le impostazioni" }
                            Sub { text: "Tema dei colori, colore di accento, icone, puntatore e sfondo uguali su tutti i tuoi PC Horizon. Su un PC appena collegato arrivano quelle dell'account." }
                        }
                        Switch { checked: backend.sync; onToggled: backend.sync = checked }
                    }
                }

                Card {   // funzioni
                    visible: backend.logged
                    Title { text: "Cosa usa Horizon Account" }
                    Repeater {
                        model: [["📱", "Horizon Workspace", "iPhone e Apple Watch dell'account trovano questo PC e lo comandano anche fuori casa.", "horizon-workspace"],
                                ["🖥", "Horizon Kinect", "Quando lo schermo condiviso è acceso, gli altri PC dell'account lo trovano da soli.", "horizon-kinect"],
                                ["🔒", "Cassaforte", backend.mail ? "Recupero della password con un codice via email (attivalo nella Cassaforte)." : "Il recupero via email non è disponibile: il server non può mandare email.", "horizon-vault"]]
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true; spacing: 12
                            Text { text: modelData[0]; font.pixelSize: 22 }
                            ColumnLayout {
                                spacing: 1; Layout.fillWidth: true
                                Text { text: modelData[1]; color: Theme.text; font.pixelSize: 14; font.bold: true }
                                Text { text: modelData[2]; color: Theme.sub; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            }
                            HButton { text: "Apri"; primary: false; onClicked: backend.launch(modelData[3]) }
                        }
                    }
                }

                Card {   // dispositivi
                    visible: backend.logged
                    Title { text: "Dispositivi collegati" }
                    Repeater {
                        model: backend.devices
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true; spacing: 12
                            Text { text: modelData.kind === "pc" ? "🖥" : modelData.kind === "watch" ? "⌚" : modelData.kind === "tablet" ? "📲" : "📱"; font.pixelSize: 22 }
                            ColumnLayout {
                                spacing: 1; Layout.fillWidth: true
                                Text { text: modelData.name + (modelData.this ? " (questo PC)" : ""); color: Theme.text; font.pixelSize: 14; font.bold: modelData.this }
                                Text {
                                    color: Theme.dim; font.pixelSize: 12
                                    text: "Ultimo contatto: " + new Date(modelData.last_seen * 1000).toLocaleString(Qt.locale("it_IT"), "d MMMM yyyy, HH:mm")
                                }
                            }
                            HButton { visible: !modelData.this; text: "Togli"; primary: false; enabled: backend.busy === ""; onClicked: backend.removeDevice(modelData.id) }
                        }
                    }
                }

                Card {   // account
                    visible: backend.logged
                    Title { text: "Account" }
                    Text { text: backend.email; color: Theme.text; font.pixelSize: 14 }
                    Text { text: "Server: " + backend.server; color: Theme.dim; font.pixelSize: 12 }
                    RowLayout {
                        spacing: 10
                        HButton { text: pwBox.visible ? "Annulla" : "Cambia la password"; primary: false; onClicked: pwBox.visible = !pwBox.visible }
                        HButton { text: "Esci da questo PC"; primary: false; enabled: backend.busy === ""; onClicked: backend.logout() }
                    }
                    ColumnLayout {
                        id: pwBox; visible: false; spacing: 8; Layout.fillWidth: true
                        Field { id: oldPw; placeholderText: "Password attuale"; echoMode: TextInput.Password }
                        Field { id: newPwA; placeholderText: "Nuova password (almeno 8 caratteri)"; echoMode: TextInput.Password }
                        Field { id: newPwB; placeholderText: "Ripeti la nuova password"; echoMode: TextInput.Password }
                        HButton {
                            Layout.alignment: Qt.AlignRight; text: "Salva la nuova password"
                            enabled: backend.busy === "" && oldPw.text.length > 0 && newPwA.text.length >= 8 && newPwA.text === newPwB.text
                            onClicked: { backend.changePassword(oldPw.text, newPwA.text); newPwA.text = ""; newPwB.text = ""; pwBox.visible = false }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border; Layout.topMargin: 6 }
                    Link { label: delBox.visible ? "Annulla" : "Elimina l'account…"; onClicked: delBox.visible = !delBox.visible }
                    ColumnLayout {
                        id: delBox; visible: false; spacing: 8; Layout.fillWidth: true
                        Sub { color: Theme.bad; text: "L'account viene cancellato dal server con i dispositivi, le impostazioni sincronizzate e il recupero delle Cassaforti. I file sui PC restano." }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 10
                            Field { id: delPw; placeholderText: "Password dell'account"; echoMode: TextInput.Password }
                            HButton { text: "Elimina"; tint: Theme.bad; enabled: backend.busy === "" && delPw.text.length > 0; onClicked: backend.deleteAccount(delPw.text) }
                        }
                    }
                }
            }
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
