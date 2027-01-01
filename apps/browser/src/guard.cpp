#include "guard.h"
#include <QFile>
#include <QWebEngineUrlRequestInfo>

static QString listed(const QSet<QString> &set, const QString &host)
{
    for (QString h = host; h.contains(QLatin1Char('.')); h = h.mid(h.indexOf(QLatin1Char('.')) + 1)) {
        if (set.contains(h)) {
            return h;
        }
    }
    return {};
}

Guard::Guard(QObject *parent) : QWebEngineUrlRequestInterceptor(parent)
{
    QFile f(qEnvironmentVariable("HORIZON_BROWSER_DATA", QStringLiteral("/usr/share/horizon/browser")) + QStringLiteral("/trackers.txt"));
    if (f.open(QIODevice::ReadOnly)) {
        while (!f.atEnd()) {
            const QString l = QString::fromUtf8(f.readLine()).trimmed();
            if (!l.isEmpty() && !l.startsWith(QLatin1Char('#'))) {
                m_hosts.insert(l);
            }
        }
    }
}

bool Guard::isTracker(const QString &host, const QString &site) const
{
    const QString t = listed(m_hosts, host);
    return !t.isEmpty() && site != t && !site.endsWith(QLatin1Char('.') + t);
}

void Guard::interceptRequest(QWebEngineUrlRequestInfo &info)
{
    if (!m_enabled) {
        return;
    }
    info.setHttpHeader("Sec-GPC", "1");
    if (info.resourceType() == QWebEngineUrlRequestInfo::ResourceTypeMainFrame) {
        m_count.remove(info.requestUrl().host());
        return;
    }
    const QString site = info.firstPartyUrl().host();
    if (!site.isEmpty() && isTracker(info.requestUrl().host(), site)) {
        info.block(true);
        m_count[site]++;
        Q_EMIT blockedChanged(site);
    }
}
