#include "horizonkcm.h"

#include <QJsonDocument>
#include <QJsonObject>
#include <QProcess>

// Il lavoro continua anche se si passa a un'altra scheda di Impostazioni: per questo vive fuori dalla scheda e non viene
// mai distrutto. Se invece si chiude Impostazioni, il programma si accorge che nessuno ascolta e annulla da solo.
class Runner : public QObject
{
    Q_OBJECT
public:
    static Runner *instance()
    {
        static Runner *r = new Runner;
        return r;
    }

    void start(const QString &engine, const QStringList &args)
    {
        if (busy) {
            return;
        }
        busy = true;
        percent = 0;
        step.clear();
        m_last.clear();
        Q_EMIT changed();
        auto *p = new QProcess(this);
        p->setProcessChannelMode(QProcess::MergedChannels);
        connect(p, &QProcess::readyReadStandardOutput, this, [this, p] {
            while (p->canReadLine()) {
                line(QString::fromUtf8(p->readLine()).trimmed());
            }
        });
        connect(p, &QProcess::errorOccurred, this, [this, p](QProcess::ProcessError e) {
            if (e == QProcess::FailedToStart) {
                p->deleteLater();
                done(false, QStringLiteral("Non riesco ad avviare la richiesta della password"));
            }
        });
        connect(p, &QProcess::finished, this, [this, p](int code) {
            for (const QString &l : QString::fromUtf8(p->readAll()).split(QLatin1Char('\n'))) {
                line(l.trimmed());
            }
            p->deleteLater();
            if (code == 0) {
                done(true, QString());
            } else if (code == 126 || code == 127) {
                done(false, QStringLiteral("Autorizzazione annullata"));
            } else {
                done(false, m_last.isEmpty() ? QStringLiteral("Errore %1").arg(code) : m_last);
            }
        });
        p->start(QStringLiteral("pkexec"), QStringList{engine} + args);
    }

    bool busy = false;
    int percent = 0;
    QString step;

Q_SIGNALS:
    void changed();
    void finished(bool ok, const QString &message);

private:
    void line(const QString &l)
    {
        if (l.startsWith(QLatin1String("PROGRESS "))) {
            percent = l.section(QLatin1Char(' '), 1, 1).toInt();
            const QString text = l.section(QLatin1Char(' '), 2);
            if (!text.isEmpty()) {
                step = text;
            }
            Q_EMIT changed();
        } else if (l.startsWith(QLatin1String("ERROR "))) {
            m_last = l.mid(6);
        }
    }

    void done(bool ok, const QString &message)
    {
        busy = false;
        Q_EMIT changed();
        Q_EMIT finished(ok, message);
    }

    QString m_last;
};

HorizonKcm::HorizonKcm(QObject *parent, const KPluginMetaData &data, const QString &engine, const QStringList &statusArgs)
    : KQuickConfigModule(parent, data)
    , m_engine(engine)
    , m_statusArgs(statusArgs)
    , m_runner(Runner::instance())
{
    setButtons(NoAdditionalButton);
    connect(m_runner, &Runner::changed, this, &HorizonKcm::progressChanged);
    connect(m_runner, &Runner::finished, this, [this](bool ok, const QString &message) {
        m_settling = true;
        m_ok = ok;
        m_message = message;
        refresh();
    });
    refresh();
}

bool HorizonKcm::busy() const
{
    return m_runner->busy || m_settling;
}

int HorizonKcm::percent() const
{
    return m_runner->percent;
}

QString HorizonKcm::step() const
{
    return m_runner->step;
}

void HorizonKcm::refresh()
{
    auto *p = new QProcess(this);
    connect(p, &QProcess::finished, this, [this, p] {
        const QVariantMap info = QJsonDocument::fromJson(p->readAllStandardOutput()).object().toVariantMap();
        p->deleteLater();
        if (m_runner->busy) {
            return; // è già partito un altro lavoro: lo stato si rilegge alla fine
        }
        m_info = info;
        Q_EMIT infoChanged();
        if (m_settling) {
            // prima lo stato nuovo, poi "finito": così la scheda non torna per un attimo alla pagina di prima
            m_settling = false;
            Q_EMIT finished(m_ok, m_message);
            Q_EMIT progressChanged();
        }
    });
    p->start(m_engine, m_statusArgs);
}

void HorizonKcm::run(const QStringList &args)
{
    m_runner->start(m_engine, args);
}

void HorizonKcm::reboot(bool firmware)
{
    auto *p = new QProcess(this);
    connect(p, &QProcess::finished, this, [this, p](int code) {
        const QString text = QString::fromUtf8(p->readAllStandardError()).trimmed();
        p->deleteLater();
        if (code != 0) {
            Q_EMIT finished(false, QStringLiteral("Il riavvio non è riuscito: %1").arg(text));
        }
    });
    p->start(QStringLiteral("systemctl"), firmware ? QStringList{QStringLiteral("reboot"), QStringLiteral("--firmware-setup")} : QStringList{QStringLiteral("reboot")});
}

#include "horizonkcm.moc"
