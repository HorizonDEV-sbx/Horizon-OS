// Icone delle app in background (StatusNotifierItem) e i loro menu (com.canonical.dbusmenu)
#pragma once
#include <QDBusArgument>
#include <QDBusContext>
#include <QDBusServiceWatcher>
#include <QIcon>
#include <QObject>
#include <QVariantList>

class Tray : public QObject, protected QDBusContext
{
    Q_OBJECT
    Q_PROPERTY(QVariantList items READ items NOTIFY itemsChanged)   // id, title, icon, attention, menu
public:
    explicit Tray(QObject *parent = nullptr);
    QVariantList items() const { return m_items; }
    Q_INVOKABLE void activate(const QString &id, int x, int y);
    Q_INVOKABLE void secondary(const QString &id, int x, int y);
    Q_INVOKABLE void openMenu(const QString &id);
    Q_INVOKABLE void choose(const QString &id, int entry);
Q_SIGNALS:
    void itemsChanged();
    void menuReady(const QString &id, const QVariantList &entries);   // id, text, enabled, separator, checked, depth
public Q_SLOTS:
    void added(const QString &full);
    void removed(const QString &full);
    void touched();
private:
    void refresh(const QString &full);
    void registerHost();
    QVariantList m_items;
};
