#include "conf.h"
#include <KService>
#include <QFile>
#include <QFileInfo>
#include <QStandardPaths>

static QString path()
{
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + QStringLiteral("/horizonshellrc");
}

Conf::Conf(QObject *parent)
    : QObject(parent), m_s(path(), QSettings::IniFormat), m_defaultTint(QStringLiteral("azzurro"))
{
    // La Workstation parte in grafite
    QFile os(QStringLiteral("/etc/os-release"));
    if (os.open(QIODevice::ReadOnly) && os.readAll().contains("VARIANT_ID=workstation")) {
        m_defaultTint = QStringLiteral("grafite");
    }
    if (!QFile::exists(path())) {
        m_s.setValue(QStringLiteral("Versione"), 1);
        m_s.sync();
    }
    connect(&m_w, &QFileSystemWatcher::fileChanged, this, [this] {
        m_s.sync();
        watch();
        Q_EMIT changed();
    });
    watch();
}

void Conf::watch()
{
    if (!m_w.files().contains(path())) {
        m_w.addPath(path());   // QSettings sostituisce il file: va riagganciato
    }
}

void Conf::set(const QString &key, const QVariant &v)
{
    if (m_s.value(key) == v) {
        return;
    }
    m_s.setValue(key, v);
    m_s.sync();
    watch();
    Q_EMIT changed();
}

static QString oneOf(const QString &v, const QStringList &ok, const QString &def)
{
    return ok.contains(v) ? v : def;
}

QString Conf::motion() const
{
    return oneOf(m_s.value(QStringLiteral("Animazioni")).toString(), {QStringLiteral("leggere"), QStringLiteral("ricche"), QStringLiteral("spettacolari")}, QStringLiteral("ricche"));
}

QString Conf::tint() const
{
    return oneOf(m_s.value(QStringLiteral("Colore")).toString(), {QStringLiteral("azzurro"), QStringLiteral("viola"), QStringLiteral("grafite")}, m_defaultTint);
}

qreal Conf::hour() const
{
    bool ok = false;
    const qreal h = m_s.value(QStringLiteral("Ora"), -1).toDouble(&ok);
    return ok && h >= 0 && h <= 24 ? h : -1;
}

qreal Conf::transparency() const
{
    bool ok = false;
    const qreal t = m_s.value(QStringLiteral("Trasparenza"), 0.6).toDouble(&ok);
    return ok ? qBound(0.0, t, 1.0) : 0.6;
}

bool Conf::welcomed() const
{
    return m_s.value(QStringLiteral("Benvenuto"), false).toBool();
}

QStringList Conf::pinned() const
{
    // Horizon Browser c'è sempre; accanto, l'altro browser scelto all'installazione (Firefox, o Opera dei PC aggiornati)
    QFile other(QStringLiteral("/etc/horizon-browser"));
    const QString browser = other.open(QIODevice::ReadOnly) ? QString::fromUtf8(other.readAll()).trimmed() : QString();
    QStringList l = m_s.value(QStringLiteral("Dock"), QStringList{
        QStringLiteral("applications:org.kde.dolphin.desktop"),
        QStringLiteral("applications:org.horizon.browser.desktop"),
        QStringLiteral("applications:") + browser,
        QStringLiteral("applications:org.kde.kate.desktop"),
        QStringLiteral("applications:org.kde.konsole.desktop"),
        QStringLiteral("applications:org.horizon.appstore.desktop"),
        QStringLiteral("applications:systemsettings.desktop"),
    }).toStringList();
    // Un'app disinstallata non lascia un buco nel dock
    l.removeDuplicates();
    l.removeIf([](const QString &u) {
        return u.startsWith(QLatin1String("applications:")) && !KService::serviceByStorageId(u.mid(13).section(QLatin1Char('?'), 0, 0));
    });
    return l;
}
