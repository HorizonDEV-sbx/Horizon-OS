// Icone della barra e dei pannelli: tratti disegnati, stesso stile delle icone delle app
import QtQuick
import QtQuick.Shapes
Item {
    id: g
    property string path
    property color color: Theme.ink
    property real size: 18
    width: size; height: size
    Shape {
        width: 24; height: 24
        scale: g.size / 24; transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: g.color; strokeWidth: 2; fillColor: "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            PathSvg { path: g.path }
        }
    }
}
