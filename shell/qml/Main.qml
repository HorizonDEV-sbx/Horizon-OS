import QtQuick
import QtQml
import org.kde.taskmanager as TaskManager
import org.horizon.shell

QtObject {
    id: shell
    readonly property TaskManager.TasksModel tasks: TaskManager.TasksModel {
        launcherList: Conf.pinned
        groupMode: TaskManager.TasksModel.GroupApplications
        sortMode: TaskManager.TasksModel.SortManual
        launchInPlace: true
        separateLaunchers: false
        onLauncherListChanged: if (ready) Conf.pinned = launcherList
        property bool ready: false
        Component.onCompleted: ready = true
    }
    readonly property Instantiator screens: Instantiator {
        model: Qt.application.screens
        delegate: Screen_ { required property var modelData; required property int index; screen: modelData; primary: index === 0; tasks: shell.tasks }
    }
}
