// Dati del browser: preferenze, preferiti, cronologia, schede da riaprire. Tutto in ~/.local/share/horizon-browser, solo sul PC.
#pragma once
#include <QJsonArray>
#include <QJsonObject>
#include <QObject>
#include <QTimer>
#include <QUrl>
#include <QVariantList>

class QQuickWindow;

class Store : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QVariantList bookmarks READ bookmarks NOTIFY bookmarksChanged)
    Q_PROPERTY(QString engine READ engine WRITE setEngine NOTIFY settingsChanged)
    Q_PROPERTY(QStringList engines READ engines CONSTANT)
    Q_PROPERTY(bool restore READ restore WRITE setRestore NOTIFY settingsChanged)
    Q_PROPERTY(bool guard READ guard WRITE setGuard NOTIFY settingsChanged)
    Q_PROPERTY(bool blurAvailable READ blurAvailable CONSTANT)
    Q_PROPERTY(bool isDefault READ isDefault NOTIFY defaultChanged)
public:
    explicit Store(const QString &dir, QObject *parent = nullptr);
    ~Store() override { save(); }
    // Quello che si scrive nella barra: indirizzo se lo sembra, altrimenti una ricerca
    Q_INVOKABLE QUrl resolve(const QString &text) const;
    Q_INVOKABLE bool isSearch(const QString &text) const { return !address(text).isValid(); }
    Q_INVOKABLE QString pretty(const QUrl &url) const;
    Q_INVOKABLE QString titleOf(const QUrl &url) const { return seen(url, QStringLiteral("titolo")); }
    Q_INVOKABLE QString iconOf(const QUrl &url) const { return seen(url, QStringLiteral("icona")); }
    Q_INVOKABLE QVariantList suggest(const QString &text) const;
    Q_INVOKABLE void visit(const QUrl &url, const QString &title, const QString &icon);
    Q_INVOKABLE QVariantList history(const QString &text) const;
    Q_INVOKABLE QVariantList frequent(int n) const;
    Q_INVOKABLE void forget(const QString &url);
    Q_INVOKABLE void clearHistory();
    Q_INVOKABLE bool isBookmark(const QUrl &url) const;
    Q_INVOKABLE void toggleBookmark(const QUrl &url, const QString &title, const QString &icon);
    Q_INVOKABLE void saveSession(const QStringList &urls);
    Q_INVOKABLE QStringList session() const;
    Q_INVOKABLE QString downloadDir() const;
    Q_INVOKABLE QString freeName(const QString &name) const;
    Q_INVOKABLE void open(const QString &path) const;
    Q_INVOKABLE void showInFolder(const QString &path) const;
    Q_INVOKABLE void copy(const QString &text) const;
    Q_INVOKABLE void notify(const QString &title, const QString &text) const;
    Q_INVOKABLE void blur(QQuickWindow *w, const QRectF &rect, qreal radius) const;
    Q_INVOKABLE void makeDefault();
    QVariantList bookmarks() const { return m_bookmarks.toVariantList(); }
    QStringList engines() const;
    QString engine() const { return m_settings.value(QLatin1String("motore")).toString(QStringLiteral("DuckDuckGo")); }
    bool restore() const { return m_settings.value(QLatin1String("riapri")).toBool(true); }
    bool guard() const { return m_settings.value(QLatin1String("protezione")).toBool(true); }
    void setEngine(const QString &v) { set(QStringLiteral("motore"), v); }
    void setRestore(bool v) { set(QStringLiteral("riapri"), v); }
    void setGuard(bool v) { set(QStringLiteral("protezione"), v); }
    bool blurAvailable() const;
    bool isDefault() const;
    void save();
Q_SIGNALS:
    void bookmarksChanged();
    void historyChanged();
    void settingsChanged();
    void defaultChanged();
private:
    QString seen(const QUrl &url, const QString &what) const;     // dalla cronologia
    static QUrl address(const QString &text);
    void set(const QString &k, const QJsonValue &v);
    QString m_dir;
    QJsonArray m_bookmarks, m_session;
    QList<QJsonObject> m_history;      // dalla più recente
    QJsonObject m_settings;
    bool m_dirty = false;
    bool m_madeDefault = false;    // appena scelto: KDE ci mette qualche secondo a rileggere le associazioni
    QTimer m_timer;
};
