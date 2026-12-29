#include "../common/horizonkcm.h"

#include <KPluginFactory>

class SoftlockKcm : public HorizonKcm
{
    Q_OBJECT
public:
    SoftlockKcm(QObject *parent, const KPluginMetaData &data)
        : HorizonKcm(parent, data, QStringLiteral("/usr/lib/horizon/apps/softlock/engine.py"), {QStringLiteral("status"), QStringLiteral("--json")})
    {
    }
};

K_PLUGIN_CLASS_WITH_JSON(SoftlockKcm, "kcm_horizon_softlock.json")

#include "kcm.moc"
