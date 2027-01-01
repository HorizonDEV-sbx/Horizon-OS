# Ambiente di sviluppo di horizon-shell: KWin vero, senza schermo, nell'architettura del PC che sviluppa.
FROM ubuntu:26.04
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
  build-essential cmake extra-cmake-modules pkg-config ninja-build \
  qt6-base-dev qt6-base-private-dev qt6-declarative-dev qt6-wayland-dev qt6-svg-dev \
  liblayershellqtinterface-dev libkf6windowsystem-dev libkf6service-dev libkf6i18n-dev libkf6config-dev libkf6kio-dev libkf6globalaccel-dev libkf6dbusaddons-dev \
  kwin-wayland kwin-style-aurorae xwayland dbus dbus-x11 \
  plasma-workspace plasma-pa plasma-nm bluedevil powerdevil kscreen plasma-desktop \
  qml6-module-org-kde-layershell qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtquick-effects qml6-module-qtquick-shapes \
  libgl1-mesa-dri mesa-vulkan-drivers fonts-noto-core breeze dolphin kate konsole systemsettings \
  python3 python3-dbus python3-gi python3-pil procps
