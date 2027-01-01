// Indicatore di volume, luminosità ecc.: i servizi di KDE lo chiedono a org.kde.plasmashell, che qui siamo noi.
#pragma once
#include <QObject>

class Osd : public QObject
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.kde.osdService")
public:
    using QObject::QObject;
public Q_SLOTS:
    void volumeChanged(int percent) { volumeChanged(percent, 100); }
    void volumeChanged(int percent, int maximum);
    void microphoneVolumeChanged(int percent);
    void mediaPlayerVolumeChanged(int percent, const QString &player, const QString &icon);
    void screenBrightnessChanged(int percent);
    void screenBrightnessChanged(int percent, const QString &displayId, const QString &label, int position, const QString &output);
    void brightnessChanged(int percent) { screenBrightnessChanged(percent); }
    void keyboardBrightnessChanged(int percent);
    void touchpadEnabledChanged(bool on);
    void wifiEnabledChanged(bool on);
    void bluetoothEnabledChanged(bool on);
    void wwanEnabledChanged(bool on);
    void virtualKeyboardEnabledChanged(bool on);
    void powerManagementInhibitedChanged(bool on);
    void powerProfileChanged(const QString &profile);
    void kbdLayoutChanged(const QString &layout);
    void virtualDesktopChanged(const QString &name);
    void showText(const QString &icon, const QString &text);
Q_SIGNALS:
    Q_SCRIPTABLE void osdProgress(const QString &icon, int percent, const QString &text);
    Q_SCRIPTABLE void osdText(const QString &icon, const QString &text);
};

// Le poche chiamate di /PlasmaShell usate da altri programmi
class ShellService : public QObject
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.kde.PlasmaShell")
public:
    using QObject::QObject;
public Q_SLOTS:
    void activateLauncherMenu() { Q_EMIT launcherRequested(); }
    void activateLauncherMenu(const QString &) { Q_EMIT launcherRequested(); }
Q_SIGNALS:
    void launcherRequested();
};
