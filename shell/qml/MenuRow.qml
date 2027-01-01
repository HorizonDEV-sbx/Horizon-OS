import QtQuick
Press {
    property alias text: t.text
    name: text
    width: parent ? parent.width : 0; height: visible ? 38 : 0; radius: 12
    Txt { id: t; anchors.verticalCenter: parent.verticalCenter; x: 12; width: parent.width - 24 }
}
