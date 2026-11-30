#!/bin/bash
# Eseguito come root dall'app Aggiornamenti dopo l'installazione dei pacchetti (argomento: versione).
set -e
echo "post-update $1"
systemctl daemon-reload || true
# Tema di Plymouth e moduli nuovi nell'initramfs; menu GRUB con l'eventuale nuovo kernel
update-initramfs -u
update-grub 2>&1 | tail -3
# 0.2.5: aggiornamenti via Internet (unità utente nuova, attiva per tutti dal prossimo accesso)
systemctl --global enable horizon-update-online.timer 2>/dev/null || true
