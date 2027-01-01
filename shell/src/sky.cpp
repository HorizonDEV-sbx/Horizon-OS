// Modulo QML org.horizon.sky: paesaggio e preferenze anche fuori dal desktop (schermata di blocco)
#include "conf.h"
#include "landscape.h"
#include <QQmlEngine>
#include <QQmlExtensionPlugin>

class SkyPlugin : public QQmlExtensionPlugin
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    void registerTypes(const char *uri) override
    {
        qmlRegisterType<Landscape>(uri, 1, 0, "Landscape");
        qmlRegisterSingletonType<Conf>(uri, 1, 0, "Conf", [](QQmlEngine *, QJSEngine *) -> QObject * { return new Conf; });
    }
};
#include "sky.moc"
