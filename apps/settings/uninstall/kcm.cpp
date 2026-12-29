#include "../common/horizonkcm.h"

#include <KPluginFactory>

class UninstallKcm : public HorizonKcm
{
    Q_OBJECT
public:
    UninstallKcm(QObject *parent, const KPluginMetaData &data)
        : HorizonKcm(parent, data, QStringLiteral("/usr/lib/horizon/apps/uninstall/engine.py"), {QStringLiteral("check"), QStringLiteral("--json")})
    {
    }
};

K_PLUGIN_CLASS_WITH_JSON(UninstallKcm, "kcm_horizon_uninstall.json")

#include "kcm.moc"
