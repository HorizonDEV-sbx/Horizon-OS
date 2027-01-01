#!/bin/bash
# Dentro il contenitore di sviluppo: compila, avvia KWin senza schermo con horizon-shell e fotografa.
#   run.sh [LARGHEZZA] [ALTEZZA] [script con i passi]
set -u
W=${1:-1440}; H=${2:-900}; STEPS=${3:-}
cmake -G Ninja -S /src -B /b -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_INSTALL_PREFIX=/usr >/tmp/cmake.log 2>&1 || { tail -30 /tmp/cmake.log; exit 1; }
cmake --build /b 2>&1 | grep -E 'error|warning:|FAILED' ; [ -x /b/horizon-shell ] || exit 1
cmake --install /b >/dev/null
setcap -r /usr/bin/kwin_wayland 2>/dev/null
mkdir -p /usr/share/horizon/shell /usr/share/kwin-wayland/effects; ln -sfn /src/qml /usr/share/horizon/shell/qml
cp -r /src/effects/* /usr/share/kwin-wayland/effects/
mkdir -p /usr/share/icons/hicolor/scalable/apps; cp /src/icons/*.svg /usr/share/icons/hicolor/scalable/apps/; cp /src/system/*.desktop /usr/share/applications/
export XDG_RUNTIME_DIR=/tmp/run HOME=/tmp/home XDG_CURRENT_DESKTOP=KDE XDG_SESSION_TYPE=wayland LANG=it_IT.UTF-8 LC_ALL=C.UTF-8 LANGUAGE=it
export KWIN_SCREENSHOT_NO_PERMISSION_CHECKS=1 KWIN_COMPOSE=${KWIN_COMPOSE:-O2} LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORMTHEME=kde KDE_SESSION_VERSION=6 KDE_FULL_SESSION=true
mkdir -p $XDG_RUNTIME_DIR $HOME/.config; chmod 700 $XDG_RUNTIME_DIR
printf '[Plugins]\nhorizon-orizzonteEnabled=true\nsquashEnabled=false\nscaleEnabled=false\nblurEnabled=true\n[Effect-blur]\nBlurStrength=5\nNoiseStrength=0\n' > $HOME/.config/kwinrc
printf '[General]\nColorScheme=BreezeDark\n[Icons]\nTheme=breeze-dark\n[KDE]\nAnimationDurationFactor=%s\n' "${ANIM:-1}" > $HOME/.config/kdeglobals
cat > /tmp/in.sh <<X
kbuildsycoca6 >/dev/null 2>&1
kwin_wayland --virtual --width $W --height $H --no-lockscreen --no-global-shortcuts --socket wayland-9 >/out/kwin.log 2>&1 &
for i in \$(seq 50); do [ -S $XDG_RUNTIME_DIR/wayland-9 ] && break; sleep .1; done
export WAYLAND_DISPLAY=wayland-9 QT_QPA_PLATFORM=wayland
horizon-shell >/out/shell.log 2>&1 &
sleep 4
timeout 60 python3 /src/dev/steps.py $STEPS
kill %2 %1 2>/dev/null
X
timeout -k 3 90 dbus-run-session -- bash /tmp/in.sh
