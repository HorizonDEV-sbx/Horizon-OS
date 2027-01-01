#include "osd.h"

void Osd::volumeChanged(int percent, int)
{
    Q_EMIT osdProgress(percent <= 0 ? QStringLiteral("audio-volume-muted") : percent < 34 ? QStringLiteral("audio-volume-low") : percent < 67 ? QStringLiteral("audio-volume-medium") : QStringLiteral("audio-volume-high"), percent, tr("Volume"));
}
void Osd::microphoneVolumeChanged(int percent) { Q_EMIT osdProgress(percent <= 0 ? QStringLiteral("microphone-sensitivity-muted") : QStringLiteral("microphone-sensitivity-high"), percent, tr("Microfono")); }
void Osd::mediaPlayerVolumeChanged(int percent, const QString &player, const QString &icon) { Q_EMIT osdProgress(icon, percent, player); }
void Osd::screenBrightnessChanged(int percent) { Q_EMIT osdProgress(QStringLiteral("video-display-brightness"), percent, tr("Luminosità")); }
void Osd::screenBrightnessChanged(int percent, const QString &, const QString &, int, const QString &) { screenBrightnessChanged(percent); }
void Osd::keyboardBrightnessChanged(int percent) { Q_EMIT osdProgress(QStringLiteral("input-keyboard-brightness"), percent, tr("Luce tastiera")); }
void Osd::touchpadEnabledChanged(bool on) { Q_EMIT osdText(on ? QStringLiteral("input-touchpad-on") : QStringLiteral("input-touchpad-off"), on ? tr("Touchpad acceso") : tr("Touchpad spento")); }
void Osd::wifiEnabledChanged(bool on) { Q_EMIT osdText(on ? QStringLiteral("network-wireless-on") : QStringLiteral("network-wireless-off"), on ? tr("Wi-Fi acceso") : tr("Wi-Fi spento")); }
void Osd::bluetoothEnabledChanged(bool on) { Q_EMIT osdText(on ? QStringLiteral("preferences-system-bluetooth") : QStringLiteral("preferences-system-bluetooth-inactive"), on ? tr("Bluetooth acceso") : tr("Bluetooth spento")); }
void Osd::wwanEnabledChanged(bool on) { Q_EMIT osdText(QStringLiteral("network-mobile-on"), on ? tr("Rete mobile accesa") : tr("Rete mobile spenta")); }
void Osd::virtualKeyboardEnabledChanged(bool on) { Q_EMIT osdText(QStringLiteral("input-keyboard-virtual"), on ? tr("Tastiera a schermo accesa") : tr("Tastiera a schermo spenta")); }
void Osd::powerManagementInhibitedChanged(bool on) { Q_EMIT osdText(QStringLiteral("speedometer"), on ? tr("Il PC resta acceso") : tr("Il PC può andare a riposo")); }
void Osd::powerProfileChanged(const QString &p)
{
    Q_EMIT osdText(QStringLiteral("speedometer"), p == QLatin1String("performance") ? tr("Prestazioni") : p == QLatin1String("power-saver") ? tr("Risparmio energia") : tr("Equilibrato"));
}
void Osd::kbdLayoutChanged(const QString &layout) { Q_EMIT osdText(QStringLiteral("input-keyboard"), layout); }
void Osd::virtualDesktopChanged(const QString &name) { Q_EMIT osdText(QStringLiteral("virtual-desktops"), name); }
void Osd::showText(const QString &icon, const QString &text) { Q_EMIT osdText(icon, text); }
