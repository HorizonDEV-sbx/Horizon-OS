# Horizon OS

Distribuzione Linux per il gaming basata su **Ubuntu 26.04 LTS** ("Resolute Raccoon"):
niente snap, niente telemetria, consumo di RAM a riposo ridotto, tema viola `#cc4df0`.

> Stato: **Fase 3 — desktop Plasma ridotto con branding Horizon** (sistema live).
> Installer, app e profili Neo arrivano nelle fasi successive (vedi `docs/PLAN.md`).

## Requisiti di build

- Docker (Linux x86_64, oppure macOS/Apple Silicon: il container gira come `linux/amd64` emulato, più lento)
- ~25 GB liberi nel volume Docker
- Per i test: `qemu-system-x86_64` e `python3`

## Build

```bash
make iso          # build incrementale: riusa il chroot nel volume Docker "horizon-os-work"
make iso-clean    # build da zero (riproducibile)
make stage FROM=90 TO=95   # ri-esegue solo alcuni stage (es. solo squashfs + ISO)
make shell        # shell nel container di build
```

L'ISO finisce in `out/horizon-os-<versione>-amd64.iso` con il relativo `.sha256`.

## Test in VM

```bash
make firmware     # estrae OVMF (UEFI, e UEFI Secure Boot con chiavi Microsoft) dal pacchetto Ubuntu
make test-uefi    # UEFI senza Secure Boot
make test-sb      # UEFI con Secure Boot attivo
make test-bios    # BIOS legacy
make test-desktop # UEFI + Plasma: RAM a riposo 120 s dopo l'avvio di Plasma (obiettivo <= 700 MiB)
```

Il test pilota GRUB via seriale, avvia il sistema live, controlla os-release, stato
Secure Boot, assenza di snap, unità systemd fallite e RAM usata. Log in `tests/runs/`,
screenshot dell'avvio (GRUB, Plymouth, desktop) in `tests/runs/shots-<modo>/`.

## Struttura del repository

```
build/
  Dockerfile          ambiente di build (Ubuntu 26.04 amd64)
  build.sh            orchestratore: esegue build/stages/NN-*.sh in ordine
  lib.sh              funzioni comuni (chroot, apt, log)
  stages/
    10-bootstrap.sh   debootstrap minbase
    20-base.sh        repo, blocklist snap/telemetria, kernel, identità os-release
    30-desktop.sh     Plasma 6 ridotto, debloat (esclusioni dpkg, servizi), Flathub, zram
    40-branding.sh    logo, Plymouth, tema GRUB, colori/aspetto Plasma, sfondo, SDDM, GTK
    90-squashfs.sh    pulizia + filesystem.squashfs
    95-iso.sh         ISO ibrida UEFI(Secure Boot)/BIOS con xorriso
  iso/grub.cfg        menu del supporto live (nessuna voce "Prova")
config/
  horizon.conf        nome, versione, colore, codename Ubuntu, mirror
  packages/*.list     liste pacchetti (base, desktop, remove)
  apt/preferences.d/  pin negativi: snapd e telemetria non installabili
  dpkg/               esclusioni dpkg (doc, autostart inutili, motd Ubuntu)
  services-disabled.list  unità systemd disattivate
rootfs-overlay/       file copiati così come sono nel sistema
branding/
  assets/             sfondo, logo, icona Start (vedi sotto)
  plymouth/ grub/     splash di avvio e tema del bootloader
  plasma/             schema colori HorizonDark, aspetto org.horizon.desktop (barra, widget), sfondo
  xdg/ gtk/           default di sistema KDE e GTK
installer/            Calamares (Fase 4)
apps/                 Specsheet, Neo Diagnostics, App Store, profili Neo (Fasi 6–7)
tests/                test QEMU automatici
docs/                 piano, immagine di riferimento dell'interfaccia
```

## Secure Boot

Nessun binario viene ri-firmato: l'ISO usa la stessa catena della ISO ufficiale Ubuntu
(`shimx64.efi.signed` firmato Microsoft → `gcdx64.efi.signed` firmato Canonical →
kernel firmato Canonical). Per NVIDIA si usano i moduli precompilati e firmati da Canonical
(`linux-modules-nvidia-*-open-generic`), quindi non serve registrare chiavi MOK.

## Sostituire gli asset (sfondo, logo)

Tutti gli asset grafici sono in `branding/assets/`. Lo stage 40 genera da questi file
tutte le varianti (icone 16–256 px, logo di Plymouth e GRUB, sfondo di Plasma, SDDM, lock screen e GRUB).

| File | Uso | Formato consigliato |
|---|---|---|
| `wallpaper.jpg` (o `.png`) | sfondo desktop, login, lock screen, GRUB | JPEG baseline, 16:9, almeno 2560×1440 |
| `logo.svg` | logo di sistema, Plymouth, GRUB, "Info sul sistema" | SVG quadrato (viewBox 0 0 256 256) |
| `start-icon.svg` | icona del pulsante "Start" della barra | SVG quadrato |

I file con prefisso `PLACEHOLDER-` sono provvisori. Per sostituirli basta aggiungere il file
**senza** prefisso (es. `branding/assets/logo.svg`): ha sempre la precedenza sul placeholder.
Poi ricostruisci:

```bash
make stage FROM=40 TO=95
```

Il colore principale `#cc4df0` è definito in `config/horizon.conf`, nello schema colori
`branding/plasma/color-schemes/HorizonDark.colors` (`DecorationFocus`, `Selection`) e in
`branding/xdg/kdeglobals` (`AccentColor`).

Stato attuale degli asset: `wallpaper.jpg` definitivo (2000×1125), logo e icona Start **placeholder**.
