import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.horizon.ui

ApplicationWindow {
    id: win
    width: 760; height: 640
    minimumWidth: 560; minimumHeight: 560
    visible: true
    title: "Cassaforte"
    color: Theme.bg

    property string view: !backend.tools ? "tools" : !backend.exists ? "create" : backend.isOpen ? "open" : "locked"
    property bool showPw: false
    property bool codeSent: false

    Connections {
        target: backend
        function onMessage(m) { toast.text = m; toast.opacity = 1; toastTimer.restart() }
        function onDone(m) {
            pw1.text = ""; pw2.text = ""; unlockPw.text = ""; oldPw.text = ""; newPw.text = ""; newPw2.text = ""; changeBox.visible = false
            recPw.text = ""; recCode.text = ""; recNew.text = ""; recNew2.text = ""
            if (m !== "") { forgotBox.visible = false; win.codeSent = false }
        }
        function onCodeSent() { win.codeSent = true; recCode.forceActiveFocus() }
    }
    onViewChanged: if (view === "locked") unlockPw.forceActiveFocus()

    component PwField: TextField {
        id: f
        Layout.fillWidth: true
        implicitHeight: 46
        echoMode: win.showPw ? TextInput.Normal : TextInput.Password
        color: Theme.text; placeholderTextColor: Theme.dim; font.pixelSize: 16
        enabled: backend.busy === ""
        background: Rectangle { radius: 12; color: Theme.card; border.width: 1; border.color: f.activeFocus ? Theme.accent : Theme.border }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {   // intestazione
            Layout.fillWidth: true; Layout.preferredHeight: 190
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#133850" }
                GradientStop { position: 1; color: "#0b1a24" }
            }
            ColumnLayout {
                anchors.centerIn: parent; spacing: 10
                Rectangle {
                    Layout.alignment: Qt.AlignHCenter
                    width: 84; height: 84; radius: 24
                    color: win.view === "open" ? Theme.ok : Theme.accent
                    Behavior on color { ColorAnimation { duration: 250 } }
                    Text {
                        anchors.centerIn: parent; font.pixelSize: 40; color: "#fff"
                        text: win.view === "open" ? "🔓" : "🔒"
                    }
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    color: "#fff"; font.pixelSize: 26; font.bold: true
                    text: win.view === "open" ? "Cassaforte aperta"
                        : win.view === "locked" ? "Cassaforte chiusa"
                        : "Cassaforte"
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    color: Theme.sub; font.pixelSize: 14
                    text: backend.busy !== "" ? backend.busy + "…"
                        : win.view === "open" ? "I tuoi file riservati sono nella cartella " + backend.mount
                        : win.view === "locked" ? "Scrivi la password per vedere i tuoi file riservati"
                        : "Una cartella cifrata, protetta da password, per i file riservati"
                }
            }
        }

        Flickable {
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: col.implicitHeight + 48
            clip: true
            ColumnLayout {
                id: col
                x: 28; y: 24; width: parent.width - 56
                spacing: 16

                // --- manca gocryptfs ---
                HCard {
                    visible: win.view === "tools"
                    Layout.fillWidth: true; implicitHeight: 110
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 18; spacing: 10
                        Text { text: "Manca il componente gocryptfs: installalo dall'App Store."; color: Theme.warn; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                        HButton { text: "Apri l'App Store"; onClicked: backend.installTools() }
                    }
                }

                // --- creazione ---
                HCard {
                    visible: win.view === "create"
                    Layout.fillWidth: true; implicitHeight: createCol.implicitHeight + 40
                    ColumnLayout {
                        id: createCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 20; spacing: 12
                        Text { text: "Crea la tua Cassaforte"; color: Theme.text; font.pixelSize: 17; font.bold: true }
                        Text {
                            text: "Scegli una password di almeno " + backend.minLength + " caratteri. I file vengono cifrati sul disco: senza password nessuno può leggerli, neanche togliendo il disco dal PC."
                            color: Theme.sub; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }
                        PwField { id: pw1; placeholderText: "Password" }
                        PwField { id: pw2; placeholderText: "Ripeti la password"; onAccepted: createBtn.clicked() }
                        Text {
                            visible: pw2.text.length > 0 && pw1.text !== pw2.text
                            text: "Le due password non sono uguali"; color: Theme.bad; font.pixelSize: 13
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 6
                            CheckBox { id: recC; checked: backend.account !== ""; enabled: backend.account !== "" }
                            ColumnLayout {
                                spacing: 2; Layout.fillWidth: true
                                Text { text: "Recupero con Horizon Account"; color: Theme.text; font.pixelSize: 14; font.bold: true }
                                Text {
                                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.sub; font.pixelSize: 12
                                    text: backend.account !== ""
                                        ? "Se dimentichi la password, ti arriva un codice via email a " + backend.account + " per sceglierne una nuova. Il server dell'account custodisce solo metà della chiave: da solo non può aprire la Cassaforte."
                                        : "Accedi a Horizon Account per poter recuperare la Cassaforte se dimentichi la password."
                                }
                                Text {
                                    visible: backend.account === ""
                                    text: "<a href='#'>Apri Horizon Account</a>"; color: Theme.accent; linkColor: Theme.accent; font.pixelSize: 12
                                    onLinkActivated: backend.openAccount()
                                }
                            }
                        }
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: warnT.implicitHeight + 20; radius: 10
                            color: Qt.rgba(0.960, 0.640, 0.280, 0.12); border.color: Theme.warn
                            visible: !recC.checked
                            Text {
                                id: warnT
                                anchors.fill: parent; anchors.margins: 10; wrapMode: Text.WordWrap
                                color: Theme.warn; font.pixelSize: 13
                                text: "Importante: senza recupero, se dimentichi la password i file non si possono recuperare in nessun modo. Scrivila in un posto sicuro."
                            }
                        }
                        RowLayout {
                            CheckBox { id: showC; checked: win.showPw; onToggled: win.showPw = checked }
                            Text { text: "Mostra la password"; color: Theme.sub; font.pixelSize: 13 }
                            Item { Layout.fillWidth: true }
                            HButton {
                                id: createBtn
                                text: "Crea la Cassaforte"
                                enabled: backend.busy === "" && pw1.text.length >= backend.minLength && pw1.text === pw2.text
                                onClicked: backend.create(pw1.text, pw2.text, recC.checked)
                            }
                        }
                    }
                }

                // --- chiusa: sblocco ---
                HCard {
                    visible: win.view === "locked"
                    Layout.fillWidth: true; implicitHeight: lockCol.implicitHeight + 40
                    ColumnLayout {
                        id: lockCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 20; spacing: 12
                        Text { text: "Password"; color: Theme.text; font.pixelSize: 17; font.bold: true }
                        RowLayout {
                            spacing: 10
                            PwField { id: unlockPw; placeholderText: "Password della Cassaforte"; onAccepted: openBtn.clicked() }
                            HButton {
                                id: openBtn
                                text: "Apri"
                                enabled: backend.busy === "" && unlockPw.text.length > 0
                                onClicked: backend.unlock(unlockPw.text)
                            }
                        }
                        RowLayout {
                            CheckBox { checked: win.showPw; onToggled: win.showPw = checked }
                            Text { text: "Mostra la password"; color: Theme.sub; font.pixelSize: 13; Layout.fillWidth: true }
                            Text {
                                text: "<a href='#'>Password dimenticata?</a>"; color: Theme.accent; linkColor: Theme.accent; font.pixelSize: 13
                                onLinkActivated: forgotBox.visible = !forgotBox.visible
                            }
                        }
                        ColumnLayout {
                            id: forgotBox
                            visible: false
                            Layout.fillWidth: true; spacing: 10
                            Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
                            Text {
                                Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.sub; font.pixelSize: 13
                                text: !backend.recovery
                                    ? "Per questa Cassaforte il recupero con Horizon Account non è attivo: senza la password i file non si possono aprire."
                                    : backend.account === ""
                                    ? "Accedi a Horizon Account con " + backend.recoveryEmail + ", poi torna qui."
                                    : backend.account !== backend.recoveryEmail
                                    ? "Il recupero è legato all'account " + backend.recoveryEmail + ": accedi con quello."
                                    : "Ti mandiamo un codice a " + backend.recoveryEmail + ". Con il codice scegli una nuova password: i file restano come sono."
                            }
                            HButton {
                                visible: backend.recovery && backend.account === ""
                                text: "Apri Horizon Account"; primary: false; onClicked: backend.openAccount()
                            }
                            HButton {
                                visible: backend.recovery && backend.account !== "" && backend.account === backend.recoveryEmail
                                text: win.codeSent ? "Manda un altro codice" : "Mandami il codice"
                                primary: !win.codeSent
                                enabled: backend.busy === ""
                                onClicked: backend.sendRecovery()
                            }
                            ColumnLayout {
                                visible: win.codeSent
                                Layout.fillWidth: true; spacing: 10
                                PwField { id: recCode; placeholderText: "Codice di 6 cifre dell'email"; echoMode: TextInput.Normal; inputMethodHints: Qt.ImhDigitsOnly; maximumLength: 6 }
                                PwField { id: recNew; placeholderText: "Nuova password (almeno " + backend.minLength + " caratteri)" }
                                PwField { id: recNew2; placeholderText: "Ripeti la nuova password" }
                                HButton {
                                    Layout.alignment: Qt.AlignRight
                                    text: "Imposta la nuova password"
                                    enabled: backend.busy === "" && recCode.text.length === 6 && recNew.text.length >= backend.minLength && recNew.text === recNew2.text
                                    onClicked: backend.finishRecovery(recCode.text, recNew.text, recNew2.text)
                                }
                            }
                        }
                    }
                }

                // --- aperta ---
                HCard {
                    visible: win.view === "open"
                    Layout.fillWidth: true; implicitHeight: 96
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 20; spacing: 12
                        ColumnLayout {
                            spacing: 3; Layout.fillWidth: true
                            Text { text: "~/Cassaforte"; color: Theme.text; font.pixelSize: 17; font.bold: true }
                            Text { text: "Quello che metti qui viene cifrato da solo."; color: Theme.sub; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                        }
                        HButton { text: "Apri la cartella"; primary: false; onClicked: backend.openFolder() }
                        HButton { text: "Chiudi"; enabled: backend.busy === ""; onClicked: backend.lock() }
                    }
                }

                // --- chiusura automatica ---
                HCard {
                    visible: win.view === "locked" || win.view === "open"
                    Layout.fillWidth: true; implicitHeight: idleCol.implicitHeight + 36
                    ColumnLayout {
                        id: idleCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 10
                        Text { text: "Chiudi da sola se non la usi per"; color: Theme.text; font.pixelSize: 15; font.bold: true }
                        Flow {
                            Layout.fillWidth: true; spacing: 10
                            Repeater {
                                model: [{ m: 5, l: "5 minuti" }, { m: 15, l: "15 minuti" }, { m: 60, l: "1 ora" }, { m: 0, l: "Mai" }]
                                delegate: Rectangle {
                                    required property var modelData
                                    width: il.implicitWidth + 32; height: 36; radius: 18
                                    color: backend.idle === modelData.m ? Theme.accentSoft : "transparent"
                                    border.width: 1; border.color: backend.idle === modelData.m ? Theme.accent : Theme.border
                                    Text { id: il; anchors.centerIn: parent; text: modelData.l; color: Theme.text; font.pixelSize: 13 }
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.idle = modelData.m }
                                }
                            }
                        }
                        Text {
                            text: win.view === "open" ? "Vale dalla prossima apertura." : "Si chiude comunque quando spegni il PC."
                            color: Theme.dim; font.pixelSize: 12
                        }
                    }
                }

                // --- recupero con Horizon Account ---
                HCard {
                    visible: win.view === "locked" || win.view === "open"
                    Layout.fillWidth: true; implicitHeight: recCol.implicitHeight + 36
                    ColumnLayout {
                        id: recCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 10
                        RowLayout {
                            Layout.fillWidth: true
                            ColumnLayout {
                                spacing: 3; Layout.fillWidth: true
                                Text { text: "Recupero con Horizon Account"; color: Theme.text; font.pixelSize: 15; font.bold: true }
                                Text {
                                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: backend.recovery ? Theme.ok : Theme.sub; font.pixelSize: 13
                                    text: backend.recovery ? "Attivo: il codice arriva a " + backend.recoveryEmail
                                        : backend.account !== "" ? "Spento: se dimentichi la password i file sono persi."
                                        : "Spento. Accedi a Horizon Account per attivarlo."
                                }
                            }
                            HButton {
                                visible: backend.recovery
                                text: "Spegni"; primary: false; enabled: backend.busy === ""
                                onClicked: backend.disableRecovery()
                            }
                            HButton {
                                visible: !backend.recovery && backend.account === ""
                                text: "Apri Horizon Account"; primary: false; onClicked: backend.openAccount()
                            }
                        }
                        RowLayout {
                            visible: !backend.recovery && backend.account !== ""
                            Layout.fillWidth: true; spacing: 10
                            PwField { id: recPw; placeholderText: "Password della Cassaforte"; onAccepted: recOn.clicked() }
                            HButton {
                                id: recOn
                                text: "Attiva"
                                enabled: backend.busy === "" && recPw.text.length > 0
                                onClicked: backend.enableRecovery(recPw.text)
                            }
                        }
                    }
                }

                // --- cambio password ---
                HCard {
                    visible: win.view === "locked" || win.view === "open"
                    Layout.fillWidth: true; implicitHeight: chCol.implicitHeight + 36
                    ColumnLayout {
                        id: chCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 18; spacing: 10
                        RowLayout {
                            Text { text: "Cambia la password"; color: Theme.text; font.pixelSize: 15; font.bold: true; Layout.fillWidth: true }
                            HButton { text: changeBox.visible ? "Annulla" : "Cambia"; primary: false; onClicked: changeBox.visible = !changeBox.visible }
                        }
                        ColumnLayout {
                            id: changeBox
                            visible: false
                            Layout.fillWidth: true; spacing: 10
                            PwField { id: oldPw; placeholderText: "Password attuale" }
                            PwField { id: newPw; placeholderText: "Nuova password (almeno " + backend.minLength + " caratteri)" }
                            PwField { id: newPw2; placeholderText: "Ripeti la nuova password" }
                            HButton {
                                Layout.alignment: Qt.AlignRight
                                text: "Salva la nuova password"
                                enabled: backend.busy === "" && oldPw.text.length > 0 && newPw.text.length >= backend.minLength && newPw.text === newPw2.text
                                onClicked: backend.changePassword(oldPw.text, newPw.text, newPw2.text)
                            }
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
