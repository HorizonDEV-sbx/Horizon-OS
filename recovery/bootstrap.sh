#!/bin/bash
# Base di Horizon Recovery (chiamato dallo stage 96): debootstrap minimo + recovery/packages.list
set -e
C=/work/recovery/chroot; mkdir -p /work/recovery
source /src/build/lib.sh; CHROOT=$C
if [ ! -f /work/recovery/.boot ]; then rm -rf $C; debootstrap --variant=minbase --arch=amd64 --include=ca-certificates resolute $C http://archive.ubuntu.com/ubuntu; touch /work/recovery/.boot; fi
cp /work/chroot/etc/apt/sources.list.d/ubuntu.sources $C/etc/apt/sources.list.d/; rm -f $C/etc/apt/sources.list
mkdir -p $C/etc/dpkg/dpkg.cfg.d
printf 'path-exclude=/usr/share/doc/*\npath-include=/usr/share/doc/*/copyright\npath-exclude=/usr/share/man/*\npath-exclude=/usr/share/locale/*\npath-include=/usr/share/locale/it*\npath-exclude=/usr/share/info/*\n' > $C/etc/dpkg/dpkg.cfg.d/recovery
mkdir -p $C/var/cache/apt/archives; cp -n /work/debcache/*.deb $C/var/cache/apt/archives/ 2>/dev/null || true
trap chroot_umount EXIT; chroot_mount
in_chroot apt-get update -q >/dev/null
mapfile -t P < <(read_list /src/recovery/packages.list)
in_chroot apt-get install -y -q --no-install-recommends "${P[@]}"
du -shx --exclude=proc --exclude=sys $C $C/usr/lib/firmware $C/usr/lib/modules || true; in_chroot apt-get clean; touch /work/recovery/.base; echo RECOVERY-BASE-OK
