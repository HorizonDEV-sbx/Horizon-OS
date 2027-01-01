import QtQuick
import org.kde.layershell as LayerShell
import org.horizon.shell

Window {
    id: w
    visible: true
    color: "#0a1c26"
    width: screen.width; height: screen.height
    LayerShell.Window.scope: "desktop"
    LayerShell.Window.layer: LayerShell.Window.LayerBackground
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    Landscape { anchors.fill: parent; hour: Theme.hour; tint: Theme.tint; seaHeight: Theme.sea }
}
