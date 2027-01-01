// Tutto ciò che sta su uno schermo
import QtQuick
import org.horizon.shell

QtObject {
    id: s
    required property var screen
    required property var tasks
    property bool primary: true
    property string open: ""              // pannello aperto: launcher, control, calendar, menu, "" nessuno
    function toggle(name) { open = open === name ? "" : name }
    readonly property Wallpaper wallpaper: Wallpaper { screen: s.screen }
    readonly property TopBar bar: TopBar { screen: s.screen; shell: s }
    readonly property Dock dock: Dock { screen: s.screen; shell: s }
    readonly property Panels panels: Panels { screen: s.screen; shell: s }
    readonly property Launchpad launchpad: Launchpad { screen: s.screen; shell: s }
    readonly property Loader_ extra: Loader_ { on: s.primary; screen: s.screen }
    readonly property Connections links: Connections {
        target: Desk
        enabled: s.primary
        function onLauncherRequested() { s.toggle("launcher") }
    }
}
