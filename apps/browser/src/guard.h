// Blocca i siti che tracciano (trackers.txt) quando li carica un altro sito, e chiede ai siti di non vendere i dati.
#pragma once
#include <QHash>
#include <QSet>
#include <QWebEngineUrlRequestInterceptor>

class Guard : public QWebEngineUrlRequestInterceptor
{
    Q_OBJECT
    Q_PROPERTY(bool enabled MEMBER m_enabled NOTIFY enabledChanged)
public:
    explicit Guard(QObject *parent = nullptr);
    void interceptRequest(QWebEngineUrlRequestInfo &info) override;
    Q_INVOKABLE int blocked(const QUrl &page) const { return m_count.value(page.host()); }
    // true se l'indirizzo appartiene a un tracciatore diverso dal sito aperto
    bool isTracker(const QString &host, const QString &site) const;
Q_SIGNALS:
    void enabledChanged();
    void blockedChanged(const QString &host);
private:
    bool m_enabled = true;
    QSet<QString> m_hosts;
    QHash<QString, int> m_count;
};
