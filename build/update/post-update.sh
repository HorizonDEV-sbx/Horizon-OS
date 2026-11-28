#!/bin/bash
# Eseguito come root dall'app Aggiornamenti dopo l'installazione dei pacchetti (argomento: versione).
set -e
echo "post-update $1"
systemctl daemon-reload || true
# Tema di Plymouth e moduli nuovi nell'initramfs; menu GRUB con l'eventuale nuovo kernel
update-initramfs -u
update-grub 2>&1 | tail -3
