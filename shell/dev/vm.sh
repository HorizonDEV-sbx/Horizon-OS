#!/bin/bash
# Macchina virtuale di sviluppo (ARM, accelerata). Disco in $HZ_DEVVM (predefinito: work/devvm).
#   vm.sh crea | avvia | ferma | ssh COMANDO | shot FILE.png | aggiorna
set -eu
D=$(cd "$(dirname "$0")/.." && pwd); V=${HZ_DEVVM:-$D/../work/devvm}; mkdir -p "$V"; V=$(cd "$V" && pwd)
S=(ssh -q -i "$V/key" -p 2299 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=2)
case $1 in
crea)
  [ -f "$V/key" ] || ssh-keygen -q -t ed25519 -N '' -f "$V/key" -C sviluppo
  docker run --rm --privileged --platform linux/arm64 -v "$V":/v horizon-shell-vm bash -ec '
    mkdir /r; mount -t tmpfs none /r 2>/dev/null || true
    install -m600 /v/key.pub /root/.ssh/authorized_keys; install -o prova -g prova -m600 /v/key.pub /home/prova/.ssh/authorized_keys
    printf "MODULES=most\n" > /etc/initramfs-tools/conf.d/dev; K=$(ls /lib/modules | tail -1); update-initramfs -c -k $K >/dev/null 2>&1 || update-initramfs -u -k $K
    cp /boot/vmlinuz-$K /v/vmlinuz; cp /boot/initrd.img-$K /v/initrd; chmod 644 /v/vmlinuz /v/initrd
    umount /r; mkdir -p /m; rm -f /v/disk.img; truncate -s 12G /v/disk.img; mkfs.ext4 -q -F /v/disk.img; mount -o loop /v/disk.img /m
    tar -C / --one-file-system --exclude=./m --exclude=./r --exclude=./v --exclude=./proc/* --exclude=./sys/* --exclude=./dev/* -cf - . | tar -C /m -xpf - --xattrs 2>/dev/null
    setcap cap_sys_nice+ep /m/usr/bin/kwin_wayland || true
    printf "horizon-dev\n" > /m/etc/hostname; printf "127.0.0.1 localhost horizon-dev\n" > /m/etc/hosts; rm -f /m/usr/lib/NetworkManager/conf.d/10-globally-managed-devices.conf /m/etc/resolv.conf /m/.dockerenv; umount /m'
  ;;
avvia)
  qemu-system-aarch64 -M virt -bios "$(brew --prefix)/share/qemu/edk2-aarch64-code.fd" -accel hvf -cpu host -smp 6 -m 6144 -kernel "$V/vmlinuz" -initrd "$V/initrd" -append "root=/dev/vda rw console=ttyAMA0 quiet" \
    -drive file="$V/disk.img",if=virtio,format=raw,cache=unsafe -device virtio-gpu-pci,xres=${W:-1440},yres=${H:-900} -device qemu-xhci -device usb-tablet -device usb-kbd \
    -audiodev none,id=a -device intel-hda -device hda-duplex,audiodev=a -netdev user,id=n,hostfwd=tcp:127.0.0.1:2299-:22 -device virtio-net-pci,netdev=n \
    -fsdev local,id=s,path="$D",security_model=none,readonly=on -device virtio-9p-pci,fsdev=s,mount_tag=src \
    -display none -serial file:"$V/serial.log" -qmp unix:"$V/qmp",server=on,wait=off -pidfile "$V/pid" -daemonize
  for i in $(seq 25); do "${S[@]}" root@127.0.0.1 true 2>/dev/null && { echo pronta; exit 0; }; sleep 1; done; tail -5 "$V/serial.log"; exit 1 ;;
ferma) "${S[@]}" root@127.0.0.1 poweroff || kill "$(cat "$V/pid")" ;;
ssh) shift; "${S[@]}" root@127.0.0.1 "$@" ;;
u) shift; "${S[@]}" prova@127.0.0.1 "export XDG_RUNTIME_DIR=/run/user/\$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/\$(id -u)/bus WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 XDG_MENU_PREFIX=plasma- KDE_FULL_SESSION=true QT_QPA_PLATFORM=wayland LANG=it_IT.UTF-8; $*" ;;
aggiorna) "$0" ssh 'set -e; cmake -G Ninja -S /src -B /root/b -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_INSTALL_PREFIX=/usr >/tmp/c.log 2>&1 || { tail -20 /tmp/c.log; exit 1; }
    cmake --build /root/b -j3 2>&1 | grep -E "error|warning:|FAILED" || true; cmake --install /root/b >/dev/null; /src/system/installa.sh /src /' ;;
config)   # preferenze come le avrà Horizon OS, poi sessione nuova
  "$0" u 'printf "[Plugins]\nhorizon-orizzonteEnabled=true\nsquashEnabled=false\nscaleEnabled=false\nblurEnabled=true\n[Effect-blur]\nBlurStrength=5\nNoiseStrength=0\n" > ~/.config/kwinrc
    printf "[General]\nColorScheme=BreezeDark\n[Icons]\nTheme=breeze-dark\n" > ~/.config/kdeglobals; printf "[KSplash]\nTheme=None\nEngine=none\n" > ~/.config/ksplashrc'
  "$0" ssh 'ln -sf /usr/share/zoneinfo/Europe/Rome /etc/localtime; echo KWIN_EFFECTS_FORCE_ANIMATIONS=1 > /etc/environment; systemctl disable -q bluetooth; systemctl mask -q bluetooth; (sleep .5; reboot) >/dev/null 2>&1 &'; sleep 4; "$0" attendi ;;
attendi) for i in $(seq 25); do "${S[@]}" root@127.0.0.1 'pgrep -u prova "horizon-shell|plasmashell"' >/dev/null 2>&1 && exit 0; sleep 1; done; exit 1 ;;
riavvia) "$0" u 'systemctl --user daemon-reload; systemctl --user restart plasma-plasmashell' ;;
effetto) "$0" u 'q() { timeout 3 gdbus call --session -d org.kde.KWin -o /Effects -m org.kde.kwin.Effects.$* >/dev/null; }; q unloadEffect horizon-orizzonte; q loadEffect horizon-orizzonte' ;;
registro) "$0" ssh 'journalctl -b --no-pager -o short-precise | grep -aE " (horizon-shell|kwin_wayland[a-z_]*|systemd)\[" | grep -aE "horizon-shell|kwin_w|plasmashell" | cut -c8-280 | tail -45' ;;
*) exec python3 "$D/dev/qmp.py" "$V/qmp" "$@" ;;
esac
