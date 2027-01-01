// Notifiche, indicatori e benvenuto solo sullo schermo principale
import QtQuick
import QtQml
Instantiator {
    id: l
    property bool on: true
    required property var screen
    active: on
    model: 1
    delegate: QtObject {
        readonly property Toasts toasts: Toasts { screen: l.screen }
        readonly property Welcome welcome: Welcome { screen: l.screen }
    }
}
