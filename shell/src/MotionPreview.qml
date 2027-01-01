// Scenetta di un livello di animazione: un piccolo desktop dove una finestra si apre e si riduce come farà davvero.
// Si usa nella scelta del primo avvio e nelle Impostazioni.
import QtQuick
import org.horizon.sky

Item {
    id: s
    property string level: "ricche"        // leggere, ricche, spettacolari
    property string tint: "azzurro"
    property bool playing: true
    property real radius: 14
    property color corner: "#0c1921"       // colore dietro agli angoli arrotondati
    readonly property bool calm: level === "leggere"
    readonly property bool big: level === "spettacolari"
    readonly property real u: width / 200
    readonly property real line: height * .84
    property real k: 0                     // 0 finestra nel dock, 1 aperta
    property real wave: 0
    clip: true

    Landscape { id: land; anchors.fill: parent; hour: 18.2; tint: s.tint; seaHeight: s.height - s.line }
    Rectangle {   // riflesso: solo nelle spettacolari
        visible: s.big; width: s.width * .9; height: width; radius: width / 2; x: (s.width - width) / 2; y: s.line - height / 2
        opacity: .12 + .3 * Math.sin(Math.min(1, s.k) * Math.PI); color: "#ffde59"
    }

    // Scia: le posizioni precedenti della finestra, per far vedere il movimento anche da fermo
    Repeater {
        model: s.calm ? 0 : s.big ? 4 : 2
        Win { required property int index; ghost: true; k: Math.max(0, s.k - (index + 1) * (s.big ? .16 : .13)); opacity: s.k > .02 && s.k < .98 ? (s.big ? .34 : .24) - index * .07 : 0 }
    }
    Win { k: s.k; opacity: s.calm ? s.k : 1 }

    component Win: Rectangle {
        id: win
        property real k
        property bool ghost: false
        readonly property real drop: s.calm ? 0 : 1 - k
        width: s.width * .5 * (1 - drop * (s.big ? .72 : .5)); height: s.height * .44 * (1 - drop * (s.big ? .35 : .5))
        x: (s.width - width) / 2 + (s.big ? Math.sin(k * Math.PI) * s.width * .07 : 0)
        y: s.height * .2 + drop * (s.line - s.height * .2 + 4)
        rotation: s.big ? Math.sin(k * Math.PI) * 7 : 0
        scale: s.calm ? .96 + .04 * k : 1
        radius: 5 * s.u; antialiasing: true
        color: ghost ? "#ffffff" : s.calm ? "#1b2c38" : "#d91b2c38"
        border.width: 1; border.color: ghost ? "#90ffffff" : "#70ffffff"
        Row { visible: !win.ghost; x: 5 * s.u; y: 4 * s.u; spacing: 2.5 * s.u; Repeater { model: ["#ff6a5f", "#ffc145", "#3fcf6a"]; Rectangle { required property string modelData; width: 4 * s.u; height: width; radius: width / 2; color: modelData } } }
        Column {
            visible: !win.ghost && win.height > 24 * s.u; x: 8 * s.u; y: 15 * s.u; spacing: 4 * s.u
            Repeater { model: [.8, .6, .7]; Rectangle { required property real modelData; width: (win.width - 16 * s.u) * modelData; height: 3.5 * s.u; radius: height / 2; color: "#5affffff" } }
        }
    }

    // Il mare copre la finestra che tramonta
    Landscape { visible: !s.calm; y: s.line; width: s.width; height: s.height - s.line; sea: true; sceneHeight: s.height; hour: 18.2; tint: s.tint; seaHeight: s.height - s.line }
    Rectangle { y: s.line - 1; width: s.width; height: Math.max(1, 1.2 * s.u); color: land.lineColor }

    // Dock: pieno nelle leggere, di vetro nelle altre
    Rectangle {
        id: dock
        anchors.horizontalCenter: parent.horizontalCenter
        y: s.line - height; width: 84 * s.u; height: 17 * s.u; topLeftRadius: 6 * s.u; topRightRadius: 6 * s.u
        color: s.calm ? "#0c1921" : "#700c1921"; border.width: s.calm ? 0 : 1; border.color: "#38ffffff"
        Row {
            x: 6 * s.u; spacing: 4 * s.u; height: parent.height
            Repeater {
                model: ["#f2a53c", "#2fb4e4", "#ffd95e", "#8b6cf0", "#4fc27a"]
                Rectangle {
                    required property string modelData
                    required property int index
                    width: 11.2 * s.u; height: width; radius: 3 * s.u; y: 3 * s.u; color: modelData
                    transformOrigin: Item.Bottom
                    scale: s.calm ? 1 : 1 + Math.max(0, 1 - Math.abs(s.wave - index) / 1.6) * (s.big ? .75 : .32)
                }
            }
        }
    }

    // Angoli arrotondati (un ritaglio vero costerebbe di più alla scheda video)
    Rectangle { anchors.fill: parent; anchors.margins: -s.radius; radius: s.radius * 2; color: "transparent"; border.width: s.radius; border.color: s.corner }

    SequentialAnimation {
        running: s.playing && s.visible; loops: Animation.Infinite
        onStopped: { s.k = 1; s.wave = -3 }
        PropertyAction { target: s; property: "k"; value: 0 }
        PropertyAction { target: s; property: "wave"; value: -3 }
        PauseAnimation { duration: 350 }
        NumberAnimation { target: s; property: "wave"; to: s.calm ? -3 : 2; duration: s.calm ? 1 : 600; easing.type: Easing.InOutQuad }
        NumberAnimation { target: s; property: "k"; to: 1; duration: s.calm ? 130 : s.big ? 1150 : 600; easing.type: s.calm ? Easing.OutQuad : Easing.OutBack; easing.overshoot: s.big ? 1.3 : .8 }
        PauseAnimation { duration: s.calm ? 2700 : s.big ? 1100 : 1650 }      // le tre scenette durano uguale e vanno insieme
        NumberAnimation { target: s; property: "k"; to: 0; duration: s.calm ? 130 : s.big ? 1150 : 600; easing.type: Easing.InOutCubic }
        NumberAnimation { target: s; property: "wave"; to: s.calm ? -3 : 8; duration: s.calm ? 1 : 600; easing.type: Easing.InOutQuad }
        PauseAnimation { duration: s.calm ? 2138 : s.big ? 500 : 1050 }
    }
}
