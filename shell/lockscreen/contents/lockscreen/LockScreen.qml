// Schermata di blocco: il paesaggio all'ora giusta, l'orologio e, appena si tocca qualcosa, la password.
// Se questo file avesse un errore, kscreenlocker mostra la sua schermata di riserva: non si resta mai chiusi fuori.
import QtQuick
import QtQuick.Controls.Basic as C
import org.horizon.sky

Item {
    id: root
    // Nomi che kscreenlocker cerca
    property bool debug: false
    property string notification
    property bool viewVisible: false
    property bool suspendToRamSupported: false
    property bool suspendToDiskSupported: false
    signal clearPassword()
    signal notificationRepeated()
    signal suspendToDisk()
    signal suspendToRam()
    implicitWidth: 800; implicitHeight: 600

    readonly property bool calm: Conf.motion === "leggere"
    readonly property int ms: calm ? 130 : Conf.motion === "spettacolari" ? 620 : 340
    readonly property color accent: ({ azzurro: "#2fb4e4", viola: "#cc4df0", grafite: "#d3d8de" })[Conf.tint]
    readonly property color deep: ({ azzurro: "#0c1921", viola: "#180c21", grafite: "#15181c" })[Conf.tint]
    readonly property color ink: "#f4f8fb"
    property bool asking: false            // password visibile
    property bool wait: false              // pausa dopo un errore
    property date now: new Date()
    function wake() { asking = true; idle.restart(); pw.forceActiveFocus(); authenticator.startAuthenticating() }

    Timer { interval: 1000; running: true; repeat: true; onTriggered: if (new Date().getMinutes() !== root.now.getMinutes()) root.now = new Date() }
    Timer { id: idle; interval: 15000; onTriggered: if (pw.text === "") root.asking = false }
    Timer { id: pause; interval: 2500; onTriggered: { root.wait = false; root.notification = ""; pw.text = ""; authenticator.startAuthenticating(); pw.forceActiveFocus() } }
    onClearPassword: pw.text = ""

    Connections {
        target: authenticator
        function onFailed(kind) {
            if (kind !== 0) return;        // impronta o altro: la password resta disponibile
            root.notification = qsTr("Password sbagliata");
            root.wait = true; pause.restart();
            if (!root.calm) shake.restart();
        }
        function onSucceeded() { if (authenticator.hadPrompt) Qt.quit(); else { root.asking = true; unlock.visible = true; unlock.forceActiveFocus() } }
        function onInfoMessageChanged() { if (authenticator.infoMessage) root.notification = authenticator.infoMessage }
        function onErrorMessageChanged() { if (authenticator.errorMessage) root.notification = authenticator.errorMessage }
        function onPromptForSecretChanged() { pw.forceActiveFocus() }
    }

    Landscape {
        anchors.fill: parent
        seaHeight: Math.round(parent.height * .16)
        tint: Conf.tint
        hour: Conf.hour >= 0 ? Conf.hour : root.now.getHours() + root.now.getMinutes() / 60
    }
    Rectangle { anchors.fill: parent; color: root.deep; opacity: root.asking ? .45 : .12; Behavior on opacity { NumberAnimation { duration: root.ms } } }
    MouseArea { anchors.fill: parent; hoverEnabled: true; property point p; onPositionChanged: e => { if (p.x && Math.abs(e.x - p.x) + Math.abs(e.y - p.y) > 12) root.wake(); p = Qt.point(e.x, e.y) } onClicked: root.wake() }
    Keys.onPressed: e => { if (e.key !== Qt.Key_Escape) root.wake() }
    focus: true

    Column {
        id: clock
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.height * (root.asking ? .14 : .22)
        Behavior on y { NumberAnimation { duration: root.ms * 1.2; easing.type: Easing.OutCubic } }
        Text { anchors.horizontalCenter: parent.horizontalCenter; text: Qt.formatTime(root.now, "HH:mm"); color: root.ink; font.family: "Noto Sans"; font.pixelSize: Math.min(132, root.height * .16); font.weight: Font.Bold; style: Text.Raised; styleColor: Qt.rgba(0, 0, 0, .25) }
        Text { anchors.horizontalCenter: parent.horizontalCenter; text: { const s = root.now.toLocaleDateString(Qt.locale(), "dddd d MMMM"); return s.charAt(0).toUpperCase() + s.slice(1) } color: root.ink; font.family: "Noto Sans"; font.pixelSize: 20; font.weight: Font.DemiBold; style: Text.Raised; styleColor: Qt.rgba(0, 0, 0, .25) }
    }

    Rectangle {
        id: card
        property real shift: 0
        width: Math.min(380, root.width - 32); height: 176; radius: 24
        x: (root.width - width) / 2 + shift
        y: root.height * .5 + (root.asking || root.calm ? 0 : 60)
        opacity: root.asking ? 1 : 0; visible: opacity > 0
        color: Qt.alpha(root.deep, .72); border.width: 1; border.color: Qt.rgba(1, 1, 1, .16)
        Behavior on opacity { NumberAnimation { duration: root.ms } }
        Behavior on y { NumberAnimation { duration: root.ms * 1.2; easing.type: Easing.OutCubic } }
        SequentialAnimation { id: shake; loops: 2; NumberAnimation { target: card; property: "shift"; to: 12; duration: 55 } NumberAnimation { target: card; property: "shift"; to: -12; duration: 90 } NumberAnimation { target: card; property: "shift"; to: 0; duration: 55 } }
        Text { x: 24; y: 20; width: parent.width - 48; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: kscreenlocker_userName; color: root.ink; font.family: "Noto Sans"; font.pixelSize: 19; font.weight: Font.Bold }
        C.TextField {
            id: pw
            visible: !unlock.visible
            x: 24; y: 62; width: parent.width - 48; height: 48; leftPadding: 18; rightPadding: 54
            enabled: !root.wait; echoMode: TextInput.Password; inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
            placeholderText: qsTr("Password"); placeholderTextColor: "#c9d9e3"; color: root.ink
            font.family: "Noto Sans"; font.pixelSize: 16; selectionColor: root.accent
            background: Rectangle { radius: 24; color: Qt.rgba(1, 1, 1, .1); border.width: pw.activeFocus ? 2 : 1; border.color: pw.activeFocus ? root.accent : Qt.rgba(1, 1, 1, .2) }
            onTextEdited: idle.restart()
            onAccepted: send()
            function send() { if (!root.wait) authenticator.respond(text) }
            Keys.onEscapePressed: { text = ""; root.asking = false; root.forceActiveFocus() }
            Rectangle {
                anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                width: 36; height: 36; radius: 18; color: root.accent
                Accessible.role: Accessible.Button; Accessible.name: qsTr("Sblocca")
                Text { anchors.centerIn: parent; text: "→"; color: root.deep; font.pixelSize: 18; font.weight: Font.Bold }
                MouseArea { anchors.fill: parent; onClicked: pw.send() }
            }
        }
        Rectangle {
            id: unlock
            visible: false
            x: 24; y: 62; width: parent.width - 48; height: 48; radius: 24; color: root.accent
            Keys.onReturnPressed: Qt.quit()
            Text { anchors.centerIn: parent; text: qsTr("Sblocca"); color: root.deep; font.family: "Noto Sans"; font.pixelSize: 16; font.weight: Font.Bold }
            MouseArea { anchors.fill: parent; onClicked: Qt.quit() }
        }
        Text { x: 24; y: 124; width: parent.width - 48; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; maximumLineCount: 2; text: root.notification; color: "#ffde59"; font.family: "Noto Sans"; font.pixelSize: 14; font.weight: Font.DemiBold }
    }
    onViewVisibleChanged: if (viewVisible) { now = new Date(); forceActiveFocus() }
}
