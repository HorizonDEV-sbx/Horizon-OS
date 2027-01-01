// Preferenze del desktop (~/.config/horizonshellrc). Cambiano subito, anche se le scrive un altro programma.
#pragma once
#include <QFileSystemWatcher>
#include <QObject>
#include <QSettings>
#include <QStringList>

class Conf : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QString motion READ motion WRITE setMotion NOTIFY changed)         // leggere, ricche, spettacolari
    Q_PROPERTY(QString tint READ tint WRITE setTint NOTIFY changed)               // azzurro, viola, grafite
    Q_PROPERTY(qreal hour READ hour WRITE setHour NOTIFY changed)                 // -1: segue l'ora vera
    Q_PROPERTY(qreal transparency READ transparency WRITE setTransparency NOTIFY changed) // 0 pieno, 1 massima
    Q_PROPERTY(bool welcomed READ welcomed WRITE setWelcomed NOTIFY changed)
    Q_PROPERTY(QStringList pinned READ pinned WRITE setPinned NOTIFY changed)
public:
    explicit Conf(QObject *parent = nullptr);
    QString motion() const;
    QString tint() const;
    qreal hour() const;
    qreal transparency() const;
    bool welcomed() const;
    QStringList pinned() const;
    void setMotion(const QString &v) { set(QStringLiteral("Animazioni"), v); }
    void setTint(const QString &v) { set(QStringLiteral("Colore"), v); }
    void setHour(qreal v) { set(QStringLiteral("Ora"), v); }
    void setTransparency(qreal v) { set(QStringLiteral("Trasparenza"), qBound(0.0, v, 1.0)); }
    void setWelcomed(bool v) { set(QStringLiteral("Benvenuto"), v); }
    void setPinned(const QStringList &v) { set(QStringLiteral("Dock"), v); }
Q_SIGNALS:
    void changed();
private:
    void set(const QString &key, const QVariant &v);
    void watch();
    QSettings m_s;
    QFileSystemWatcher m_w;
    QString m_defaultTint;
};
