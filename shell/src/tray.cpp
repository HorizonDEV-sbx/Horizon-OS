#include "tray.h"
#include <QCoreApplication>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusMetaType>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QImage>
#include <QPixmap>
#include <QtEndian>

struct Pix { int w = 0, h = 0; QByteArray data; };
using PixList = QList<Pix>;
Q_DECLARE_METATYPE(Pix)
QDBusArgument &operator<<(QDBusArgument &a, const Pix &p) { a.beginStructure(); a << p.w << p.h << p.data; a.endStructure(); return a; }
const QDBusArgument &operator>>(const QDBusArgument &a, Pix &p) { a.beginStructure(); a >> p.w >> p.h >> p.data; a.endStructure(); return a; }

struct Entry { int id = 0; QVariantMap props; QList<QDBusVariant> children; };
Q_DECLARE_METATYPE(Entry)
QDBusArgument &operator<<(QDBusArgument &a, const Entry &e) { a.beginStructure(); a << e.id << e.props << e.children; a.endStructure(); return a; }
const QDBusArgument &operator>>(const QDBusArgument &a, Entry &e) { a.beginStructure(); a >> e.id >> e.props >> e.children; a.endStructure(); return a; }

static const QString W = QStringLiteral("org.kde.StatusNotifierWatcher"), I = QStringLiteral("org.kde.StatusNotifierItem"),
                     M = QStringLiteral("com.canonical.dbusmenu"), P = QStringLiteral("org.freedesktop.DBus.Properties");

// "servizio/percorso" → servizio, percorso
static std::pair<QString, QString> split(const QString &full)
{
    const int i = full.indexOf(QLatin1Char('/'));
    return i < 0 ? std::pair{full, QStringLiteral("/StatusNotifierItem")} : std::pair{full.left(i), full.mid(i)};
}

static QDBusMessage call(const QString &full, const QString &iface, const QString &method, const QString &path = {})
{
    const auto [s, p] = split(full);
    return QDBusMessage::createMethodCall(s, path.isEmpty() ? p : path, iface, method);
}

Tray::Tray(QObject *parent) : QObject(parent)
{
    qDBusRegisterMetaType<Pix>();
    qDBusRegisterMetaType<PixList>();
    qDBusRegisterMetaType<Entry>();
    auto bus = QDBusConnection::sessionBus();
    bus.connect(W, QStringLiteral("/StatusNotifierWatcher"), W, QStringLiteral("StatusNotifierItemRegistered"), this, SLOT(added(QString)));
    bus.connect(W, QStringLiteral("/StatusNotifierWatcher"), W, QStringLiteral("StatusNotifierItemUnregistered"), this, SLOT(removed(QString)));
    for (const char *s : {"NewIcon", "NewStatus", "NewTitle", "NewAttentionIcon", "NewToolTip"}) {
        bus.connect({}, {}, I, QLatin1String(s), this, SLOT(touched()));
    }
    auto *w = new QDBusServiceWatcher(W, bus, QDBusServiceWatcher::WatchForRegistration, this);
    connect(w, &QDBusServiceWatcher::serviceRegistered, this, &Tray::registerHost);
    registerHost();
}

void Tray::registerHost()
{
    auto bus = QDBusConnection::sessionBus();
    auto m = QDBusMessage::createMethodCall(W, QStringLiteral("/StatusNotifierWatcher"), W, QStringLiteral("RegisterStatusNotifierHost"));
    m << QStringLiteral("org.kde.StatusNotifierHost-%1").arg(QCoreApplication::applicationPid());
    bus.registerService(m.arguments().first().toString());
    bus.asyncCall(m);
    auto g = QDBusMessage::createMethodCall(W, QStringLiteral("/StatusNotifierWatcher"), P, QStringLiteral("Get"));
    g << W << QStringLiteral("RegisteredStatusNotifierItems");
    auto *c = new QDBusPendingCallWatcher(bus.asyncCall(g), this);
    connect(c, &QDBusPendingCallWatcher::finished, this, [this, c] {
        const QDBusPendingReply<QDBusVariant> r = *c;
        c->deleteLater();
        if (!r.isError()) {
            const auto l = r.value().variant().toStringList();
            for (const QString &s : l) {
                added(s);
            }
        }
    });
}

void Tray::added(const QString &full) { refresh(full); }

void Tray::removed(const QString &full)
{
    if (m_items.removeIf([&](const QVariant &v) { return v.toMap().value(QStringLiteral("id")) == full; })) {
        Q_EMIT itemsChanged();
    }
}

// Un'app ha cambiato icona, titolo o stato
void Tray::touched()
{
    const QString who = message().service();
    const auto list = m_items;
    for (const auto &v : list) {
        const QString id = v.toMap().value(QStringLiteral("id")).toString();
        const QString service = split(id).first;
        if (service == who || !service.startsWith(QLatin1Char(':'))) {
            refresh(id);
        }
    }
}

static QVariant iconOf(const QVariantMap &p, const QString &prefix)
{
    const QString name = p.value(prefix + QStringLiteral("IconName")).toString();
    if (!name.isEmpty()) {
        if (name.startsWith(QLatin1Char('/'))) {
            return QIcon(name);
        }
        const QString dir = p.value(QStringLiteral("IconThemePath")).toString();
        if (!dir.isEmpty() && !QIcon::hasThemeIcon(name)) {
            auto paths = QIcon::fallbackSearchPaths();
            if (!paths.contains(dir)) {
                QIcon::setFallbackSearchPaths(paths << dir);
            }
        }
        return QIcon::fromTheme(name);
    }
    QIcon ic;
    const auto list = qdbus_cast<PixList>(p.value(prefix + QStringLiteral("IconPixmap")));
    for (const Pix &x : list) {
        if (x.w <= 0 || x.h <= 0 || x.w > 1024 || x.h > 1024 || x.data.size() < qsizetype(x.w) * x.h * 4) {
            continue;
        }
        QImage im(x.w, x.h, QImage::Format_ARGB32);
        qFromBigEndian<quint32>(x.data.constData(), qsizetype(x.w) * x.h, im.bits());   // ARGB in ordine di rete
        ic.addPixmap(QPixmap::fromImage(im));
    }
    return ic;
}

void Tray::refresh(const QString &full)
{
    auto m = call(full, P, QStringLiteral("GetAll"));
    m << I;
    auto *c = new QDBusPendingCallWatcher(QDBusConnection::sessionBus().asyncCall(m, 5000), this);
    connect(c, &QDBusPendingCallWatcher::finished, this, [this, c, full] {
        const QDBusPendingReply<QVariantMap> r = *c;
        c->deleteLater();
        if (r.isError()) {
            return removed(full);
        }
        const QVariantMap p = r.value();
        const QString status = p.value(QStringLiteral("Status")).toString();
        const bool attention = status == QLatin1String("NeedsAttention");
        QVariant icon = attention ? iconOf(p, QStringLiteral("Attention")) : QVariant();
        if (icon.value<QIcon>().isNull()) {
            icon = iconOf(p, {});
        }
        const QString title = p.value(QStringLiteral("Title")).toString();
        const QVariantMap it{{QStringLiteral("id"), full}, {QStringLiteral("title"), title.isEmpty() ? p.value(QStringLiteral("Id")).toString() : title},
                             {QStringLiteral("icon"), icon}, {QStringLiteral("attention"), attention}, {QStringLiteral("hidden"), status == QLatin1String("Passive")},
                             {QStringLiteral("menuOnly"), p.value(QStringLiteral("ItemIsMenu")).toBool()},
                             {QStringLiteral("menu"), p.value(QStringLiteral("Menu")).value<QDBusObjectPath>().path()}};
        for (auto &v : m_items) {
            if (v.toMap().value(QStringLiteral("id")) == full) {
                v = it;
                Q_EMIT itemsChanged();
                return;
            }
        }
        m_items << it;
        Q_EMIT itemsChanged();
    });
}

void Tray::activate(const QString &id, int x, int y)
{
    auto m = call(id, I, QStringLiteral("Activate"));
    m << x << y;
    auto *c = new QDBusPendingCallWatcher(QDBusConnection::sessionBus().asyncCall(m), this);
    connect(c, &QDBusPendingCallWatcher::finished, this, [this, c, id] {
        if (c->isError()) {
            openMenu(id);   // alcune app hanno solo il menu
        }
        c->deleteLater();
    });
}

void Tray::secondary(const QString &id, int x, int y)
{
    auto m = call(id, I, QStringLiteral("SecondaryActivate"));
    m << x << y;
    QDBusConnection::sessionBus().asyncCall(m);
}

static QString menuPath(const QVariantList &items, const QString &id)
{
    for (const auto &v : items) {
        const auto m = v.toMap();
        if (m.value(QStringLiteral("id")) == id) {
            return m.value(QStringLiteral("menu")).toString();
        }
    }
    return {};
}

static void flatten(const Entry &e, int depth, QVariantList &out)
{
    for (const QDBusVariant &cv : e.children) {
        const Entry c = qdbus_cast<Entry>(cv.variant());
        if (!c.props.value(QStringLiteral("visible"), true).toBool()) {
            continue;
        }
        QString text = c.props.value(QStringLiteral("label")).toString();
        text.replace(QLatin1String("__"), QLatin1String("\x01")).remove(QLatin1Char('_')).replace(QLatin1Char('\x01'), QLatin1Char('_'));
        out << QVariantMap{{QStringLiteral("id"), c.id}, {QStringLiteral("text"), text}, {QStringLiteral("depth"), depth},
                           {QStringLiteral("enabled"), c.props.value(QStringLiteral("enabled"), true).toBool() && c.children.isEmpty()},
                           {QStringLiteral("separator"), c.props.value(QStringLiteral("type")).toString() == QLatin1String("separator")},
                           {QStringLiteral("checked"), c.props.value(QStringLiteral("toggle-state"), 0).toInt() == 1}};
        if (depth < 3) {
            flatten(c, depth + 1, out);
        }
    }
}

void Tray::openMenu(const QString &id)
{
    const QString path = menuPath(m_items, id);
    if (path.isEmpty()) {
        return;
    }
    auto about = call(id, M, QStringLiteral("AboutToShow"), path);
    about << 0;
    QDBusConnection::sessionBus().asyncCall(about);
    auto m = call(id, M, QStringLiteral("GetLayout"), path);
    m << 0 << -1 << QStringList();
    auto *c = new QDBusPendingCallWatcher(QDBusConnection::sessionBus().asyncCall(m, 5000), this);
    connect(c, &QDBusPendingCallWatcher::finished, this, [this, c, id] {
        const QDBusPendingReply<uint, Entry> r = *c;
        c->deleteLater();
        if (r.isError()) {
            return;
        }
        QVariantList out;
        flatten(r.argumentAt<1>(), 0, out);
        if (!out.isEmpty()) {
            Q_EMIT menuReady(id, out);
        }
    });
}

void Tray::choose(const QString &id, int entry)
{
    auto m = call(id, M, QStringLiteral("Event"), menuPath(m_items, id));
    m << entry << QStringLiteral("clicked") << QVariant::fromValue(QDBusVariant(QString())) << 0u;
    QDBusConnection::sessionBus().asyncCall(m);
}
