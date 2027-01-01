#!/bin/bash
# Apre il browser nella macchina veloce e mostra i suoi messaggi
cd "$(dirname "$0")/../.."; shell/dev/vm.sh u "pkill -x horizon-browser; sleep 1; (setsid horizon-browser $* > /tmp/hb.log 2>&1 &); sleep ${T:-5}; cat /tmp/hb.log | grep -v portal"
