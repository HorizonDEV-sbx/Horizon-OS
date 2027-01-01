#include "conf.h"
#include "desk.h"
#include "landscape.h"
#include "osd.h"
#include "tray.h"
#include <QDBusConnection>
#include <QDBusConnectionInterface>
#include <QGuiApplication>
#include <QIcon>
#include <QQmlApplicationEngine>

int main(int argc, char **argv)
{
    // Una shell non deve sparire se KWin riparte: Qt si ricollega
    qputenv("QT_WAYLAND_RECONNECT", "1");
    QGuiApplication app(argc, argv);
    QGuiApplication::setApplicationName(QStringLiteral("horizon-shell"));
    QGuiApplication::setDesktopFileName(QStringLiteral("org.horizon.shell"));
    QGuiApplication::setApplicationDisplayName(QStringLiteral("Horizon"));
    QGuiApplication::setQuitOnLastWindowClosed(false);
    QGuiApplication::setDesktopSettingsAware(true);

    Conf conf;
    Desk desk;
    Osd osd;
    Tray tray;
    ShellService service;
    QObject::connect(&service, &ShellService::launcherRequested, &desk, &Desk::launcherRequested);
    auto bus = QDBusConnection::sessionBus();
    bus.registerObject(QStringLiteral("/org/kde/osdService"), &osd, QDBusConnection::ExportAllSlots | QDBusConnection::ExportScriptableSignals);
    bus.registerObject(QStringLiteral("/PlasmaShell"), &service, QDBusConnection::ExportAllSlots);
    bus.registerService(QStringLiteral("org.horizon.shell"));

    qmlRegisterSingletonInstance("org.horizon.shell", 1, 0, "Conf", &conf);
    qmlRegisterSingletonInstance("org.horizon.shell", 1, 0, "Desk", &desk);
    qmlRegisterSingletonInstance("org.horizon.shell", 1, 0, "Osd", &osd);
    qmlRegisterSingletonInstance("org.horizon.shell", 1, 0, "Tray", &tray);
    qmlRegisterType<Landscape>("org.horizon.shell", 1, 0, "Landscape");

    // Anche gli effetti di KWin seguono il livello scelto
    QString motion;
    auto speed = [&] {
        if (conf.motion() != motion) {
            motion = conf.motion();
            desk.animationSpeed(motion == QLatin1String("leggere") ? 0.38 : motion == QLatin1String("spettacolari") ? 1.8 : 1.0);
        }
    };
    QObject::connect(&conf, &Conf::changed, &app, speed);
    speed();

    QQmlApplicationEngine engine;
    const QString dir = qEnvironmentVariable("HORIZON_SHELL_QML", QStringLiteral("/usr/share/horizon/shell/qml"));
    engine.load(QUrl::fromLocalFile(dir + QStringLiteral("/Main.qml")));
    if (engine.rootObjects().isEmpty()) {
        return 1;
    }
    // Il nome si prende a interfaccia pronta: systemd (Type=dbus) lo usa per capire che il desktop c'è
    // In coda: se un desktop che si sta chiudendo lo tiene ancora, lo prendiamo appena si libera
    if (bus.interface()) {
        bus.interface()->registerService(QStringLiteral("org.kde.plasmashell"), QDBusConnectionInterface::QueueService);
    }
    return app.exec();
}
