// Lo que se ve mientras carga el escritorio.
import QtQuick

Rectangle {
    id: raiz
    color: "#0d1118"
    property int stage

    Column {
        anchors.centerIn: parent
        spacing: raiz.height * 0.03
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "StudioAV-OS"
            color: "#eff3f8"
            font { family: "Noto Sans"; pixelSize: raiz.height * 0.045; weight: Font.DemiBold }
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: raiz.height * 0.3; height: 3; radius: 1.5
            color: "#222b38"
            Rectangle {
                height: parent.height; radius: parent.radius
                width: parent.width * Math.min(1, raiz.stage / 6)
                color: "#3a8fc9"
                Behavior on width { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
            }
        }
    }
}
