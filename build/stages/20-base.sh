# Stage 20: repository, blocklist, pacchetti base, identità del sistema
chroot_mount

# Niente avvio di servizi durante la build
printf '#!/bin/sh\nexit 101\n' > "$CHROOT/usr/sbin/policy-rc.d"; chmod +x "$CHROOT/usr/sbin/policy-rc.d"

# Repository Ubuntu (formato deb822)
rm -f "$CHROOT/etc/apt/sources.list"
cat > "$CHROOT/etc/apt/sources.list.d/ubuntu.sources" <<EOF
Types: deb
URIs: $MIRROR
Suites: $UBUNTU_CODENAME $UBUNTU_CODENAME-updates $UBUNTU_CODENAME-backports
Components: $COMPONENTS
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: $SECURITY_MIRROR
Suites: $UBUNTU_CODENAME-security
Components: $COMPONENTS
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
EOF

# Blocklist (snap, telemetria) e configurazione apt
mkdir -p "$CHROOT/etc/apt/preferences.d" "$CHROOT/etc/apt/apt.conf.d"
cp "$SRC"/config/apt/preferences.d/*.pref "$CHROOT/etc/apt/preferences.d/"
cat > "$CHROOT/etc/apt/apt.conf.d/99horizon" <<'EOF'
APT::Install-Recommends "false";
APT::Install-Suggests "false";
Acquire::Languages "none";
EOF

echo "$HORIZON_ID" > "$CHROOT/etc/hostname"
in_chroot dpkg --add-architecture i386          # serve a Steam
in_chroot apt-get update
in_chroot apt-get -y full-upgrade

mapfile -t PKGS < <(read_list "$SRC/config/packages/base.list")
apt_install "${PKGS[@]}"
in_chroot locale-gen it_IT.UTF-8 en_US.UTF-8
echo 'LANG=it_IT.UTF-8' > "$CHROOT/etc/default/locale"

# Identità: os-release di Horizon, con ID_LIKE=ubuntu per compatibilità (ubuntu-drivers, PPA, ecc.)
# dpkg-divert impedisce a base-files di sovrascriverlo negli aggiornamenti.
in_chroot dpkg-divert --local --rename --add /usr/lib/os-release
cat > "$CHROOT/usr/lib/os-release" <<EOF
PRETTY_NAME="$HORIZON_NAME $HORIZON_VERSION"
NAME="$HORIZON_NAME"
VERSION_ID="$HORIZON_VERSION"
VERSION="$HORIZON_VERSION (base Ubuntu $UBUNTU_VERSION LTS)"
VERSION_CODENAME=$UBUNTU_CODENAME
ID=$HORIZON_ID
ID_LIKE="ubuntu debian"
UBUNTU_CODENAME=$UBUNTU_CODENAME
ANSI_COLOR="38;2;204;77;240"
LOGO=horizon-logo
HOME_URL="https://horizon-os.example"
EOF
ln -sf ../usr/lib/os-release "$CHROOT/etc/os-release"
printf '%s %s \\n \\l\n\n' "$HORIZON_NAME" "$HORIZON_VERSION" > "$CHROOT/etc/issue"

# Overlay di file statici
[[ -d "$SRC/rootfs-overlay" ]] && rsync -a "$SRC/rootfs-overlay/" "$CHROOT/"
