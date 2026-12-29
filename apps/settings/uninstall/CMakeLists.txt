kcmutils_add_qml_kcm(kcm_horizon_uninstall SOURCES kcm.cpp ../common/horizonkcm.cpp)
target_link_libraries(kcm_horizon_uninstall PRIVATE Qt6::Core Qt6::Qml Qt6::Quick KF6::CoreAddons KF6::KCMUtils KF6::KCMUtilsQuick)
