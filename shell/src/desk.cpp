#include "desk.h"
#include <KApplicationTrader>
#include <KGlobalAccel>
#include <KIO/ApplicationLauncherJob>
#include <KService>
#include <KSycoca>
#include <KWindowEffects>
#include <KWindowSystem>
#include <QAction>
#include <QCollator>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusPendingCall>
#include <QDBusPendingReply>
#include <QDBusPendingCallWatcher>
#include <QDBusVariant>
#include <QFile>
#include <QPainterPath>
#include <QProcess>
#include <QQuickWindow>
#include <QRegion>
#include <QSettings>
#include <QStandardPaths>

Desk::Desk(QObject *parent) : QObject(parent)
{
    connect(KSycoca::self(), &KSycoca::databaseChanged, this, &Desk::appsChanged);
    connect(KWindowSystem::self(), &KWindowSystem::showingDesktopChanged, this, &Desk::showingDesktopChanged);
    auto *a = new QAction(tr("Apri tutte le app"), this);
    a->setObjectName(QStringLiteral("tutte-le-app"));
    a->setProperty("componentName", QStringLiteral("horizon-shell"));
    a->setProperty("componentDisplayName", QStringLiteral("Horizon"));
    connect(a, &QAction::triggered, this, &Desk::launcherRequested);
    const QList<QKeySequence> keys{QKeySequence(Qt::Key_Meta), QKeySequence(Qt::ALT | Qt::Key_F1)};
    KGlobalAccel::self()->setDefaultShortcut(a, keys);
    // La prima volta i tasti si impongono; poi vale quello che la persona sceglie nelle Impostazioni
    QSettings once(QStandardPaths::writableLocation(QStandardPaths::GenericStateLocation) + QStringLiteral("/horizon-shell.ini"), QSettings::IniFormat);
    const bool first = !once.value(QStringLiteral("TastiAssegnati"), false).toBool();
    if (first) {   // chi arriva dal desktop di prima li ha ancora assegnati a plasmashell. Solo ora: dopo sono nostri
        for (const auto &k : keys) {
            KGlobalAccel::stealShortcutSystemwide(k);
        }
    }
    KGlobalAccel::self()->setShortcut(a, keys, first ? KGlobalAccel::NoAutoloading : KGlobalAccel::Autoloading);
    once.setValue(QStringLiteral("TastiAssegnati"), true);
}

// Nomi semplici per le app di sistema
static const QHash<QString, QString> &shortNames()
{
    static const QHash<QString, QString> h{{QStringLiteral("org.kde.dolphin"), Desk::tr("File")}, {QStringLiteral("org.kde.konsole"), Desk::tr("Terminale")}, {QStringLiteral("org.kde.kate"), Desk::tr("Note")},
                                          
                                           {QStringLiteral("systemsettings"), Desk::tr("Impostazioni")}};
    return h;
}

QString Desk::name(const QString &appId, const QString &fallback) const
{
    return shortNames().value(appId.endsWith(QLatin1String(".desktop")) ? appId.chopped(8) : appId, fallback);
}

QVariantList Desk::apps(const QString &query) const
{
    const QString q = query.trimmed();
    KService::List l = KApplicationTrader::query([&q](const KService::Ptr &s) {
        if (s->noDisplay() || !s->showInCurrentDesktop() || s->exec().isEmpty()) {
            return false;
        }
        return q.isEmpty() || (s->name() + shortNames().value(s->desktopEntryName())).contains(q, Qt::CaseInsensitive) || s->genericName().contains(q, Qt::CaseInsensitive)
            || s->keywords().join(QLatin1Char(' ')).contains(q, Qt::CaseInsensitive);
    });
    QCollator c;
    c.setCaseSensitivity(Qt::CaseInsensitive);
    auto shown = [](const KService::Ptr &s) { return shortNames().value(s->desktopEntryName(), s->name()); };
    std::sort(l.begin(), l.end(), [&](const KService::Ptr &a, const KService::Ptr &b) {
        if (!q.isEmpty()) {   // prima le app il cui nome comincia con il testo cercato
            const bool sa = shown(a).startsWith(q, Qt::CaseInsensitive), sb = shown(b).startsWith(q, Qt::CaseInsensitive);
            if (sa != sb) {
                return sa;
            }
        }
        return c.compare(shown(a), shown(b)) < 0;
    });
    QVariantList out;
    for (const auto &s : std::as_const(l)) {
        out << QVariantMap{{QStringLiteral("name"), shown(s)}, {QStringLiteral("id"), s->storageId()},
                           {QStringLiteral("icon"), icon(s->desktopEntryName(), s->icon())}};
    }
    return out;
}

QString Desk::icon(const QString &appId, const QString &fallback) const
{
    static const QHash<QString, QString> map{
        {QStringLiteral("org.kde.dolphin"), QStringLiteral("file")}, {QStringLiteral("org.kde.kate"), QStringLiteral("note")},
        {QStringLiteral("org.kde.konsole"), QStringLiteral("terminale")}, {QStringLiteral("systemsettings"), QStringLiteral("impostazioni")},
        {QStringLiteral("org.horizon.appstore"), QStringLiteral("appstore")}, {QStringLiteral("org.horizon.vault"), QStringLiteral("cassaforte")},
        {QStringLiteral("org.horizon.kinect"), QStringLiteral("kinect")}, {QStringLiteral("org.horizon.vrstation"), QStringLiteral("vrstation")},
        {QStringLiteral("org.horizon.browser"), QStringLiteral("browser")}, {QStringLiteral("org.horizon.workspace"), QStringLiteral("workspace")},
        {QStringLiteral("org.horizon.account"), QStringLiteral("account")}, {QStringLiteral("org.horizon.specsheet"), QStringLiteral("specsheet")},
        {QStringLiteral("org.horizon.update"), QStringLiteral("aggiornamenti")}, {QStringLiteral("org.horizon.neo-diagnostics"), QStringLiteral("diagnostica")},
    };
    QString id = appId;
    if (id.endsWith(QLatin1String(".desktop"))) {
        id.chop(8);
    }
    const auto it = map.constFind(id);
    return it == map.cend() ? fallback : QStringLiteral("horizon-tile-") + *it;
}

void Desk::launch(const QString &storageId)
{
    const KService::Ptr s = KService::serviceByStorageId(storageId);
    if (!s) {
        qWarning() << "app non trovata:" << storageId;
        return;
    }
    (new KIO::ApplicationLauncherJob(s))->start();
}

void Desk::blur(QQuickWindow *w, const QVariantList &rects, qreal radius, bool squareBottom)
{
    if (!w) {
        return;
    }
    QRegion region;
    for (const auto &v : rects) {
        const QRectF r = v.toRectF();
        if (r.width() < 1 || r.height() < 1) {
            continue;
        }
        QPainterPath p;
        p.addRoundedRect(squareBottom ? r.adjusted(0, 0, 0, radius) : r, radius, radius);
        region += QRegion(p.toFillPolygon().toPolygon()).intersected(r.toAlignedRect());
    }
    KWindowEffects::enableBlurBehind(w, !region.isEmpty(), region);
}

void Desk::input(QQuickWindow *w, const QVariantList &rects)
{
    if (!w) {
        return;
    }
    QRegion region;
    for (const auto &v : rects) {
        region += v.toRectF().toAlignedRect();
    }
    w->setMask(region.isEmpty() ? QRegion(-1, -1, 1, 1) : region);
}

void Desk::kwinShortcut(const QString &name)
{
    auto m = QDBusMessage::createMethodCall(QStringLiteral("org.kde.kglobalaccel"), QStringLiteral("/component/kwin"),
                                            QStringLiteral("org.kde.kglobalaccel.Component"), QStringLiteral("invokeShortcut"));
    m << name;
    QDBusConnection::sessionBus().asyncCall(m);
}

void Desk::overview() { kwinShortcut(QStringLiteral("Overview")); }

void Desk::lock()
{
    QDBusConnection::sessionBus().asyncCall(QDBusMessage::createMethodCall(QStringLiteral("org.freedesktop.ScreenSaver"), QStringLiteral("/ScreenSaver"),
                                                                          QStringLiteral("org.freedesktop.ScreenSaver"), QStringLiteral("Lock")));
}

void Desk::logoutPrompt()
{
    QDBusConnection::sessionBus().asyncCall(QDBusMessage::createMethodCall(QStringLiteral("org.kde.LogoutPrompt"), QStringLiteral("/LogoutPrompt"),
                                                                          QStringLiteral("org.kde.LogoutPrompt"), QStringLiteral("promptAll")));
}

// Gli effetti di KWin seguono la velocità generale di KDE: 1 = normale, 0 = spenti
void Desk::animationSpeed(qreal factor)
{
    QProcess::startDetached(QStringLiteral("kwriteconfig6"), {QStringLiteral("--notify"), QStringLiteral("--file"), QStringLiteral("kdeglobals"), QStringLiteral("--group"),
                            QStringLiteral("KDE"), QStringLiteral("--key"), QStringLiteral("AnimationDurationFactor"), QString::number(factor)});
}

bool Desk::blurAvailable() const { return KWindowEffects::isEffectAvailable(KWindowEffects::BlurBehind); }

static QDBusMessage profiles(const QString &method)
{
    return QDBusMessage::createMethodCall(QStringLiteral("net.hadess.PowerProfiles"), QStringLiteral("/net/hadess/PowerProfiles"),
                                          QStringLiteral("org.freedesktop.DBus.Properties"), method);
}

void Desk::readPowerSaver()
{
    auto m = profiles(QStringLiteral("Get"));
    m << QStringLiteral("net.hadess.PowerProfiles") << QStringLiteral("ActiveProfile");
    auto *w = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(m), this);
    connect(w, &QDBusPendingCallWatcher::finished, this, [this, w] {
        const QDBusPendingReply<QDBusVariant> r = *w;
        w->deleteLater();
        const bool ok = !r.isError(), on = ok && r.value().variant().toString() == QLatin1String("power-saver");
        if (ok != m_hasProfiles || on != m_saver) {
            m_hasProfiles = ok;
            m_saver = on;
            Q_EMIT powerSaverChanged();
        }
    });
}

void Desk::setPowerSaver(bool on)
{
    auto m = profiles(QStringLiteral("Set"));
    m << QStringLiteral("net.hadess.PowerProfiles") << QStringLiteral("ActiveProfile")
      << QVariant::fromValue(QDBusVariant(on ? QStringLiteral("power-saver") : QStringLiteral("balanced")));
    auto *w = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(m), this);
    connect(w, &QDBusPendingCallWatcher::finished, this, [this, w] { w->deleteLater(); readPowerSaver(); });
}

bool Desk::showingDesktop() const { return KWindowSystem::showingDesktop(); }
