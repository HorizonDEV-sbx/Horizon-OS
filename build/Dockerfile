# Ambiente di build riproducibile per Horizon OS (sempre linux/amd64)
FROM ubuntu:26.04

ENV DEBIAN_FRONTEND=noninteractive
RUN sed -i 's/^Components: main$/Components: main restricted universe multiverse/' /etc/apt/sources.list.d/ubuntu.sources \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
      debootstrap ca-certificates gnupg curl \
      squashfs-tools xorriso mtools dosfstools \
      grub-pc-bin grub-efi-amd64-bin grub-efi-amd64-signed shim-signed \
      ovmf rsync zstd file \
      librsvg2-bin fonts-dejavu-core python3-minimal \
      apt-utils openssl python3-pil \
      gcc libc6-dev libvncserver-dev \
 && rm -rf /var/lib/apt/lists/*

# Schede di Horizon in Impostazioni (apps/settings): plugin KCM, stesse versioni di KDE del sistema
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      g++ cmake make extra-cmake-modules qt6-base-dev qt6-declarative-dev libkf6kcmutils-dev libkf6coreaddons-dev libkf6i18n-dev \
      ninja-build qt6-webengine-dev libkf6windowsystem-dev libkf6service-dev libkf6kio-dev libkf6globalaccel-dev \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /src
ENTRYPOINT ["/src/build/build.sh"]
