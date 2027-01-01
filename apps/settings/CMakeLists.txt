# Schede di Horizon OS in Impostazioni (System Settings). Le compila build/stages/60-horizon-apps.sh nel container di build.
cmake_minimum_required(VERSION 3.22)
project(horizon-settings LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)

find_package(ECM 6.0 REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${ECM_MODULE_PATH})
include(KDEInstallDirs)
include(KDECMakeSettings)
include(KDECompilerSettings NO_POLICY_SCOPE)
find_package(Qt6 REQUIRED COMPONENTS Core Qml Quick)
find_package(KF6 REQUIRED COMPONENTS CoreAddons KCMUtils)

add_subdirectory(softlock)
add_subdirectory(uninstall)
add_subdirectory(desktop)
