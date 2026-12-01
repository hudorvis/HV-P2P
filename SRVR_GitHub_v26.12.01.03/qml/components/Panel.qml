import QtQuick 2.15
Rectangle {
    color: "#171c20"
    border.color: "#4a4f52"
    border.width: 1
    radius: 5
    gradient: Gradient {
        GradientStop { position: 0; color: "#20282d" }
        GradientStop { position: 0.46; color: "#1a2126" }
        GradientStop { position: 1; color: "#171c20" }
    }
}
