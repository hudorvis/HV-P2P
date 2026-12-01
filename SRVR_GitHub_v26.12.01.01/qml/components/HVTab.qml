import QtQuick 2.15
import QtQuick.Controls 2.15
Button {
    id: root
    property bool selected: false
    property color accent: "#63d84e"
    implicitHeight: 34
    padding: 0
    hoverEnabled: true
    font.family: "Helvetica Neue"
    font.pixelSize: 13
    contentItem: Text {
        text: root.text
        color: root.selected ? root.accent : "#e5e8e7"
        font: root.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
    background: Item {
        Rectangle {
            anchors.fill: parent
            radius: 4
            border.width: 1
            border.color: root.selected ? root.accent : "#4a4f52"
            gradient: Gradient {
                GradientStop { position: 0; color: root.selected ? "#2a3b40" : root.hovered ? "#343e44" : "#293136" }
                GradientStop { position: 0.46; color: root.selected ? "#233137" : "#1d2429" }
                GradientStop { position: 1; color: root.selected ? "#1f2b2f" : "#171c20" }
            }
        }
        Rectangle { visible: root.selected; height: 2; anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; color: root.accent }
    }
}
