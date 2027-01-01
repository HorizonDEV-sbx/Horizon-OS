#!/bin/bash
# Copia il browser nella macchina veloce (shell/dev/vm.sh), lo compila e lo installa
set -eu
cd "$(dirname "$0")/../.."
COPYFILE_DISABLE=1 tar -cf - apps/browser shell/qml | shell/dev/vm.sh ssh 'mkdir -p /root/hz; tar -C /root/hz -xf - 2>/dev/null
  cmake -G Ninja -S /root/hz/apps/browser -B /root/hz/b -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_INSTALL_PREFIX=/usr >/tmp/c.log 2>&1 || { tail -20 /tmp/c.log; exit 1; }
  cmake --build /root/hz/b -j4 2>&1 | grep -E "error|warning:|FAILED" -A4 || true; cmake --install /root/hz/b >/dev/null; true'
