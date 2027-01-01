// Ponte fra QML e sistema: elenco delle app, sfocatura di KWin, zone cliccabili, comandi della sessione.
#pragma once
#include <QObject>
#include <QPointer>
#include <QRectF>
#include <QVariantList>

class QQuickWindow;
class QAction;

class Desk : public QObject
{
    Q_OBJECT
    Q_PROPERTY(bool showingDesktop READ showingDesktop NOTIFY showingDesktopChanged)
    Q_PROPERTY(bool blurAvailable READ blurAvailable CONSTANT)
    Q_PROPERTY(bool powerSaver READ powerSaver WRITE setPowerSaver NOTIFY powerSaverChanged)
    Q_PROPERTY(bool hasPowerProfiles READ hasPowerProfiles NOTIFY powerSaverChanged)
public:
    explicit Desk(QObject *parent = nullptr);
    // App installate che contengono il testo (nome, nome generico, parole chiave), in ordine alfabetico
    Q_INVOKABLE QVariantList apps(const QString &query) const;
    Q_INVOKABLE void launch(const QString &storageId);
    // Icona del nuovo stile per le app conosciute, altrimenti quella del tema
    Q_INVOKABLE QString icon(const QString &appId, const QString &fallback) const;
    Q_INVOKABLE QString name(const QString &appId, const QString &fallback) const;
    // Sfocatura dietro i rettangoli arrotondati dati; lista vuota = nessuna
    Q_INVOKABLE void blur(QQuickWindow *w, const QVariantList &rects, qreal radius, bool squareBottom = false);
    // Solo questi rettangoli ricevono il mouse; il resto passa sotto
    Q_INVOKABLE void input(QQuickWindow *w, const QVariantList &rects);
    Q_INVOKABLE void overview();
    Q_INVOKABLE void lock();
    Q_INVOKABLE void logoutPrompt();
    Q_INVOKABLE void animationSpeed(qreal factor);
    Q_INVOKABLE void readPowerSaver();
    bool showingDesktop() const;
    bool blurAvailable() const;
    bool powerSaver() const { return m_saver; }
    bool hasPowerProfiles() const { return m_hasProfiles; }
    void setPowerSaver(bool on);
Q_SIGNALS:
    void appsChanged();
    void launcherRequested();
    void showingDesktopChanged();
    void powerSaverChanged();
private:
    void kwinShortcut(const QString &name);
    bool m_saver = false, m_hasProfiles = false;
};
