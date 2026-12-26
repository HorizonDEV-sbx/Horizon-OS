#!/bin/bash
# Prova di apps/uninstall/initramfs/horizon-uninstall su un disco finto (file immagine), dentro il container di build:
#   docker run --rm --privileged --entrypoint bash -v "$PWD":/src horizon-os-builder /src/tests/uninstall-disk-test.sh
set -u
[[ -f /.dockerenv ]] || { echo "solo dentro il container"; exit 2; }
T=$(mktemp -d); fails=0
ok() { if eval "$2"; then echo "  ok   $1"; else echo "  NO   $1"; fails=$((fails + 1)); fi; }
# comandi finti: niente riavvio vero
mkdir -p "$T/bin"; ln -s "$(command -v find)" "$T/bin/hz-find"
printf '#!/bin/sh\necho riavvio >> %s/reboot\nkill -9 $PPID\n' "$T" > "$T/bin/reboot"
printf '#!/bin/sh\n:\n' > "$T/bin/sleep"; chmod +x "$T"/bin/*
export PATH=$T/bin:$PATH
S=/src/apps/uninstall/initramfs/horizon-uninstall

make_disk() {  # disco con un sistema finto e file dell'utente dappertutto
  M=$T/m; mkdir -p "$M"; truncate -s 200M "$T/d.img"; mkfs.ext4 -q -F "$T/d.img"; mount -o loop "$T/d.img" "$M"
  mkdir -p "$M"/{usr/bin,usr/lib/x,var/lib/flatpak/app,var/log,opt/app,root,tmp,etc/ssh,etc/NetworkManager/system-connections,boot/grub/i386-pc,boot/efi,proc,sys,dev,run,home/mario/Documenti,"home/mario/.config/con spazi",home/anna,srv/dati,dati-utente,mnt/vuota,media/anna/disco} "$M/horizon-recovery"
  ln -s usr/bin "$M/bin"; ln -s usr/lib "$M/lib"
  echo x > "$M/usr/bin/sh"; echo x > "$M/var/log/l"; echo x > "$M/etc/fstab"; echo m1 > "$M/etc/machine-id"; echo x > "$M/swapfile"
  echo ciao > "$M/home/mario/Documenti/tesi.odt"; echo c > "$M/home/mario/.config/con spazi/a"; echo f > "$M/home/anna/foto.jpg"
  ln -s /usr/bin "$M/home/mario/link"; ln -s /home/mario "$M/usr/verso-home"; ln -s ../home/anna "$M/var/anna"
  echo s > "$M/srv/dati/s"; echo d > "$M/dati-utente/d"; echo q > "$M/media/anna/disco/file-scritto-qui"
  echo k > "$M/boot/vmlinuz-1"; echo i > "$M/boot/initrd.img-1"; echo g > "$M/boot/grub/grub.cfg"; echo m > "$M/boot/grub/i386-pc/m.mod"
  echo q > "$M/horizon-recovery/filesystem.squashfs"
  W=$M/.horizon-uninstall; mkdir -p "$W/etc/NetworkManager/system-connections"
  echo "mario:x:1000" > "$W/etc/passwd"; echo wifi > "$W/etc/NetworkManager/system-connections/casa"; echo "menu nuovo" > "$W/grub.cfg"
  printf "RECOVERY='%s'\nMACHINE='%s'\nBOOT_UUID=''\nESP_UUID=''\nEFI_DROP=''\nREMOVE_GRUB='no'\n" "${1:-yes}" "${2:-m1}" > "$W/plan"
  find "$M/home" "$M/srv" "$M/dati-utente" "$M/media" -printf '%P %m %U %s %l\n' | sort > "$T/prima"
}
run() { rm -f "$T/reboot"; rootmnt=$M sh $S >/dev/null 2>"$T/err"; }
done_disk() { umount "$M"; }

echo "1. rimozione completa"
make_disk; run
mount -o remount,rw "$M"
ok "riavvia alla fine" '[[ -f $T/reboot ]]'
ok "i file dell'utente sono identici" 'diff <(find "$M/home" "$M/srv" "$M/dati-utente" "$M/media" -printf "%P %m %U %s %l\n" | sort) "$T/prima"'
ok "tesi intatta" '[[ $(cat "$M/home/mario/Documenti/tesi.odt") == ciao ]]'
ok "sistema sparito" '[[ ! -e $M/usr && ! -e $M/var && ! -e $M/opt && ! -L $M/bin && ! -e $M/swapfile ]]'
ok "etc ridotto" '[[ -f $M/etc/passwd && -f $M/etc/NetworkManager/system-connections/casa && ! -e $M/etc/ssh ]]'
ok "menu nuovo, moduli GRUB tenuti, kernel tolti" '[[ $(cat "$M/boot/grub/grub.cfg") == "menu nuovo" && -f $M/boot/grub/i386-pc/m.mod && ! -e $M/boot/vmlinuz-1 ]]'
ok "Recovery al suo posto" '[[ -s $M/horizon-recovery/filesystem.squashfs ]]'
ok "piano tolto" '[[ ! -e $M/.horizon-uninstall ]]'
ok "seconda esecuzione: non fa niente" 'run; [[ ! -f $T/reboot && -d $M/home/mario ]]'
done_disk

echo "2. piano di un altro PC"
make_disk yes altro; run
ok "non tocca niente" '[[ ! -f $T/reboot && -f $M/usr/bin/sh && -f $M/etc/fstab ]]'
done_disk

echo "3. Recovery mancante"
make_disk; : > "$M/horizon-recovery/filesystem.squashfs"; run
ok "non tocca niente" '[[ ! -f $T/reboot && -f $M/usr/bin/sh ]]'
done_disk

echo "4. corrente mancata a metà: riprende"
make_disk; touch "$W/started"; find "$M/usr" "$M/etc" -delete; run; mount -o remount,rw "$M"
ok "finisce il lavoro" '[[ -f $T/reboot && ! -e $M/var && -f $M/etc/passwd && ! -e $M/.horizon-uninstall ]]'
ok "file intatti" 'diff <(find "$M/home" "$M/srv" "$M/dati-utente" "$M/media" -printf "%P %m %U %s %l\n" | sort) "$T/prima"'
done_disk

echo "5. radice non impostata o non montata"
for r in "" / "$T/niente"; do rm -f "$T/reboot"; rootmnt=$r sh $S >/dev/null 2>&1; ok "rootmnt='$r' esce subito" '[[ ! -f $T/reboot ]]'; done
echo "errori: $fails"; exit $((fails > 0))
