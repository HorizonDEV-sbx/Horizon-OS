#include "guard.h"
#include "store.h"
#include <KWindowSystem>
#include <QCommandLineParser>
#include <QDBusConnection>
#include <QDBusInterface>
#include <QDir>
#include <QFileInfo>
#include <QGuiApplication>
#include <QIcon>
#include <QLibraryInfo>
#include <QLocale>
#include <QLoggingCategory>
#include <QQmlApplicationEngine>
#include <QQuickWebEngineProfile>
#include <QRegularExpression>
#include <QStandardPaths>
#include <QStyleHints>
#include <QTranslator>
#include <QWebEngineCookieStore>
#include <QtWebEngineQuick/qtwebenginequickglobal.h>

// Una sola copia in esecuzione: le altre le passano gli indirizzi
class Door : public QObject
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.horizon.browser")
public:
    using QObject::QObject;
public Q_SLOTS:
    void Open(const QStringList &urls, const QString &mode, const QString &token)
    {
        if (!token.isEmpty()) {
            qputenv("XDG_ACTIVATION_TOKEN", token.toUtf8());
            KWindowSystem::setCurrentXdgActivationToken(token);
        }
        Q_EMIT asked(urls, mode);
    }
Q_SIGNALS:
    Q_SCRIPTABLE void unused();
    void asked(const QStringList &urls, const QString &mode);
};

// Preparazione dei profili che in QML non si può fare
class Setup : public QObject
{
    Q_OBJECT
public:
    Setup(Guard *g, QObject *parent) : QObject(parent), m_guard(g) {}
    Q_INVOKABLE void prepare(QQuickWebEngineProfile *p)
    {
        p->setUrlRequestInterceptor(m_guard);
        // Alcuni siti rifiutano i browser che non conoscono: ci presentiamo come il Chromium che siamo
        p->setHttpUserAgent(p->httpUserAgent().remove(QRegularExpression(QStringLiteral("QtWebEngine/\\S+ "))));
        QString lang = QLocale().uiLanguages().join(QLatin1Char(','));
        p->setHttpAcceptLanguage(lang.isEmpty() ? QStringLiteral("it-IT,it,en") : lang);
    }
    // Cancella i cookie (si esce da tutti i siti) e le copie temporanee delle pagine
    Q_INVOKABLE void clearSites(QQuickWebEngineProfile *p)
    {
        p->cookieStore()->deleteAllCookies();
        p->clearHttpCache();
    }
private:
    Guard *m_guard;
};

int main(int argc, char **argv)
{
    QCoreApplication::setApplicationName(QStringLiteral("horizon-browser"));
    QCoreApplication::setApplicationVersion(QStringLiteral("1.2"));
    QLoggingCategory::setFilterRules(QStringLiteral("js=false"));    // i messaggi dei siti non vanno nel registro del PC
    QtWebEngineQuick::initialize();
    QGuiApplication app(argc, argv);
    QGuiApplication::setDesktopFileName(QStringLiteral("org.horizon.browser"));
    QGuiApplication::setApplicationDisplayName(QStringLiteral("Horizon Browser"));
    QGuiApplication::setWindowIcon(QIcon::fromTheme(QStringLiteral("horizon-tile-browser")));
    QGuiApplication::styleHints()->setColorScheme(Qt::ColorScheme::Dark);    // il desktop è scuro: i siti che lo sanno fare si adeguano
    QTranslator qtTr;
    if (qtTr.load(QLocale(), QStringLiteral("qt"), QStringLiteral("_"), QLibraryInfo::path(QLibraryInfo::TranslationsPath))) {
        app.installTranslator(&qtTr);
    }

    QCommandLineParser args;
    const QCommandLineOption priv(QStringLiteral("private"), QStringLiteral("Finestra privata")), fresh(QStringLiteral("new-window"), QStringLiteral("Finestra nuova"));
    args.addOptions({priv, fresh});
    args.addHelpOption();
    args.addVersionOption();
    args.addPositionalArgument(QStringLiteral("url"), QStringLiteral("Indirizzi da aprire"));
    args.process(app);
    const QString dir = QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + QStringLiteral("/horizon-browser");
    Store store(dir);
    QStringList urls;
    for (const auto &a : args.positionalArguments()) {
        const QString file = QDir::current().absoluteFilePath(a);
        urls << (QFileInfo::exists(file) ? QUrl::fromLocalFile(file) : store.resolve(a)).toString();
    }
    const QString mode = args.isSet(priv) ? QStringLiteral("private") : args.isSet(fresh) ? QStringLiteral("window") : QString();

    auto bus = QDBusConnection::sessionBus();
    Door door;
    if (bus.isConnected() && !bus.registerService(QStringLiteral("org.horizon.browser"))) {
        QDBusInterface other(QStringLiteral("org.horizon.browser"), QStringLiteral("/"), QStringLiteral("org.horizon.browser"));
        other.setTimeout(5000);
        const auto r = other.call(QStringLiteral("Open"), urls, mode, qEnvironmentVariable("XDG_ACTIVATION_TOKEN"));
        if (r.type() != QDBusMessage::ErrorMessage) {
            return 0;
        }
        qWarning("L'altra finestra non risponde: %s", qPrintable(r.errorMessage()));
        return 1;    // due copie sugli stessi dati li rovinerebbero
    }
    bus.registerObject(QStringLiteral("/"), &door, QDBusConnection::ExportAllSlots);

    Guard guard;
    Setup setup(&guard, &app);
    qmlRegisterSingletonInstance("org.horizon.browser", 1, 0, "Store", &store);
    qmlRegisterSingletonInstance("org.horizon.browser", 1, 0, "Guard", &guard);
    qmlRegisterSingletonInstance("org.horizon.browser", 1, 0, "Setup", &setup);
    QQmlApplicationEngine engine;
    engine.setInitialProperties({{QStringLiteral("firstUrls"), urls}, {QStringLiteral("firstMode"), mode}, {QStringLiteral("dataDir"), dir}});
    engine.load(QUrl::fromLocalFile(qEnvironmentVariable("HORIZON_BROWSER_DATA", QStringLiteral("/usr/share/horizon/browser")) + QStringLiteral("/qml/Main.qml")));
    if (engine.rootObjects().isEmpty()) {
        return 1;
    }
    QObject *root = engine.rootObjects().constFirst();
    QObject::connect(&door, &Door::asked, root, [root](const QStringList &u, const QString &m) {
        QMetaObject::invokeMethod(root, "openUrls", Q_ARG(QVariant, u), Q_ARG(QVariant, m));
    });
    return app.exec();
}
#include "main.moc"
