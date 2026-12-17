import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import "components"
import "pages"

Pane {
    id: window
    padding: 0
    font.family: "Helvetica Neue"

    property color bg: "#0f1316"
    property color panel: "#171c20"
    property color panel2: "#1a1f23"
    property color border: "#4a4f52"
    property color fg: "#f0f2f1"
    property color muted: "#aeb4b1"
    property color green: "#63d84e"
    property color blue: "#26d5ff"
    property color lime: "#72ed21"
    property color red: "#ef5757"
    required property SrvrNavigation navigation
    readonly property int page: navigation.page
    readonly property int shortcutTab: navigation.shortcutTab
    property bool tracksMonitorHistory: true
    property var webShare: null
    property bool useNativeConfigDialogs: false
    readonly property var runCableProfile: window.page===0?backend.cableProfile:[]
    property string pendingShortcutAction: ""
    property int shortcutConfirmRemaining: 0
    property real s: Math.min(width/1672, height/941)

    function f(v) { return Math.max(1, v*s) }
    function changePage(i) {
        // Commit fields in every open view before hiding the shared page.
        navigation.commitEdits()
        if (i === 1 && page !== 1)
            backend.beginSetupEdit()
        if (i === 2 && page !== 2)
            backend.beginFreeDEdit()
        navigation.page = i
    }
    function changeShortcutTab(i) {
        navigation.commitEdits()
        navigation.shortcutTab = i
    }
    function cancelShortcutConfirm() {
        pendingShortcutAction = ""
        shortcutConfirmRemaining = 0
        shortcutConfirmTimer.stop()
    }
    function shortcutActionText(key, normalText) {
        return pendingShortcutAction === key ? "Confirm? " + shortcutConfirmRemaining + "s" : normalText
    }
    function executeShortcutAction(key) {
        var parts = String(key).split(":")
        if (parts.length < 3) return
        const browser = window.webShare ? window.webShare.inputViewer() : ""
        if (parts[0] === "preset") {
            var pi = parseInt(parts[2])
            if (parts[1] === "save") backend.savePreset(pi)
            else if (parts[1] === "recall") backend.recallPreset(pi, browser)
        } else if (parts[0] === "limit") {
            var which = parts[2]
            if (parts[1] === "save") backend.saveLimit(which)
            else if (parts[1] === "recall") backend.recallLimit(which, browser)
            else if (parts[1] === "slip") backend.slipLimit(which)
        }
    }
    function requestShortcutAction(key) {
        if (pendingShortcutAction === key) {
            cancelShortcutConfirm()
            executeShortcutAction(key)
            return
        }
        pendingShortcutAction = key
        shortcutConfirmRemaining = 5
        shortcutConfirmTimer.restart()
    }
    function indexOfValue(list, value) {
        for (var i=0; i<list.length; ++i) if (String(list[i]) === String(value)) return i
        return 0
    }

    Item { id: editCommitSink; width: 0; height: 0; x: -10; y: -10 }
    Connections {
        target: window.navigation
        function onCommitEdits() {
            editCommitSink.forceActiveFocus()
            window.cancelShortcutConfirm()
        }
    }
    Timer {
        id: shortcutConfirmTimer
        interval: 1000
        repeat: true
        onTriggered: {
            shortcutConfirmRemaining -= 1
            if (shortcutConfirmRemaining <= 0) cancelShortcutConfirm()
        }
    }

    background: Rectangle {
        color: window.bg
        gradient: Gradient {
            GradientStop { position: 0; color: "#141b20" }
            GradientStop { position: 1; color: "#0f1316" }
        }
    }

    Column {
        anchors.fill: parent
        spacing: f(8)
        topPadding: f(14); leftPadding: f(14); rightPadding: f(14); bottomPadding: f(10)

        // -------------------- LOCKED SHARED SHELL --------------------
        Item {
            width: parent.width-parent.leftPadding-parent.rightPadding
            height: f(62)
            Row {
                anchors.fill: parent; spacing: f(10)
                Item {
                    width:f(360); height:parent.height
                    Rectangle {
                        x:f(4); y:f(1); width:f(78); height:f(54); radius:f(10)
                        color:"transparent"; border.color:green; border.width:1
                        Text { anchors.centerIn:parent; text:"HV P2P\nSRVR"; color:fg; font.pixelSize:f(19); horizontalAlignment:Text.AlignHCenter; lineHeight:.78 }
                    }

                }
                ConnectionCard { width:(parent.width-f(360)-f(170)-f(40))/3; height:parent.height; title:"CTRL"; active:backend.ctrlConnected; line1:backend.ctrlConnected?"Connected":"Disconnected"; line2:backend.ctrlIp }
                ConnectionCard { width:(parent.width-f(360)-f(170)-f(40))/3; height:parent.height; title:"W1P"; active:backend.w1pConnected; line1:backend.w1pConnected?"Connected":"Disconnected"; line2:backend.w1pIp }
                ConnectionCard { width:(parent.width-f(360)-f(170)-f(40))/3; height:parent.height; title:"Free-D"; active:backend.freeDActive; line1:backend.freeDActive?"Active":"Inactive"; line2:Number(backend.freeDFps).toFixed(3)+" fps" }
                Item { width:f(170); height:parent.height; Text { anchors.centerIn:parent; text:"v"+appVersion; color:"#c8cdcb"; font.pixelSize:f(13) } }
            }
        }

        Rectangle {
            id: safetyBanner
            objectName: "srvrSafetyBanner"
            width:parent.width-parent.leftPadding-parent.rightPadding; height:f(48); radius:f(5)
            readonly property int statusLevel: backend.systemStatusLevel
            color:statusLevel===0?"#16331a":(statusLevel===1?"#3a3216":"#3a1619")
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.lighter(safetyBanner.color, 1.22) }
                GradientStop { position: 1; color: Qt.darker(safetyBanner.color, 1.18) }
            }
            border.color:statusLevel===0?"#34783b":(statusLevel===1?"#8d7b32":"#8b3b42"); border.width:1
            Text { anchors.centerIn:parent; text:backend.bannerText; color:parent.statusLevel===0?green:(parent.statusLevel===1?"#e7c94a":red); font.pixelSize:f(25); font.letterSpacing:f(1.4); font.weight:Font.Medium }
            MouseArea { anchors.fill:parent; cursorShape:Qt.PointingHandCursor; onClicked:backend.toggleSrvrEStop() }
        }

        Rectangle {
            width:parent.width-parent.leftPadding-parent.rightPadding; height:f(50); radius:f(5); color:panel; border.color:border
            Row {
                anchors.fill:parent
                Repeater {
                    id: mainTabs
                    model:["▷  Run","⚙  Setup","⌖  Free-D","⌁  Monitoring"]
                    Item {
                        objectName: "mainTab" + index
                        width:parent.width/mainTabs.count; height:parent.height
                        Rectangle {
                            anchors.fill: parent
                            gradient: Gradient {
                                GradientStop { position: 0; color: window.page===index ? "#2a3b40" : navMouse.containsMouse ? "#343e44" : "#293136" }
                                GradientStop { position: 0.46; color: window.page===index ? "#233137" : "#1d2429" }
                                GradientStop { position: 1; color: window.page===index ? "#1f2b2f" : "#171c20" }
                            }
                        }
                        Rectangle { visible:window.page===index; anchors.left:parent.left; anchors.right:parent.right; anchors.bottom:parent.bottom; height:f(2); color:blue }
                        Rectangle { visible:index>0; width:1; height:parent.height-f(10); anchors.left:parent.left; anchors.verticalCenter:parent.verticalCenter; color:"#3c4246" }
                        Text { anchors.centerIn:parent; text:modelData; color:window.page===index?blue:fg; font.pixelSize:f(17) }
                        MouseArea { id:navMouse; anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:window.changePage(index) }
                    }
                }
            }
        }

        Item {
            width:parent.width-parent.leftPadding-parent.rightPadding
            height:parent.height-f(62+48+50+8*5+44)-parent.topPadding-parent.bottomPadding

            // -------------------- RUN --------------------
            Item {
                anchors.fill:parent; visible:window.page===0
                Column {
                    anchors.fill:parent; spacing:f(8)
                    // Run and Free-D now use the exact same calculated cable profile.
                    // Run overlays Presets/REF/Skate; Free-D overlays P1..P5 geometry.
                    Panel { width:parent.width; height:(parent.height-f(16)-f(252))*0.50; SpanDiagram { anchors.fill:parent; title:"Top View"; subtitle:"X (Tracking) / Z (Offset)"; cableProfile:window.runCableProfile; currentPosition:backend.position-backend.nearLimit; currentFraction:backend.positionFraction; nearLimit:0; farLimit:backend.farLimit-backend.nearLimit; refPoint:backend.refPoint-backend.nearLimit; refFraction:backend.refFraction; presets:backend.presets; showPresets:true; showGeometryPoints:false; showSkate:true; showReference:true; nearRamp:backend.nearRampDistance; farRamp:backend.farRampDistance; nearRampFraction:backend.nearRampFraction; farRampFraction:backend.farRampFraction } }
                    Panel { width:parent.width; height:(parent.height-f(16)-f(252))*0.50; SpanDiagram { anchors.fill:parent; title:"Side View"; subtitle:"X (Tracking) / Y (Sag)"; sideView:true; cableProfile:window.runCableProfile; currentPosition:backend.position-backend.nearLimit; currentFraction:backend.positionFraction; nearLimit:0; farLimit:backend.farLimit-backend.nearLimit; refPoint:backend.refPoint-backend.nearLimit; refFraction:backend.refFraction; presets:backend.presets; showPresets:true; showGeometryPoints:false; showSkate:true; showReference:true; nearRamp:backend.nearRampDistance; farRamp:backend.farRampDistance; nearRampFraction:backend.nearRampFraction; farRampFraction:backend.farRampFraction } }

                    Item {
                        id:runPanels
                        width:parent.width; height:f(252)
                        property real gaps:f(8)*3
                        property real avail:width-gaps
                        Row {
                            anchors.fill:parent; spacing:f(8)

                            // Fixed mathematical split: Drive 20 / Speed 25 / Position 25 / Shortcuts 30.
                            Panel {
                                width:runPanels.avail*0.20; height:parent.height
                                Column {
                                    anchors.fill:parent; anchors.margins:f(20); spacing:f(10)
                                    Text { text:"⚙  DRIVE"; color:blue; font.pixelSize:f(19); font.weight:Font.Medium }
                                    Item { width:parent.width; height:f(45); Text{anchors.left:parent.left;anchors.verticalCenter:parent.verticalCenter;text:"Drive Mode";color:fg;font.pixelSize:f(14)} Text{anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;text:backend.driveModeName;color:fg;font.pixelSize:f(15)} Rectangle{anchors.bottom:parent.bottom;width:parent.width;height:1;color:"#31383b"} }
                                    Item { width:parent.width; height:f(45); Text{anchors.left:parent.left;anchors.verticalCenter:parent.verticalCenter;text:"Acceleration Mode";color:fg;font.pixelSize:f(14)} Text{anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;text:backend.accelerationMode;color:fg;font.pixelSize:f(15)} Rectangle{anchors.bottom:parent.bottom;width:parent.width;height:1;color:"#31383b"} }
                                    Item { width:parent.width; height:f(45); Text{anchors.left:parent.left;anchors.verticalCenter:parent.verticalCenter;text:"Battery Change Mode";color:fg;font.pixelSize:f(14)} Text{anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;text:backend.batteryChange?"On":"Off";color:fg;font.pixelSize:f(15)} }
                                }
                            }

                            Panel {
                                width:runPanels.avail*0.25; height:parent.height
                                Column {
                                    anchors.fill:parent; anchors.margins:f(20); spacing:f(14)
                                    Text { text:"◴  SPEED"; color:blue; font.pixelSize:f(19); font.weight:Font.Medium }
                                    Row {
                                        width:parent.width; height:f(150)
                                        Item { width:parent.width/2; height:parent.height; Text{x:0;y:f(9);text:"CURRENT SPEED";color:muted;font.pixelSize:f(12)} Text{x:0;y:f(48);text:Number(backend.currentSpeed).toFixed(1);color:fg;font.pixelSize:f(31)} Text{x:f(79);y:f(62);text:"m/s";color:muted;font.pixelSize:f(14)} Text{x:0;y:f(112);text:Number(backend.currentSpeed*3.6).toFixed(1);color:lime;font.pixelSize:f(20)} Text{x:f(69);y:f(117);text:"km/h";color:muted;font.pixelSize:f(13)} }
                                        Rectangle { width:1; height:parent.height-f(8); color:"#32383c" }
                                        Item { width:parent.width/2-1; height:parent.height; Text{x:f(28);y:f(9);text:"MAX SPEED";color:muted;font.pixelSize:f(12)} Text{x:f(28);y:f(48);text:Number(backend.maxSpeed).toFixed(1);color:fg;font.pixelSize:f(31)} Text{x:f(108);y:f(62);text:"m/s";color:muted;font.pixelSize:f(14)} Text{x:f(28);y:f(112);text:Number(backend.maxSpeed*3.6).toFixed(1);color:lime;font.pixelSize:f(20)} Text{x:f(98);y:f(117);text:"km/h";color:muted;font.pixelSize:f(13)} }
                                    }
                                }
                            }

                            Panel {
                                width:runPanels.avail*0.25; height:parent.height
                                Column {
                                    anchors.fill:parent; anchors.margins:f(20); spacing:f(12)
                                    Text { text:"⌖  POSITION"; color:blue; font.pixelSize:f(19); font.weight:Font.Medium }
                                    Text { width:parent.width; text:"CURRENT POSITION"; color:muted; font.pixelSize:f(12); horizontalAlignment:Text.AlignHCenter }
                                    Row { anchors.horizontalCenter:parent.horizontalCenter; spacing:f(8); Text{text:Number(backend.position).toFixed(2);color:fg;font.pixelSize:f(31)} Text{text:"m";color:muted;font.pixelSize:f(14);anchors.baseline:parent.children[0].baseline} }
                                    Rectangle { width:parent.width; height:1; color:"#32383c" }
                                    Row {
                                        width:parent.width; height:f(82)
                                        Item {
                                            width:parent.width/2; height:parent.height
                                            Text { anchors.top:parent.top; anchors.horizontalCenter:parent.horizontalCenter; text:"TO NEAR"; color:muted; font.pixelSize:f(12) }
                                            Row { anchors.centerIn:parent; spacing:f(7); Text{text:Number(backend.toNear).toFixed(2);color:lime;font.pixelSize:f(20)} Text{text:"m";color:muted;font.pixelSize:f(13);anchors.baseline:parent.children[0].baseline} }
                                        }
                                        Rectangle { width:1; height:parent.height; color:"#32383c" }
                                        Item {
                                            width:parent.width/2-1; height:parent.height
                                            Text { anchors.top:parent.top; anchors.horizontalCenter:parent.horizontalCenter; text:"TO FAR"; color:muted; font.pixelSize:f(12) }
                                            Row { anchors.centerIn:parent; spacing:f(7); Text{text:Number(backend.toFar).toFixed(2);color:lime;font.pixelSize:f(20)} Text{text:"m";color:muted;font.pixelSize:f(13);anchors.baseline:parent.children[0].baseline} }
                                        }
                                    }
                                }
                            }

                            Panel {
                                width:runPanels.avail*0.30; height:parent.height
                                Column {
                                    anchors.fill:parent; anchors.margins:f(10); spacing:f(3)
                                    Item {
                                        width:parent.width; height:f(27)
                                        Text { anchors.left:parent.left; anchors.verticalCenter:parent.verticalCenter; text:"▱  SHORTCUTS"; color:blue; font.pixelSize:f(18); font.weight:Font.Medium }
                                    }
                                    Row {
                                        width:parent.width; height:f(27); spacing:f(4)
                                        Repeater { model:["Preset 1-5","Preset 6-10","Limits","System"]; HVTab { width:(parent.width-f(12))/4; height:parent.height; text:modelData; selected:window.shortcutTab===index; accent:blue; onClicked:window.changeShortcutTab(index) } }
                                    }
                                    Rectangle { width:parent.width; height:1; color:"#343a3e" }

                                    // IMPORTANT: Preset 1-5 and 6-10 are separate delegates with
                                    // FIXED indices.  In v08 the index depended on shortcutTab, so
                                    // changing tabs while a field lost focus could commit P6 into P1.
                                    Column {
                                        visible:window.shortcutTab===0; width:parent.width; spacing:f(3)
                                        Repeater {
                                            model:5
                                            delegate:Row {
                                                width:parent.width; height:f(31); spacing:f(5)
                                                property int pi:index
                                                property var p:backend.presets[pi]
                                                Text { width:f(22); anchors.verticalCenter:parent.verticalCenter; text:"P"+(parent.pi+1); color:fg; font.pixelSize:f(13) }
                                                HVField { objectName:"presetName"+(parent.pi+1); width:parent.width-f(22+5+73+5+108+5+108+5+26); height:parent.height; bindModel:true; modelText:parent.p?String(parent.p.name):""; onCommit:function(v){backend.setPresetName(parent.pi,v)} }
                                                HVField { objectName:"presetPosition"+(parent.pi+1); width:f(73); height:parent.height; bindModel:true; modelText:parent.p&&parent.p.set?Number(parent.p.position).toFixed(2):"0.00"; horizontalAlignment:TextInput.AlignHCenter; onCommit:function(v){var n=parseFloat(v);if(!isNaN(n))backend.setPresetPosition(parent.pi,n)} }
                                                HVButton { width:f(108); height:parent.height; font.pixelSize:f(13); property string actionKey:"preset:save:"+parent.pi; text:window.shortcutActionText(actionKey,"Save"); selected:window.pendingShortcutAction===actionKey; onClicked:window.requestShortcutAction(actionKey) }
                                                HVButton { width:f(108); height:parent.height; font.pixelSize:f(13); property string actionKey:"preset:recall:"+parent.pi; text:window.shortcutActionText(actionKey,"Recall"); selected:window.pendingShortcutAction===actionKey; enabled:parent.p?parent.p.set:false; onClicked:window.requestShortcutAction(actionKey) }
                                                HVButton { width:f(26); height:parent.height; text:parent.p&&parent.p.visible?"◉":"○"; onClicked:{window.cancelShortcutConfirm();backend.togglePresetVisible(parent.pi)} }
                                            }
                                        }
                                    }
                                    Column {
                                        visible:window.shortcutTab===1; width:parent.width; spacing:f(3)
                                        Repeater {
                                            model:5
                                            delegate:Row {
                                                width:parent.width; height:f(31); spacing:f(5)
                                                property int pi:index+5
                                                property var p:backend.presets[pi]
                                                Text { width:f(22); anchors.verticalCenter:parent.verticalCenter; text:"P"+(parent.pi+1); color:fg; font.pixelSize:f(13) }
                                                HVField { objectName:"presetName"+(parent.pi+1); width:parent.width-f(22+5+73+5+108+5+108+5+26); height:parent.height; bindModel:true; modelText:parent.p?String(parent.p.name):""; onCommit:function(v){backend.setPresetName(parent.pi,v)} }
                                                HVField { objectName:"presetPosition"+(parent.pi+1); width:f(73); height:parent.height; bindModel:true; modelText:parent.p&&parent.p.set?Number(parent.p.position).toFixed(2):"0.00"; horizontalAlignment:TextInput.AlignHCenter; onCommit:function(v){var n=parseFloat(v);if(!isNaN(n))backend.setPresetPosition(parent.pi,n)} }
                                                HVButton { width:f(108); height:parent.height; font.pixelSize:f(13); property string actionKey:"preset:save:"+parent.pi; text:window.shortcutActionText(actionKey,"Save"); selected:window.pendingShortcutAction===actionKey; onClicked:window.requestShortcutAction(actionKey) }
                                                HVButton { width:f(108); height:parent.height; font.pixelSize:f(13); property string actionKey:"preset:recall:"+parent.pi; text:window.shortcutActionText(actionKey,"Recall"); selected:window.pendingShortcutAction===actionKey; enabled:parent.p?parent.p.set:false; onClicked:window.requestShortcutAction(actionKey) }
                                                HVButton { width:f(26); height:parent.height; text:parent.p&&parent.p.visible?"◉":"○"; onClicked:{window.cancelShortcutConfirm();backend.togglePresetVisible(parent.pi)} }
                                            }
                                        }
                                    }

                                    Column {
                                        visible:window.shortcutTab===2; width:parent.width; spacing:f(2)
                                        Row { width:parent.width;height:f(31);spacing:f(5); Text{width:f(95);anchors.verticalCenter:parent.verticalCenter;text:"NEAR LIMIT";color:fg;font.pixelSize:f(13)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:save:Near";text:window.shortcutActionText(actionKey,"Save");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:recall:Near";text:window.shortcutActionText(actionKey,"Recall");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:slip:Near";text:window.shortcutActionText(actionKey,"Slip");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} }
                                        Row { width:parent.width;height:f(31);spacing:f(5); Text{width:f(95);anchors.verticalCenter:parent.verticalCenter;text:"Ramping";color:fg;font.pixelSize:f(13)} HVCombo{id:nearMode;width:parent.width-f(95+5+94);height:parent.height;model:["Distance","Percentage"];currentIndex:backend.nearRampMode==="Percentage"?1:0;onActivated:function(){backend.changeRampingMode("Near",currentText)}} HVField{width:f(89);height:parent.height;bindModel:true;modelText:Number(backend.nearRampValue).toFixed(2)+(backend.nearRampMode==="Percentage"?" %":" m");horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){var n=parseFloat(v);if(!isNaN(n))backend.setRamping("Near",nearMode.currentText,n)}} }
                                        Rectangle { width:parent.width; height:1; color:"#343a3e" }
                                        Row { width:parent.width;height:f(31);spacing:f(5); Text{width:f(95);anchors.verticalCenter:parent.verticalCenter;text:"FAR LIMIT";color:fg;font.pixelSize:f(13)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:save:Far";text:window.shortcutActionText(actionKey,"Save");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:recall:Far";text:window.shortcutActionText(actionKey,"Recall");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:slip:Far";text:window.shortcutActionText(actionKey,"Slip");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} }
                                        Row { width:parent.width;height:f(31);spacing:f(5); Text{width:f(95);anchors.verticalCenter:parent.verticalCenter;text:"Ramping";color:fg;font.pixelSize:f(13)} HVCombo{id:farMode;width:parent.width-f(95+5+94);height:parent.height;model:["Distance","Percentage"];currentIndex:backend.farRampMode==="Percentage"?1:0;onActivated:function(){backend.changeRampingMode("Far",currentText)}} HVField{width:f(89);height:parent.height;bindModel:true;modelText:Number(backend.farRampValue).toFixed(2)+(backend.farRampMode==="Percentage"?" %":" m");horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){var n=parseFloat(v);if(!isNaN(n))backend.setRamping("Far",farMode.currentText,n)}} }
                                        Rectangle { width:parent.width; height:1; color:"#343a3e" }
                                        Row { width:parent.width;height:f(31);spacing:f(5); Text{width:f(95);anchors.verticalCenter:parent.verticalCenter;text:"REF POINT";color:fg;font.pixelSize:f(13)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:save:Ref";text:window.shortcutActionText(actionKey,"Save");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:recall:Ref";text:window.shortcutActionText(actionKey,"Recall");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} HVButton{width:(parent.width-f(110))/3;height:parent.height;property string actionKey:"limit:slip:Ref";text:window.shortcutActionText(actionKey,"Slip");selected:window.pendingShortcutAction===actionKey;onClicked:window.requestShortcutAction(actionKey)} }
                                    }

                                    Column {
                                        // Keep System controls on the same locked visual grid as
                                        // the Preset/Limits shortcut tabs: 31 px rows, 3 px row
                                        // spacing, 5 px control gaps and the normal component fonts.
                                        visible:window.shortcutTab===3; width:parent.width; spacing:f(3)
                                        Row {
                                            width:parent.width; height:f(31)
                                            Text{width:f(150);anchors.verticalCenter:parent.verticalCenter;text:"Acceleration Mode";color:fg;font.pixelSize:f(13)}
                                            Item{width:parent.width-f(150);height:parent.height;Row{anchors.fill:parent;spacing:f(5);HVButton{width:(parent.width-f(5))/2;height:parent.height;text:"Power";selected:backend.accelerationMode==="Power";onClicked:{window.cancelShortcutConfirm();backend.setAccelerationMode("Power")}}HVButton{width:(parent.width-f(5))/2;height:parent.height;text:"Speed";selected:backend.accelerationMode==="Speed";onClicked:{window.cancelShortcutConfirm();backend.setAccelerationMode("Speed")}}}}
                                        }
                                        Row {
                                            width:parent.width; height:f(31)
                                            Text{width:f(150);anchors.verticalCenter:parent.verticalCenter;text:"Battery Change Mode";color:fg;font.pixelSize:f(13)}
                                            Item{width:parent.width-f(150);height:parent.height;Row{anchors.fill:parent;spacing:f(5);HVButton{width:(parent.width-f(5))/2;height:parent.height;text:"Off";selected:!backend.batteryChange;onClicked:{window.cancelShortcutConfirm();backend.setBatteryChange(false)}}HVButton{width:(parent.width-f(5))/2;height:parent.height;text:"On";selected:backend.batteryChange;onClicked:{window.cancelShortcutConfirm();backend.setBatteryChange(true)}}}}
                                        }
                                        Row {
                                            width:parent.width; height:f(31)
                                            Text { width:f(150); anchors.verticalCenter:parent.verticalCenter; text:"Drive Mode"; color:fg; font.pixelSize:f(13) }
                                            Item {
                                                width:parent.width-f(150); height:parent.height
                                                Row {
                                                    anchors.fill:parent; spacing:f(5)
                                                    HVButton { width:f(70); height:parent.height; text:"Mode 1"; selected:backend.activeDriveMode===0; onClicked:{window.cancelShortcutConfirm();backend.setDriveMode(0)} }
                                                    HVField { width:(parent.width-f(70+70+15))/2; height:parent.height; bindModel:true; modelText:backend.driveMode1Name; leftPadding:f(4); rightPadding:f(4); onCommit:function(v){backend.renameDriveMode(0,v)} }
                                                    HVButton { width:f(70); height:parent.height; text:"Mode 2"; selected:backend.activeDriveMode===1; onClicked:{window.cancelShortcutConfirm();backend.setDriveMode(1)} }
                                                    HVField { width:(parent.width-f(70+70+15))/2; height:parent.height; bindModel:true; modelText:backend.driveMode2Name; leftPadding:f(4); rightPadding:f(4); onCommit:function(v){backend.renameDriveMode(1,v)} }
                                                }
                                            }
                                        }
                                        Row {
                                            width:parent.width; height:f(31)
                                            Text{width:f(150);anchors.verticalCenter:parent.verticalCenter;text:"Calibration Mode";color:fg;font.pixelSize:f(13)}
                                            Item{width:parent.width-f(150);height:parent.height;Row{anchors.fill:parent;spacing:f(5);HVButton{width:(parent.width-f(10))/3;height:parent.height;text:"Joystick";onClicked:{window.cancelShortcutConfirm();backend.openJoystickCalibration()}}HVButton{width:(parent.width-f(10))/3;height:parent.height;text:"Limit";onClicked:{window.cancelShortcutConfirm();backend.openLimitCalibration()}}HVButton{width:(parent.width-f(10))/3;height:parent.height;text:"Winch";onClicked:{window.cancelShortcutConfirm();backend.openWinchCalibration()}}}}
                                        }
                                        Row {
                                            width:parent.width; height:f(31)
                                            Text{width:f(150);anchors.verticalCenter:parent.verticalCenter;text:"Preset Names";color:fg;font.pixelSize:f(13)}
                                            Item{width:parent.width-f(150);height:parent.height;Row{anchors.fill:parent;spacing:f(5);HVButton{width:(parent.width-f(5))/2;height:parent.height;text:"Short Names";selected:backend.presetNameMode==="Short Names";onClicked:{window.cancelShortcutConfirm();backend.setPresetNameMode("Short Names")}}HVButton{width:(parent.width-f(5))/2;height:parent.height;text:"Long Names";selected:backend.presetNameMode==="Long Names";onClicked:{window.cancelShortcutConfirm();backend.setPresetNameMode("Long Names")}}}}
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // -------------------- SETUP --------------------
            Item {
                anchors.fill:parent; visible:window.page===1
                SetupPage {
                    anchors.fill:parent
                    scaleFactor:window.s
                    useNativeConfigDialogs:window.useNativeConfigDialogs
                    fg:window.fg
                    muted:window.muted
                    green:window.green
                    cyan:window.blue
                }
            }

            // -------------------- FREE-D --------------------
            Item {
                id: freeDPage
                anchors.fill:parent; visible:window.page===2
                property var fdDraft: backend.freeDDraft
                readonly property var previewInput: visible ? backend.freeDInputPreview : ({})
                readonly property var previewOutput: visible ? backend.freeDOutputPreview : ({})
                readonly property var previewProfile: visible ? backend.freeDPreviewCableProfile : []
                Column {
                    anchors.fill:parent; spacing:f(8)
                    Item {
                        width:parent.width; height:parent.height*0.66
                        Row {
                            anchors.fill:parent; spacing:f(8)
                            property real cardWidth:(width-f(24))/4

                            // FREE-D INPUT
                            Panel {
                                width:parent.cardWidth; height:parent.height
                                Column {
                                    anchors.fill:parent; anchors.margins:f(12); spacing:f(6)
                                    Text { width:parent.width; text:"FREE-D INPUT"; horizontalAlignment:Text.AlignHCenter; color:blue; font.pixelSize:f(18) }
                                    Row {
                                        width:parent.width; height:f(31); spacing:f(5)
                                        Text{width:f(44);anchors.verticalCenter:parent.verticalCenter;text:"Input:";color:fg;font.pixelSize:f(12)}
                                        HVButton{width:f(46);height:parent.height;text:freeDPage.fdDraft.input_enabled?"ON":"OFF";selected:freeDPage.fdDraft.input_enabled;onClicked:backend.setFreeDEnabled("Input",!freeDPage.fdDraft.input_enabled)}
                                        Text{width:f(66);anchors.verticalCenter:parent.verticalCenter;text:"IP Address:";color:fg;font.pixelSize:f(11)}
                                        HVField{width:parent.width-f(44+46+66+31+54+25);height:parent.height;bindModel:true;modelText:freeDPage.fdDraft.input_bind_ip;font.pixelSize:f(12);onCommit:function(v){backend.setFreeDNetwork("Input","IP",v)}}
                                        Text{width:f(31);anchors.verticalCenter:parent.verticalCenter;text:"Port:";color:fg;font.pixelSize:f(11)}
                                        HVField{width:f(54);height:parent.height;bindModel:true;modelText:String(freeDPage.fdDraft.input_port);font.pixelSize:f(12);horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){backend.setFreeDNetwork("Input","Port",v)}}
                                    }
                                    Row { width:parent.width;height:f(22);spacing:0;HVReadout{width:parent.width*.22;height:parent.height;text:"Parameter";textColor:muted;horizontalAlignment:Text.AlignLeft}HVReadout{width:parent.width*.18;height:parent.height;text:"Raw";textColor:muted}HVReadout{width:parent.width*.25;height:parent.height;text:"Decoded";textColor:muted}HVReadout{width:parent.width*.21;height:parent.height;text:"Offset";textColor:muted}HVReadout{width:parent.width*.14;height:parent.height;text:"Invert";textColor:muted} }
                                    Repeater {
                                        model:["Cam ID","Pan","Tilt","Roll","Zoom","Focus","FPS"]
                                        delegate:Row {
                                            width:parent.width; height:f(29); spacing:0
                                            property var fd:freeDPage.previewInput
                                            property bool hasOffset:["Pan","Tilt","Roll"].indexOf(modelData)>=0
                                            property bool hasInvert:["Pan","Tilt","Roll","Zoom","Focus"].indexOf(modelData)>=0
                                            property string rawText:modelData==="Cam ID"?String(fd.cam):modelData==="Pan"?String(fd.panRaw):modelData==="Tilt"?String(fd.tiltRaw):modelData==="Roll"?String(fd.rollRaw):modelData==="Zoom"?String(fd.zoomRaw):modelData==="Focus"?String(fd.focusRaw):Number(fd.fps).toFixed(3)
                                            property string decodedText:modelData==="Cam ID"?Number(fd.cam).toFixed(4):modelData==="Pan"?Number(fd.pan).toFixed(3)+"°":modelData==="Tilt"?Number(fd.tilt).toFixed(3)+"°":modelData==="Roll"?Number(fd.roll).toFixed(3)+"°":modelData==="Zoom"?Number(fd.zoom).toFixed(0):modelData==="Focus"?Number(fd.focus).toFixed(0):Number(fd.fps).toFixed(3)
                                            HVReadout{width:parent.width*.22;height:parent.height;text:modelData;horizontalAlignment:Text.AlignLeft}
                                            HVReadout{width:parent.width*.18;height:parent.height;text:parent.rawText}
                                            HVReadout{width:parent.width*.25;height:parent.height;text:parent.decodedText}
                                            HVField{width:parent.width*.21;height:parent.height;bindModel:true;readOnly:!parent.hasOffset;modelText:parent.hasOffset?Number(freeDPage.fdDraft.input_offsets[modelData]).toFixed(3):"—";horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){if(parent.hasOffset){var n=parseFloat(v);if(!isNaN(n))backend.setFreeDOffset("Input",modelData,n)}}}
                                            HVCheck{width:parent.width*.14;height:parent.height;interactive:parent.hasInvert;checked:parent.hasInvert?Boolean(freeDPage.fdDraft.input_inverts[modelData]):false;onToggled:function(v){if(parent.hasInvert)backend.setFreeDInvert("Input",modelData,v)}}
                                        }
                                    }
                                    Row { width:parent.width;height:f(25);Text{text:"Input Rate:  "+Number(backend.freeDFps).toFixed(3)+" fps";color:fg;font.pixelSize:f(11)}Item{width:f(24);height:1}Text{text:"Status:  "+(backend.freeDActive?"Locked":"Off");color:backend.freeDActive?green:muted;font.pixelSize:f(11)} }
                                }
                            }

                            // FREE-D OUTPUT
                            Panel {
                                width:parent.cardWidth; height:parent.height
                                Column {
                                    anchors.fill:parent; anchors.margins:f(12); spacing:f(6)
                                    Text { width:parent.width; text:"FREE-D OUTPUT"; horizontalAlignment:Text.AlignHCenter; color:blue; font.pixelSize:f(18) }
                                    Row {
                                        width:parent.width; height:f(31); spacing:f(5)
                                        Text{width:f(48);anchors.verticalCenter:parent.verticalCenter;text:"Output:";color:fg;font.pixelSize:f(12)}
                                        HVButton{width:f(46);height:parent.height;text:freeDPage.fdDraft.output_enabled?"ON":"OFF";selected:freeDPage.fdDraft.output_enabled;onClicked:backend.setFreeDEnabled("Output",!freeDPage.fdDraft.output_enabled)}
                                        Text{width:f(66);anchors.verticalCenter:parent.verticalCenter;text:"IP Address:";color:fg;font.pixelSize:f(11)}
                                        HVField{width:parent.width-f(48+46+66+31+54+25);height:parent.height;bindModel:true;modelText:freeDPage.fdDraft.target_ip;font.pixelSize:f(12);onCommit:function(v){backend.setFreeDNetwork("Output","IP",v)}}
                                        Text{width:f(31);anchors.verticalCenter:parent.verticalCenter;text:"Port:";color:fg;font.pixelSize:f(11)}
                                        HVField{width:f(54);height:parent.height;bindModel:true;modelText:String(freeDPage.fdDraft.target_port);font.pixelSize:f(12);horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){backend.setFreeDNetwork("Output","Port",v)}}
                                    }
                                    Row { width:parent.width;height:f(22);spacing:0;HVReadout{width:parent.width*.22;height:parent.height;text:"Parameter";textColor:muted;horizontalAlignment:Text.AlignLeft}HVReadout{width:parent.width*.18;height:parent.height;text:"Raw";textColor:muted}HVReadout{width:parent.width*.25;height:parent.height;text:"Decoded";textColor:muted}HVReadout{width:parent.width*.21;height:parent.height;text:"Offset";textColor:muted}HVReadout{width:parent.width*.14;height:parent.height;text:"Invert";textColor:muted} }
                                    Repeater {
                                        model:["X","Y","Z","FPS"]
                                        delegate:Row {
                                            width:parent.width; height:f(31)
                                            property var fd:freeDPage.previewOutput
                                            property bool axis:modelData!=="FPS"
                                            property real decoded:modelData==="X"?Number(fd.x):modelData==="Y"?Number(fd.y):modelData==="Z"?Number(fd.z):Number(fd.fps)
                                            HVReadout{width:parent.width*.22;height:parent.height;text:modelData;horizontalAlignment:Text.AlignLeft}
                                            HVField{width:parent.width*.18;height:parent.height;bindModel:true;readOnly:parent.axis;modelText:parent.axis?Number(parent.decoded*freeDPage.fdDraft.pos_scale).toFixed(0):Number(freeDPage.fdDraft.rate_hz).toFixed(3);horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){if(!parent.axis)backend.setFreeDNetwork("Output","FPS",v)}}
                                            HVReadout{width:parent.width*.25;height:parent.height;text:parent.axis?Number(parent.decoded).toFixed(3)+" m":Number(fd.fps).toFixed(3)}
                                            HVField{width:parent.width*.21;height:parent.height;bindModel:true;readOnly:!parent.axis;modelText:parent.axis?Number(freeDPage.fdDraft.output_offsets[modelData]).toFixed(3):"0.000";horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){if(parent.axis){var n=parseFloat(v);if(!isNaN(n))backend.setFreeDOffset("Output",modelData,n)}}}
                                            HVCheck{width:parent.width*.14;height:parent.height;interactive:parent.axis;checked:parent.axis?Boolean(freeDPage.fdDraft.output_inverts[modelData]):false;onToggled:function(v){if(parent.axis)backend.setFreeDInvert("Output",modelData,v)}}
                                        }
                                    }
                                    Row { width:parent.width;height:f(25);Text{text:"Output Rate:  "+Number(freeDPage.previewOutput.fps).toFixed(3)+" fps";color:fg;font.pixelSize:f(11)}Item{width:f(24);height:1}Text{text:"Status:  "+(freeDPage.previewOutput.fps>0?"Streaming":"Stopped");color:freeDPage.previewOutput.fps>0?green:muted;font.pixelSize:f(11)} }
                                }
                            }

                            // GEOMETRY
                            Panel {
                                width:parent.cardWidth; height:parent.height
                                Column {
                                    id: geometryFields
                                    anchors.fill:parent; anchors.margins:f(12); spacing:f(6)
                                    readonly property real pointLabelWidth: Math.max(34, f(40))
                                    readonly property real pointGap: f(6)
                                    readonly property real axisWidth: (width - pointLabelWidth - 3 * pointGap) / 3
                                    readonly property real weightLabelWidth: f(105)
                                    readonly property real weightUnitWidth: Math.max(96, f(108))
                                    readonly property real weightValueWidth: width - weightLabelWidth - weightUnitWidth
                                    Text { width:parent.width; text:"GEOMETRY"; horizontalAlignment:Text.AlignHCenter; color:blue; font.pixelSize:f(18) }
                                    Text { text:"Cable Geometry Points"; color:blue; font.pixelSize:f(11) }
                                    Row {
                                        objectName: "geometryColumnHeadings"
                                        width: parent.width
                                        height: f(22)
                                        spacing: geometryFields.pointGap
                                        HVReadout { width: geometryFields.pointLabelWidth; height: parent.height; text: "Point"; textColor: muted; fontPixelSize: f(10); horizontalAlignment: Text.AlignLeft }
                                        Repeater {
                                            model: ["X (Tracking)", "Y (Sag)", "Z (Offset)"]
                                            HVReadout {
                                                width: geometryFields.axisWidth
                                                height: parent.height
                                                text: modelData
                                                fontPixelSize: f(10)
                                                textColor: muted
                                            }
                                        }
                                    }
                                    Repeater {
                                        model:5
                                        delegate:Row {
                                            objectName: "geometryPointRow" + index
                                            width:parent.width; height:f(28)
                                            spacing: geometryFields.pointGap
                                            property var gp:freeDPage.fdDraft.geometry[index]
                                            Text { width: geometryFields.pointLabelWidth; anchors.verticalCenter: parent.verticalCenter; text: parent.gp ? parent.gp.name : ""; color: fg; font.pixelSize: f(11) }
                                            HVField {
                                                width: geometryFields.axisWidth
                                                height: parent.height
                                                bindModel: true
                                                modelText: parent.gp ? Number(parent.gp.x).toFixed(3) : "0.000"
                                                horizontalAlignment: TextInput.AlignHCenter
                                                onCommit: function(v) {
                                                    var n = parseFloat(v)
                                                    if (!isNaN(n))
                                                        backend.setGeometryPoint(index, "x", n)
                                                }
                                            }
                                            HVField {
                                                width: geometryFields.axisWidth
                                                height: parent.height
                                                bindModel: true
                                                modelText: parent.gp ? Number(parent.gp.y).toFixed(3) : "0.000"
                                                horizontalAlignment: TextInput.AlignHCenter
                                                onCommit: function(v) {
                                                    var n = parseFloat(v)
                                                    if (!isNaN(n))
                                                        backend.setGeometryPoint(index, "y", n)
                                                }
                                            }
                                            HVField {
                                                width: geometryFields.axisWidth
                                                height: parent.height
                                                bindModel: true
                                                readOnly: index !== 0 && index !== 4
                                                modelText: (index === 0 || index === 4) && parent.gp ? Number(parent.gp.z).toFixed(3) : "—"
                                                horizontalAlignment: TextInput.AlignHCenter
                                                onCommit: function(v) {
                                                    if (index === 0 || index === 4) {
                                                        var n = parseFloat(v)
                                                        if (!isNaN(n))
                                                            backend.setGeometryPoint(index, "z", n)
                                                    }
                                                }
                                            }
                                        }
                                    }
                                    Text { text:"Weights & Tension"; color:blue; font.pixelSize:f(12); topPadding:f(4) }
                                    Row {
                                        objectName: "geometrySkateWeight"
                                        width: parent.width
                                        height: f(31)
                                        Text { width: geometryFields.weightLabelWidth; anchors.verticalCenter: parent.verticalCenter; text: "Skate Weight:"; color: fg; font.pixelSize: f(11) }
                                        HVField {
                                            width: geometryFields.weightValueWidth
                                            height: parent.height
                                            bindModel: true
                                            modelText: Number(freeDPage.fdDraft.skate_weight_value).toFixed(2)
                                            onCommit: function(v) {
                                                var n = parseFloat(v)
                                                if (!isNaN(n))
                                                    backend.setWeightValue("Skate", n)
                                            }
                                        }
                                        HVCombo {
                                            width: geometryFields.weightUnitWidth
                                            height: parent.height
                                            model: ["kg", "lbs"]
                                            currentIndex: freeDPage.fdDraft.skate_weight_unit === "lbs" ? 1 : 0
                                            onActivated: function() { backend.setWeightUnit("Skate", currentText) }
                                        }
                                    }
                                    Row {
                                        objectName: "geometryCableWeight"
                                        width: parent.width
                                        height: f(31)
                                        Text { width: geometryFields.weightLabelWidth; anchors.verticalCenter: parent.verticalCenter; text: "Cable Weight:"; color: fg; font.pixelSize: f(11) }
                                        HVField {
                                            width: geometryFields.weightValueWidth
                                            height: parent.height
                                            bindModel: true
                                            modelText: Number(freeDPage.fdDraft.cable_weight_value).toFixed(2)
                                            onCommit: function(v) {
                                                var n = parseFloat(v)
                                                if (!isNaN(n))
                                                    backend.setWeightValue("Cable", n)
                                            }
                                        }
                                        HVCombo {
                                            width: geometryFields.weightUnitWidth
                                            height: parent.height
                                            model: ["kg/100m", "lbs/100m"]
                                            currentIndex: freeDPage.fdDraft.cable_weight_unit === "lbs/100m" ? 1 : 0
                                            onActivated: function() { backend.setWeightUnit("Cable", currentText) }
                                        }
                                    }
                                    Row {
                                        objectName: "geometryCableTension"
                                        width: parent.width
                                        height: f(31)
                                        Text { width: geometryFields.weightLabelWidth; anchors.verticalCenter: parent.verticalCenter; text: "Cable Tension:"; color: fg; font.pixelSize: f(11) }
                                        HVField {
                                            width: geometryFields.weightValueWidth
                                            height: parent.height
                                            bindModel: true
                                            modelText: Number(freeDPage.fdDraft.cable_tension_value).toFixed(2)
                                            onCommit: function(v) {
                                                var n = parseFloat(v)
                                                if (!isNaN(n))
                                                    backend.setWeightValue("Tension", n)
                                            }
                                        }
                                        HVCombo {
                                            width: geometryFields.weightUnitWidth
                                            height: parent.height
                                            model: ["kg", "lbs"]
                                            currentIndex: freeDPage.fdDraft.cable_tension_unit === "lbs" ? 1 : 0
                                            onActivated: function() { backend.setWeightUnit("Tension", currentText) }
                                        }
                                    }
                                    Row { width:parent.width;height:f(31);Text{width:f(105);anchors.verticalCenter:parent.verticalCenter;text:"Highline Mode:";color:fg;font.pixelSize:f(11)}HVCombo{width:parent.width-f(105);height:parent.height;model:["Single Highline","Dual Highline"];currentIndex:freeDPage.fdDraft.highline_mode==="Dual Highline"?1:0;onActivated:function(){backend.setHighlineMode(currentText)}} }
                                }
                            }

                            // LENS CALIBRATION -- no FOV values by explicit design request.
                            Panel {
                                width:parent.cardWidth; height:parent.height
                                Column {
                                    anchors.fill:parent; anchors.margins:f(12); spacing:f(6)
                                    Text { width:parent.width; text:"LENS CALIBRATION"; horizontalAlignment:Text.AlignHCenter; color:blue; font.pixelSize:f(18) }
                                    Row { width:parent.width;height:f(31);spacing:f(5);Text{width:f(64);anchors.verticalCenter:parent.verticalCenter;text:"Data Type:";color:fg;font.pixelSize:f(11)}HVCombo{width:(parent.width-f(143))/2;height:parent.height;model:["i16","u16","i24","u24"];currentIndex:window.indexOfValue(model,freeDPage.fdDraft.lens_type);onActivated:function(){backend.setLensType(currentText)}}Text{width:f(64);anchors.verticalCenter:parent.verticalCenter;text:"Data Scale:";color:fg;font.pixelSize:f(11)}HVCombo{width:(parent.width-f(143))/2;height:parent.height;model:["Auto","Manual","Full Scale"];currentIndex:window.indexOfValue(model,freeDPage.fdDraft.lens_scale_mode);onActivated:function(){backend.setLensScale(currentText)}} }
                                    Text { text:"LIVE LENS VALUES"; color:blue; font.pixelSize:f(11) }
                                    Row { width:parent.width;height:f(31);spacing:f(6);Text{width:f(50);anchors.verticalCenter:parent.verticalCenter;text:"Zoom:";color:fg;font.pixelSize:f(11)}HVReadout{width:(parent.width-f(112))/2;height:parent.height;text:Number(freeDPage.previewInput.zoom).toFixed(0)+" ("+Number(freeDPage.previewInput.zoomPct).toFixed(3)+"%)"}Text{width:f(50);anchors.verticalCenter:parent.verticalCenter;text:"Focus:";color:fg;font.pixelSize:f(11)}HVReadout{width:(parent.width-f(112))/2;height:parent.height;text:Number(freeDPage.previewInput.focus).toFixed(0)+" ("+Number(freeDPage.previewInput.focusPct).toFixed(3)+"%)"} }
                                    Rectangle { width:parent.width;height:1;color:"#343a3e" }
                                    Text { text:"ZOOM (Wide ↔ Tele)"; color:blue; font.pixelSize:f(11) }
                                    Row { width:parent.width;height:f(18);Text{width:f(48);text:"Position";color:muted;font.pixelSize:f(9)}Text{width:parent.width-f(48+72+66);text:"Raw Value";color:muted;font.pixelSize:f(9);horizontalAlignment:Text.AlignHCenter}Text{width:f(72);text:"Decoded";color:muted;font.pixelSize:f(9);horizontalAlignment:Text.AlignHCenter}Text{width:f(66);text:"Calibrate";color:muted;font.pixelSize:f(9);horizontalAlignment:Text.AlignHCenter} }
                                    Row { width:parent.width;height:f(29);spacing:f(4);Text{width:f(48);anchors.verticalCenter:parent.verticalCenter;text:"Wide";color:fg;font.pixelSize:f(11)}HVField{width:parent.width-f(48+72+66+12);height:parent.height;bindModel:true;modelText:Number(freeDPage.fdDraft.lens_cal.zoom_wide).toFixed(0);horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){var n=parseFloat(v);if(!isNaN(n))backend.setLensCalibration("zoom_wide",n)}}HVReadout{width:f(72);height:parent.height;text:"0.00 %"}HVButton{width:f(66);height:parent.height;text:"Cal";onClicked:backend.captureLens("zoom_wide",freeDPage.previewInput.zoom)} }
                                    Row { width:parent.width;height:f(29);spacing:f(4);Text{width:f(48);anchors.verticalCenter:parent.verticalCenter;text:"Tele";color:fg;font.pixelSize:f(11)}HVField{width:parent.width-f(48+72+66+12);height:parent.height;bindModel:true;modelText:Number(freeDPage.fdDraft.lens_cal.zoom_tele).toFixed(0);horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){var n=parseFloat(v);if(!isNaN(n))backend.setLensCalibration("zoom_tele",n)}}HVReadout{width:f(72);height:parent.height;text:"100.00 %"}HVButton{width:f(66);height:parent.height;text:"Cal";onClicked:backend.captureLens("zoom_tele",freeDPage.previewInput.zoom)} }
                                    Text { text:"FOCUS (Near ↔ Far)"; color:blue; font.pixelSize:f(11) }
                                    Row { width:parent.width;height:f(29);spacing:f(4);Text{width:f(48);anchors.verticalCenter:parent.verticalCenter;text:"Near";color:fg;font.pixelSize:f(11)}HVField{width:parent.width-f(48+72+66+12);height:parent.height;bindModel:true;modelText:Number(freeDPage.fdDraft.lens_cal.focus_near).toFixed(0);horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){var n=parseFloat(v);if(!isNaN(n))backend.setLensCalibration("focus_near",n)}}HVReadout{width:f(72);height:parent.height;text:"0.00 %"}HVButton{width:f(66);height:parent.height;text:"Cal";onClicked:backend.captureLens("focus_near",freeDPage.previewInput.focus)} }
                                    Row { width:parent.width;height:f(29);spacing:f(4);Text{width:f(48);anchors.verticalCenter:parent.verticalCenter;text:"Far";color:fg;font.pixelSize:f(11)}HVField{width:parent.width-f(48+72+66+12);height:parent.height;bindModel:true;modelText:Number(freeDPage.fdDraft.lens_cal.focus_far).toFixed(0);horizontalAlignment:TextInput.AlignHCenter;onCommit:function(v){var n=parseFloat(v);if(!isNaN(n))backend.setLensCalibration("focus_far",n)}}HVReadout{width:f(72);height:parent.height;text:"100.00 %"}HVButton{width:f(66);height:parent.height;text:"Cal";onClicked:backend.captureLens("focus_far",freeDPage.previewInput.focus)} }
                                }
                            }
                        }
                    }

                    Item {
                        width:parent.width; height:parent.height*(1-.66)-f(8)
                        Row {
                            anchors.fill:parent; spacing:f(8)
                            Panel { width:(parent.width-f(8))/2;height:parent.height;SpanDiagram{anchors.fill:parent;title:"Top View";subtitle:"X (Tracking) / Z (Offset)";cableProfile:freeDPage.previewProfile;geometryPoints:freeDPage.fdDraft.geometry;showGeometryPoints:true;showPresets:false;showSkate:false;showReference:false;nearRamp:backend.nearRampDistance;farRamp:backend.farRampDistance;nearRampFraction:backend.nearRampFraction;farRampFraction:backend.farRampFraction} }
                            Panel { width:(parent.width-f(8))/2;height:parent.height;SpanDiagram{anchors.fill:parent;title:"Side View";subtitle:"X (Tracking) / Y (Sag)";sideView:true;cableProfile:freeDPage.previewProfile;geometryPoints:freeDPage.fdDraft.geometry;showGeometryPoints:true;showPresets:false;showSkate:false;showReference:false;nearRamp:backend.nearRampDistance;farRamp:backend.farRampDistance;nearRampFraction:backend.nearRampFraction;farRampFraction:backend.farRampFraction} }
                        }
                    }
                }
            }

            PowerPage {
                anchors.fill: parent
                visible: window.page === 3
                powerDevice: powerMonitor
                windDevice: windMonitor
                navigation: window.navigation
                tracksHistory: window.tracksMonitorHistory
                webShare: window.webShare
                scaleFactor: window.s
                cyan: window.blue
            }
        }

        // Locked footer. Setup and Free-D settings auto-save on commit/activation.
        Panel {
            width:parent.width-parent.leftPadding-parent.rightPadding; height:f(42)
            Text { anchors.left:parent.left; anchors.leftMargin:f(14); anchors.verticalCenter:parent.verticalCenter; text:"SRVR Time:   "+backend.srvrTime; color:"#d7dbd9"; font.pixelSize:f(12) }
            Text { anchors.right:parent.right; anchors.rightMargin:f(14); anchors.verticalCenter:parent.verticalCenter; text:"Uptime:   "+backend.uptime; color:"#d7dbd9"; font.pixelSize:f(12) }
        }
    }

    // -------------------- LIMIT / WINCH CALIBRATION POPUP --------------------
    Rectangle {
        visible:backend.calibrationOpen
        anchors.fill:parent; color:"#99070a0c"; z:50
        MouseArea { anchors.fill:parent }
        Panel {
            width:f(720); height:f(540); anchors.centerIn:parent

            // Limit Calibration deliberately mirrors the approved Joystick
            // Calibration layout: three steps, one central position visual,
            // three captured-value boxes, one safety note and the same footer.
            Column {
                visible: backend.calibrationType === "Limit"
                anchors.fill:parent; anchors.margins:f(20); spacing:f(14)

                Row {
                    width:parent.width; height:f(32)
                    Text { width:parent.width-f(35); text:"Limit Calibration"; color:blue; font.pixelSize:f(22); font.weight:Font.Medium }
                    Text { width:f(35); text:"×"; color:fg; font.pixelSize:f(26); horizontalAlignment:Text.AlignHCenter; MouseArea{anchors.fill:parent;cursorShape:Qt.PointingHandCursor;onClicked:backend.cancelCalibration()} }
                }

                Row {
                    width:parent.width; height:f(68); spacing:0
                    Repeater {
                        model:["Set Near","Set Far","Set Ref"]
                        Item {
                            width:parent.width/3; height:parent.height
                            Rectangle { width:f(30);height:f(30);radius:f(15);anchors.horizontalCenter:parent.horizontalCenter;y:0;color:index<=backend.calibrationStep?blue:"#1b2024";border.color:index<=backend.calibrationStep?blue:"#6b7275" }
                            Text { anchors.horizontalCenter:parent.horizontalCenter;y:f(7);text:index+1;color:index<=backend.calibrationStep?"#081316":fg;font.pixelSize:f(13) }
                            Rectangle { visible:index<2;x:parent.width/2+f(15);y:f(14);width:parent.width-f(30);height:1;color:index<backend.calibrationStep?blue:"#62686b" }
                            Text { anchors.horizontalCenter:parent.horizontalCenter;y:f(39);text:modelData;color:index<=backend.calibrationStep?blue:fg;font.pixelSize:f(12) }
                        }
                    }
                }

                Rectangle { width:parent.width;height:1;color:"#3b4245" }

                Column {
                    width:parent.width; height:f(225); spacing:f(8)
                    Text { width:parent.width;text:backend.calibrationTitle;color:blue;font.pixelSize:f(22);font.weight:Font.Medium;horizontalAlignment:Text.AlignHCenter }
                    Text {
                        width:parent.width
                        text:backend.calibrationStep===0 ? "Move the skate to the NEAR limit position, then capture the position." : backend.calibrationStep===1 ? "Move the skate to the FAR limit position, then capture the position." : "Move the skate to the REF point position, then capture the position to finish calibration."
                        color:fg;font.pixelSize:f(14);horizontalAlignment:Text.AlignHCenter;wrapMode:Text.WordWrap
                    }
                    Item {
                        width:parent.width; height:f(84)
                        SpanDiagram {
                            anchors.fill:parent
                            compactMode:true
                            title:"Cable Position"; subtitle:"Side View"; sideView:true
                            cableProfile: visible ? (window.page === 0 ? window.runCableProfile : backend.cableProfile) : []
                            currentPosition:backend.limitCalibrationPosition
                            currentFraction:-1
                            nearLimit:0
                            farLimit:Math.max(0.01,backend.farLimit-backend.nearLimit)
                            refPoint:backend.refPoint-backend.nearLimit
                            refFraction:-1
                            presets:[]; showPresets:false; showGeometryPoints:false
                            showSkate:true
                            showReference:backend.limitCalibrationCaptures.ref!=="—"
                            nearRamp:backend.nearRampDistance; farRamp:backend.farRampDistance
                            nearRampFraction:backend.nearRampFraction; farRampFraction:backend.farRampFraction
                            headingColor:blue; subheadingColor:blue
                        }
                    }
                    Row {
                        width:parent.width; height:f(44); spacing:f(12)
                        Repeater {
                            model:[{label:"NEAR",key:"near"},{label:"REF",key:"ref"},{label:"FAR",key:"far"}]
                            Item {
                                width:(parent.width-f(24))/3; height:parent.height
                                Text { anchors.left:parent.left;anchors.verticalCenter:parent.verticalCenter;width:f(48);text:modelData.label;color:blue;font.pixelSize:f(10) }
                                HVReadout { anchors.right:parent.right;width:parent.width-f(52);height:f(31);anchors.verticalCenter:parent.verticalCenter;text:String(backend.limitCalibrationCaptures[modelData.key]) }
                            }
                        }
                    }
                    Text { width:parent.width;text:"Current Winch Position:  "+String(backend.limitCalibrationCaptures.current);color:muted;font.pixelSize:f(12);horizontalAlignment:Text.AlignHCenter }
                }

                Rectangle {
                    width:parent.width;height:f(52);radius:f(5);color:"#1b2024";border.color:"#3f4649"
                    Text { anchors.centerIn:parent;width:parent.width-f(24);text:"ⓘ   Capture Near, Far and Ref in order. Motion remains under calibration/service safety and Battery Change is forced Off when calibration completes.";color:muted;font.pixelSize:f(13);horizontalAlignment:Text.AlignHCenter;wrapMode:Text.WordWrap }
                }

                Item {
                    width:parent.width;height:f(40)
                    HVButton { anchors.left:parent.left;width:f(110);height:parent.height;text:"Cancel";onClicked:backend.cancelCalibration() }
                    HVButton { anchors.right:limitNextButton.left;anchors.rightMargin:f(12);width:f(110);height:parent.height;text:"Back";enabled:backend.calibrationStep>0;onClicked:backend.calibrationBack() }
                    HVButton { id:limitNextButton;anchors.right:parent.right;width:f(190);height:parent.height;text:backend.calibrationStep===0?"Set Near & Continue":backend.calibrationStep===1?"Set Far & Continue":"Set Ref & Done";selected:true;accent:blue;onClicked:backend.calibrationNext() }
                }
            }

            // Winch Calibration is separate from the three-point Limit wizard
            // and retains its established two-capture workflow.
            Column {
                visible: backend.calibrationType === "Winch"
                anchors.fill:parent; anchors.margins:f(20); spacing:f(14)
                Row { width:parent.width;height:f(32);Text{width:parent.width-f(35);text:"Winch Calibration";color:blue;font.pixelSize:f(22)}Text{width:f(35);text:"×";color:fg;font.pixelSize:f(26);horizontalAlignment:Text.AlignHCenter;MouseArea{anchors.fill:parent;cursorShape:Qt.PointingHandCursor;onClicked:backend.cancelCalibration()}} }
                Row {
                    width:parent.width;height:f(68);spacing:0
                    Repeater {
                        model:["Set Zero","Set 20 m","Done"]
                        Item { width:parent.width/3;height:parent.height;Rectangle{width:f(30);height:f(30);radius:f(15);anchors.horizontalCenter:parent.horizontalCenter;y:0;color:index<=backend.calibrationStep?green:"#1b2024";border.color:index<=backend.calibrationStep?green:"#6b7275"}Text{anchors.horizontalCenter:parent.horizontalCenter;y:f(7);text:index+1;color:index<=backend.calibrationStep?"#101410":fg;font.pixelSize:f(13)}Rectangle{visible:index<2;x:parent.width/2+f(15);y:f(14);width:parent.width-f(30);height:1;color:index<backend.calibrationStep?green:"#62686b"}Text{anchors.horizontalCenter:parent.horizontalCenter;y:f(39);text:modelData;color:fg;font.pixelSize:f(12)} }
                    }
                }
                Rectangle { width:parent.width;height:1;color:"#3b4245" }
                Column { width:parent.width;height:f(280);spacing:f(18);Text{width:parent.width;text:backend.calibrationTitle;color:blue;font.pixelSize:f(22);horizontalAlignment:Text.AlignHCenter}Text{width:parent.width;text:backend.calibrationStep===0?"Set the zero position, then continue.":backend.calibrationStep===1?"Move the skate exactly 20 m, then continue.":"Winch calibration has been saved.";color:fg;font.pixelSize:f(15);horizontalAlignment:Text.AlignHCenter;wrapMode:Text.WordWrap}Rectangle{width:parent.width;height:f(70);radius:f(5);color:"#1b2024";border.color:"#3f4649";Text{anchors.centerIn:parent;width:parent.width-f(24);text:"ⓘ   Ensure the skate is stable at the selected position before saving.";color:muted;font.pixelSize:f(13);horizontalAlignment:Text.AlignHCenter;wrapMode:Text.WordWrap}} }
                Item { width:parent.width;height:f(40);HVButton{anchors.left:parent.left;width:f(110);height:parent.height;text:"Cancel";onClicked:backend.cancelCalibration()}HVButton{anchors.right:winchNextButton.left;anchors.rightMargin:f(12);width:f(110);height:parent.height;text:"Back";enabled:backend.calibrationStep>0;onClicked:backend.calibrationBack()}HVButton{id:winchNextButton;anchors.right:parent.right;width:f(180);height:parent.height;text:backend.calibrationStep===0?"Set Zero & Continue":backend.calibrationStep===1?"Set 20 m & Continue":"Done";selected:true;onClicked:backend.calibrationNext()} }
            }
        }
    }


    // -------------------- JOYSTICK CALIBRATION POPUP --------------------
    Rectangle {
        visible: backend.joystickCalibrationOpen
        anchors.fill: parent
        color: "#99070a0c"
        z: 60
        MouseArea { anchors.fill: parent }
        Panel {
            width: f(720)
            height: f(540)
            anchors.centerIn: parent
            Column {
                anchors.fill: parent
                anchors.margins: f(20)
                spacing: f(14)

                Row {
                    width: parent.width
                    height: f(32)
                    Text { width: parent.width-f(35); text: "Joystick Calibration"; color: blue; font.pixelSize: f(22); font.weight: Font.Medium }
                    Text { width: f(35); text: "×"; color: fg; font.pixelSize: f(26); horizontalAlignment: Text.AlignHCenter; MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.cancelJoystickCalibration() } }
                }

                Row {
                    width: parent.width
                    height: f(68)
                    spacing: 0
                    Repeater {
                        model: ["Set Left", "Set Centre", "Set Right"]
                        Item {
                            width: parent.width/3
                            height: parent.height
                            Rectangle { width:f(30); height:f(30); radius:f(15); anchors.horizontalCenter:parent.horizontalCenter; y:0; color:index<=backend.joystickCalibrationStep?blue:"#1b2024"; border.color:index<=backend.joystickCalibrationStep?blue:"#6b7275" }
                            Text { anchors.horizontalCenter:parent.horizontalCenter; y:f(7); text:index+1; color:index<=backend.joystickCalibrationStep?"#081316":fg; font.pixelSize:f(13) }
                            Rectangle { visible:index<2; x:parent.width/2+f(15); y:f(14); width:parent.width-f(30); height:1; color:index<backend.joystickCalibrationStep?blue:"#62686b" }
                            Text { anchors.horizontalCenter:parent.horizontalCenter; y:f(39); text:modelData; color:index<=backend.joystickCalibrationStep?blue:fg; font.pixelSize:f(12) }
                        }
                    }
                }

                Rectangle { width:parent.width; height:1; color:"#3b4245" }

                Column {
                    width: parent.width
                    height: f(225)
                    spacing: f(12)
                    Text { width:parent.width; text:backend.joystickCalibrationTitle; color:blue; font.pixelSize:f(22); font.weight:Font.Medium; horizontalAlignment:Text.AlignHCenter }
                    Text {
                        width: parent.width
                        text: backend.joystickCalibrationStep===0 ? "Move and hold the joystick fully LEFT, then capture the position." : backend.joystickCalibrationStep===1 ? "Release the joystick to its natural CENTRE position, then capture the centre." : "Move and hold the joystick fully RIGHT, then capture the position to finish calibration."
                        color: fg
                        font.pixelSize: f(14)
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                    }
                    Item {
                        width: parent.width
                        height: f(34)
                        Text { anchors.left:parent.left; anchors.verticalCenter:parent.verticalCenter; text:"LEFT"; color:blue; font.pixelSize:f(11) }
                        Text { anchors.right:parent.right; anchors.verticalCenter:parent.verticalCenter; text:"RIGHT"; color:blue; font.pixelSize:f(11) }
                        Rectangle { id:joyCalTrack; anchors.horizontalCenter:parent.horizontalCenter; anchors.verticalCenter:parent.verticalCenter; width:parent.width-f(120); height:1; color:"#697074" }
                        Rectangle { anchors.verticalCenter:parent.verticalCenter; x:joyCalTrack.x+(joyCalTrack.width-width)*Math.max(0,Math.min(1,(backend.joystickRawValue+1)/2)); width:f(15); height:f(15); radius:f(8); color:blue; border.color:"#50646c"; border.width:f(4) }
                    }
                    Row {
                        width: parent.width
                        height: f(44)
                        spacing: f(12)
                        Repeater {
                            model: [
                                {label:"LEFT", key:"left"},
                                {label:"CENTRE", key:"centre"},
                                {label:"RIGHT", key:"right"}
                            ]
                            Item {
                                width:(parent.width-f(24))/3
                                height:parent.height
                                Text { anchors.left:parent.left; anchors.verticalCenter:parent.verticalCenter; width:f(58); text:modelData.label; color:blue; font.pixelSize:f(10) }
                                HVReadout { anchors.right:parent.right; width:parent.width-f(62); height:f(31); anchors.verticalCenter:parent.verticalCenter; text:String(backend.joystickCalibrationCaptures[modelData.key]) }
                            }
                        }
                    }
                    Text { width:parent.width; text:"Current Joystick Position:  "+Number(backend.joystickRawValue).toFixed(4); color:muted; font.pixelSize:f(12); horizontalAlignment:Text.AlignHCenter }
                    Text { visible:backend.joystickCalibrationError!==""; width:parent.width; text:backend.joystickCalibrationError; color:red; font.pixelSize:f(12); horizontalAlignment:Text.AlignHCenter; wrapMode:Text.WordWrap }
                }

                Rectangle { width:parent.width; height:f(52); radius:f(5); color:"#1b2024"; border.color:"#3f4649"; Text { anchors.centerIn:parent; width:parent.width-f(24); text:"ⓘ   Winch output is held at zero during calibration and remains inhibited until the joystick is returned to centre."; color:muted; font.pixelSize:f(13); horizontalAlignment:Text.AlignHCenter; wrapMode:Text.WordWrap } }

                Item {
                    width: parent.width
                    height: f(40)
                    HVButton { anchors.left:parent.left; width:f(110); height:parent.height; text:"Cancel"; onClicked:backend.cancelJoystickCalibration() }
                    HVButton { anchors.right:joyNextButton.left; anchors.rightMargin:f(12); width:f(110); height:parent.height; text:"Back"; enabled:backend.joystickCalibrationStep>0; onClicked:backend.joystickCalibrationBack() }
                    HVButton { id:joyNextButton; anchors.right:parent.right; width:f(190); height:parent.height; text:backend.joystickCalibrationStep===0?"Set Left & Continue":backend.joystickCalibrationStep===1?"Set Centre & Continue":"Set Right & Done"; selected:true; accent:blue; onClicked:backend.joystickCalibrationNext() }
                }
            }
        }
    }

}
