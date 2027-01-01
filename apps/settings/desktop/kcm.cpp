// Scheda "Desktop di Horizon": le preferenze sono quelle del modulo org.horizon.sky (shell/src/conf.h)
#include <KPluginFactory>
#include <KQuickConfigModule>

class DesktopKcm : public KQuickConfigModule
{
    Q_OBJECT
public:
    DesktopKcm(QObject *parent, const KPluginMetaData &data) : KQuickConfigModule(parent, data) { setButtons(NoAdditionalButton); }
};

K_PLUGIN_CLASS_WITH_JSON(DesktopKcm, "kcm_horizon_desktop.json")

#include "kcm.moc"
