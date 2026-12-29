// Base delle schede di Horizon in Impostazioni: legge lo stato da un programma di Horizon e lo esegue con pkexec.
#pragma once

#include <KQuickConfigModule>
#include <QVariantMap>

class Runner;

class HorizonKcm : public KQuickConfigModule
{
    Q_OBJECT
    Q_PROPERTY(QVariantMap info READ info NOTIFY infoChanged)
    Q_PROPERTY(bool busy READ busy NOTIFY progressChanged)
    Q_PROPERTY(int percent READ percent NOTIFY progressChanged)
    Q_PROPERTY(QString step READ step NOTIFY progressChanged)

public:
    HorizonKcm(QObject *parent, const KPluginMetaData &data, const QString &engine, const QStringList &statusArgs);

    QVariantMap info() const { return m_info; }
    bool busy() const;
    int percent() const;
    QString step() const;

    void refresh();
    Q_INVOKABLE void run(const QStringList &args);                      // engine come amministratore (chiede la password)
    Q_INVOKABLE void reboot(bool firmware);

Q_SIGNALS:
    void infoChanged();
    void progressChanged();
    void finished(bool ok, const QString &message);

private:
    QString m_engine;
    QStringList m_statusArgs;
    QVariantMap m_info;
    bool m_ok = false;
    QString m_message;
    bool m_settling = false;      // lavoro finito, stato nuovo non ancora letto
    Runner *m_runner;
};
