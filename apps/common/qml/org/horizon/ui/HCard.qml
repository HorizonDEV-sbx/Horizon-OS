// Card con angoli arrotondati, evidenziazione al passaggio del mouse e animazione d'ingresso
import QtQuick

Rectangle {
    id: card
    property int order: 0          // ritardo dell'ingresso (in passi di 60 ms)
    property bool hoverable: false
    property alias hovered: hover.hovered
    radius: Theme.radius
    color: hoverable && hover.hovered ? Theme.cardHover : Theme.card
    border.color: Theme.border
    border.width: 1
    Behavior on color { ColorAnimation { duration: 150 } }

    HoverHandler { id: hover; enabled: card.hoverable }

    opacity: 0
    transform: Translate { id: shift; y: 24 }
    Component.onCompleted: intro.start()
    SequentialAnimation {
        id: intro
        PauseAnimation { duration: 60 * card.order }
        ParallelAnimation {
            NumberAnimation { target: card; property: "opacity"; to: 1; duration: 380; easing.type: Easing.OutCubic }
            NumberAnimation { target: shift; property: "y"; to: 0; duration: 450; easing.type: Easing.OutCubic }
        }
    }
}
