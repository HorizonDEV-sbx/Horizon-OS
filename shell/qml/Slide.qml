import QtQuick
import QtQuick.Controls.Basic as C
C.Slider {
    id: s
    property string path
    property string name
    Accessible.name: name
    leftPadding: 34; implicitHeight: 34
    Glyph { path: s.path; size: 20; anchors.verticalCenter: parent.verticalCenter }
    background: Rectangle {
        x: s.leftPadding; y: (s.height - height) / 2; width: s.availableWidth; height: 8; radius: 4; color: Qt.rgba(1, 1, 1, .22)
        Rectangle { width: Math.max(8, s.visualPosition * (parent.width - 20) + 10); height: 8; radius: 4; color: Theme.accent }
    }
    handle: Rectangle {
        x: s.leftPadding + s.visualPosition * (s.availableWidth - width); y: (s.height - height) / 2
        width: 20; height: 20; radius: 10; color: Theme.sun; scale: s.pressed ? 1.2 : 1
        Behavior on scale { NumberAnimation { duration: Theme.ms / 2; easing.type: Theme.springy } }
    }
}
