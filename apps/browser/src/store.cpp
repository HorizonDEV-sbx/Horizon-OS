#include "store.h"
#include <KWindowEffects>
#include <QClipboard>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusPendingCall>
#include <QDateTime>
#include <QDesktopServices>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QGuiApplication>
#include <QJsonDocument>
#include <QPainterPath>
#include <QProcess>
#include <QQuickWindow>
#include <QRegion>
#include <QRegularExpression>
#include <QSaveFile>
#include <QStandardPaths>
#include <QUrlQuery>

static constexpr int MaxHistory = 5000;

static const QList<QPair<QString, QString>> &searchers()
{
    static const QList<QPair<QString, QString>> l{
        {QStringLiteral("DuckDuckGo"), QStringLiteral("https://duckduckgo.com/?q=")},
        {QStringLiteral("Google"), QStringLiteral("https://www.google.com/search?q=")},
        {QStringLiteral("Bing"), QStringLiteral("https://www.bing.com/search?q=")},
        {QStringLiteral("Ecosia"), QStringLiteral("https://www.ecosia.org/search?q=")},
        {QStringLiteral("Startpage"), QStringLiteral("https://www.startpage.com/sp/search?query=")},
    };
    return l;
}

static QJsonValue read(const QString &path, const char *key)
{
    QFile f(path);
    return f.open(QIODevice::ReadOnly) ? QJsonDocument::fromJson(f.readAll()).object().value(QLatin1String(key)) : QJsonValue();
}

static void write(const QString &path, const QJsonObject &o)
{
    QSaveFile f(path);      // scrive accanto e poi sostituisce: un'interruzione non rovina i dati
    if (f.open(QIODevice::WriteOnly)) {
        f.setPermissions(QFileDevice::ReadOwner | QFileDevice::WriteOwner);
        f.write(QJsonDocument(o).toJson(QJsonDocument::Compact));
        f.commit();
    }
}

Store::Store(const QString &dir, QObject *parent) : QObject(parent), m_dir(dir)
{
    QDir().mkpath(m_dir);
    QFile::setPermissions(m_dir, QFileDevice::ReadOwner | QFileDevice::WriteOwner | QFileDevice::ExeOwner);
    m_settings = read(m_dir + QStringLiteral("/preferenze.json"), "preferenze").toObject();
    m_bookmarks = read(m_dir + QStringLiteral("/preferiti.json"), "preferiti").toArray();
    m_session = read(m_dir + QStringLiteral("/schede.json"), "schede").toArray();
    const auto h = read(m_dir + QStringLiteral("/cronologia.json"), "cronologia").toArray();
    for (const auto &v : h) {
        m_history << v.toObject();
    }
    m_timer.setSingleShot(true);
    m_timer.setInterval(3000);
    connect(&m_timer, &QTimer::timeout, this, &Store::save);
}

void Store::save()
{
    if (!m_dirty) {
        return;
    }
    m_dirty = false;
    QJsonArray h;
    for (const auto &o : std::as_const(m_history)) {
        h << o;
    }
    write(m_dir + QStringLiteral("/cronologia.json"), {{QStringLiteral("cronologia"), h}});
}

void Store::set(const QString &k, const QJsonValue &v)
{
    if (m_settings.value(k) == v) {
        return;
    }
    m_settings.insert(k, v);
    write(m_dir + QStringLiteral("/preferenze.json"), {{QStringLiteral("preferenze"), m_settings}});
    Q_EMIT settingsChanged();
}

QStringList Store::engines() const
{
    QStringList l;
    for (const auto &s : searchers()) {
        l << s.first;
    }
    return l;
}

QUrl Store::address(const QString &text)
{
    const QString t = text.trimmed();
    static const QRegularExpression scheme(QStringLiteral("^(https?|file|view-source|blob|data|about|chrome)(://|:)\\S*$"), QRegularExpression::CaseInsensitiveOption);
    static const QRegularExpression local(QStringLiteral("^(localhost|\\d{1,3}(\\.\\d{1,3}){3}|\\[[0-9a-f:]+\\]|[a-z0-9-]+\\.(local|lan|home|test|localhost))(:\\d+)?([/?#]\\S*)?$"), QRegularExpression::CaseInsensitiveOption);
    static const QRegularExpression site(QStringLiteral("^([\\p{L}\\p{N}_-]+\\.)+\\p{L}[\\p{L}\\p{N}-]+(:\\d+)?([/?#]\\S*)?$"));
    if (scheme.match(t).hasMatch()) {
        return QUrl(t, QUrl::TolerantMode);
    }
    if (t.startsWith(QLatin1Char('/')) && QFileInfo::exists(t)) {
        return QUrl::fromLocalFile(t);
    }
    if (local.match(t).hasMatch()) {
        return QUrl(QStringLiteral("http://") + t, QUrl::TolerantMode);
    }
    if (site.match(t).hasMatch()) {
        return QUrl(QStringLiteral("https://") + t, QUrl::TolerantMode);
    }
    return {};
}

QUrl Store::resolve(const QString &text) const
{
    if (const QUrl u = address(text); u.isValid()) {
        return u;
    }
    QString base = searchers().first().second;
    for (const auto &s : searchers()) {
        if (s.first == engine()) {
            base = s.second;
        }
    }
    return QUrl::fromEncoded((base.toUtf8() + QUrl::toPercentEncoding(text.trimmed())));
}

QString Store::pretty(const QUrl &url) const
{
    if (url.isEmpty() || url.scheme() == QLatin1String("about")) {
        return {};
    }
    QString h = url.host();
    if (h.isEmpty()) {
        return url.toDisplayString();
    }
    return h.startsWith(QLatin1String("www.")) ? h.mid(4) : h;
}

static QVariantMap entry(const QJsonObject &o) { return o.toVariantMap(); }

static bool matches(const QJsonObject &o, const QStringList &words)
{
    const QString all = o.value(QLatin1String("titolo")).toString() + QLatin1Char(' ') + o.value(QLatin1String("url")).toString();
    return std::all_of(words.begin(), words.end(), [&](const QString &w) { return all.contains(w, Qt::CaseInsensitive); });
}

QVariantList Store::suggest(const QString &text) const
{
    const QStringList words = text.simplified().split(QLatin1Char(' '), Qt::SkipEmptyParts);
    QVariantList out;
    if (words.isEmpty()) {
        return out;
    }
    QSet<QString> seen;
    for (const auto &b : m_bookmarks) {
        const auto o = b.toObject();
        if (out.size() < 3 && matches(o, words)) {
            auto m = entry(o);
            m[QStringLiteral("preferito")] = true;
            out << m;
            seen << o.value(QLatin1String("url")).toString();
        }
    }
    QList<QJsonObject> h;
    for (const auto &o : m_history) {
        if (!seen.contains(o.value(QLatin1String("url")).toString()) && matches(o, words)) {
            h << o;
        }
    }
    // Prima i siti il cui nome comincia così, poi i più visitati
    auto score = [&](const QJsonObject &o) {
        return o.value(QLatin1String("volte")).toInt() + (pretty(QUrl(o.value(QLatin1String("url")).toString())).startsWith(words.first(), Qt::CaseInsensitive) ? 1000 : 0);
    };
    std::stable_sort(h.begin(), h.end(), [&](const auto &a, const auto &b) { return score(a) > score(b); });
    for (const auto &o : std::as_const(h)) {
        if (out.size() >= 6) {
            break;
        }
        out << entry(o);
    }
    return out;
}

void Store::visit(const QUrl &url, const QString &title, const QString &icon)
{
    if (!url.scheme().startsWith(QLatin1String("http"))) {
        return;
    }
    const QString u = url.toString(QUrl::RemoveUserInfo);
    int times = 0;
    for (qsizetype i = 0; i < m_history.size(); ++i) {
        if (m_history[i].value(QLatin1String("url")).toString() == u) {
            times = m_history.takeAt(i).value(QLatin1String("volte")).toInt();
            break;
        }
    }
    m_history.prepend({{QStringLiteral("url"), u}, {QStringLiteral("titolo"), title}, {QStringLiteral("icona"), icon}, {QStringLiteral("volte"), times + 1},
                       {QStringLiteral("ora"), QDateTime::currentSecsSinceEpoch()}});
    if (m_history.size() > MaxHistory) {
        m_history.resize(MaxHistory);
    }
    m_dirty = true;
    m_timer.start();
    Q_EMIT historyChanged();
}

QVariantList Store::history(const QString &text) const
{
    const QStringList words = text.simplified().split(QLatin1Char(' '), Qt::SkipEmptyParts);
    QVariantList out;
    for (const auto &o : m_history) {
        if (matches(o, words)) {
            auto m = entry(o);
            const QDate d = QDateTime::fromSecsSinceEpoch(qint64(o.value(QLatin1String("ora")).toDouble())).date();
            const qint64 ago = d.daysTo(QDate::currentDate());
            m[QStringLiteral("giorno")] = ago <= 0 ? tr("Oggi") : ago == 1 ? tr("Ieri") : QLocale().toString(d, QStringLiteral("d MMMM yyyy"));
            out << m;
            if (out.size() >= 300) {
                break;
            }
        }
    }
    return out;
}

QVariantList Store::frequent(int n) const
{
    QHash<QString, QPair<int, QJsonObject>> by;
    for (const auto &o : m_history) {
        auto &e = by[pretty(QUrl(o.value(QLatin1String("url")).toString()))];
        e.first += o.value(QLatin1String("volte")).toInt();
        if (e.second.isEmpty() || o.value(QLatin1String("url")).toString().size() < e.second.value(QLatin1String("url")).toString().size()) {
            e.second = o;
        }
    }
    auto l = by.values();
    std::sort(l.begin(), l.end(), [](const auto &a, const auto &b) { return a.first > b.first; });
    QVariantList out;
    for (const auto &e : std::as_const(l)) {
        if (out.size() >= n) {
            break;
        }
        out << entry(e.second);
    }
    return out;
}

QString Store::seen(const QUrl &url, const QString &what) const
{
    const QString u = url.toString(QUrl::RemoveUserInfo);
    for (const auto &o : m_history) {
        if (o.value(QLatin1String("url")).toString() == u) {
            return o.value(what).toString();
        }
    }
    return {};
}

void Store::forget(const QString &url)
{
    m_history.removeIf([&](const QJsonObject &o) { return o.value(QLatin1String("url")).toString() == url; });
    m_dirty = true;
    m_timer.start();
    Q_EMIT historyChanged();
}

void Store::clearHistory()
{
    m_history.clear();
    m_dirty = true;
    save();
    Q_EMIT historyChanged();
}

bool Store::isBookmark(const QUrl &url) const
{
    const QString u = url.toString();
    return std::any_of(m_bookmarks.begin(), m_bookmarks.end(), [&](const QJsonValue &v) { return v.toObject().value(QLatin1String("url")).toString() == u; });
}

void Store::toggleBookmark(const QUrl &url, const QString &title, const QString &icon)
{
    const QString u = url.toString();
    bool gone = false;
    for (int i = int(m_bookmarks.size()) - 1; i >= 0; --i) {
        if (m_bookmarks.at(i).toObject().value(QLatin1String("url")).toString() == u) {
            m_bookmarks.removeAt(i);
            gone = true;
        }
    }
    if (!gone && !u.isEmpty()) {
        m_bookmarks.append(QJsonObject{{QStringLiteral("url"), u}, {QStringLiteral("titolo"), title}, {QStringLiteral("icona"), icon}});
    }
    write(m_dir + QStringLiteral("/preferiti.json"), {{QStringLiteral("preferiti"), m_bookmarks}});
    Q_EMIT bookmarksChanged();
}

void Store::saveSession(const QStringList &urls)
{
    m_session = QJsonArray::fromStringList(urls);
    write(m_dir + QStringLiteral("/schede.json"), {{QStringLiteral("schede"), m_session}});
}

QStringList Store::session() const
{
    QStringList l;
    for (const auto &v : m_session) {
        l << v.toString();
    }
    return l;
}

QString Store::downloadDir() const { return QStandardPaths::writableLocation(QStandardPaths::DownloadLocation); }

QString Store::freeName(const QString &name) const
{
    // Il nome lo propone il sito: si tiene solo l'ultima parte e niente nomi nascosti
    QString clean = QFileInfo(name).fileName().remove(QRegularExpression(QStringLiteral("[\\x00-\\x1f/\\\\]")));
    while (clean.startsWith(QLatin1Char('.'))) {
        clean.remove(0, 1);
    }
    if (clean.isEmpty()) {
        clean = tr("scaricato");
    }
    const QDir d(downloadDir());
    const QFileInfo f(clean);
    QString n = clean;
    for (int i = 2; d.exists(n); ++i) {
        n = QStringLiteral("%1 (%2)%3").arg(f.completeBaseName()).arg(i).arg(f.suffix().isEmpty() ? QString() : QLatin1Char('.') + f.suffix());
    }
    return n;
}

void Store::open(const QString &path) const { QDesktopServices::openUrl(QUrl::fromLocalFile(path)); }

void Store::showInFolder(const QString &path) const
{
    auto m = QDBusMessage::createMethodCall(QStringLiteral("org.freedesktop.FileManager1"), QStringLiteral("/org/freedesktop/FileManager1"),
                                            QStringLiteral("org.freedesktop.FileManager1"), QStringLiteral("ShowItems"));
    m << QStringList{QUrl::fromLocalFile(path).toString()} << QString();
    QDBusConnection::sessionBus().asyncCall(m);
}

void Store::copy(const QString &text) const { QGuiApplication::clipboard()->setText(text); }

void Store::notify(const QString &title, const QString &text) const
{
    auto m = QDBusMessage::createMethodCall(QStringLiteral("org.freedesktop.Notifications"), QStringLiteral("/org/freedesktop/Notifications"),
                                            QStringLiteral("org.freedesktop.Notifications"), QStringLiteral("Notify"));
    m << QStringLiteral("Horizon Browser") << 0u << QStringLiteral("horizon-tile-browser") << title << text.toHtmlEscaped() << QStringList()
      << QVariantMap{{QStringLiteral("desktop-entry"), QStringLiteral("org.horizon.browser")}} << -1;
    QDBusConnection::sessionBus().asyncCall(m);
}

bool Store::blurAvailable() const { return KWindowEffects::isEffectAvailable(KWindowEffects::BlurBehind); }

void Store::blur(QQuickWindow *w, const QRectF &rect, qreal radius) const
{
    if (!w) {
        return;
    }
    QPainterPath p;
    p.addRoundedRect(rect.adjusted(0, 0, 0, radius), radius, radius);
    KWindowEffects::enableBlurBehind(w, !rect.isEmpty(), QRegion(p.toFillPolygon().toPolygon()).intersected(rect.toAlignedRect()));
}

bool Store::isDefault() const
{
    QProcess p;
    p.start(QStringLiteral("xdg-mime"), {QStringLiteral("query"), QStringLiteral("default"), QStringLiteral("x-scheme-handler/https")});
    return p.waitForFinished(3000) && p.readAllStandardOutput().trimmed() == "org.horizon.browser.desktop";
}

void Store::makeDefault()
{
    QProcess::execute(QStringLiteral("xdg-mime"), {QStringLiteral("default"), QStringLiteral("org.horizon.browser.desktop"), QStringLiteral("x-scheme-handler/http"),
                                                   QStringLiteral("x-scheme-handler/https"), QStringLiteral("text/html"), QStringLiteral("application/xhtml+xml")});
    Q_EMIT defaultChanged();
}
