# Horizon OS

Distribuzione Linux per il gaming basata su **Ubuntu 26.04 LTS** ("Resolute Raccoon"):
niente snap, niente telemetria, consumo di RAM a riposo ridotto, tema viola `#cc4df0`.

> Stato: **Fase 1 — ISO minima avviabile** (console live, catena Secure Boot Ubuntu).
> Desktop, branding, installer e app arrivano nelle fasi successive (vedi `docs/PLAN.md`).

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
```

Il test pilota GRUB via seriale, avvia il sistema live, controlla os-release, stato
Secure Boot, assenza di snap, unità systemd fallite e RAM usata. Log in `tests/runs/`.

## Struttura del repository

```
build/
  Dockerfile          ambiente di build (Ubuntu 26.04 amd64)
  build.sh            orchestratore: esegue build/stages/NN-*.sh in ordine
  lib.sh              funzioni comuni (chroot, apt, log)
  stages/
    10-bootstrap.sh   debootstrap minbase
    20-base.sh        repo, blocklist snap/telemetria, kernel, identità os-release
    90-squashfs.sh    pulizia + filesystem.squashfs
    95-iso.sh         ISO ibrida UEFI(Secure Boot)/BIOS con xorriso
  iso/grub.cfg        menu del supporto live (nessuna voce "Prova")
config/
  horizon.conf        nome, versione, colore, codename Ubuntu, mirror
  packages/*.list     liste pacchetti
  apt/preferences.d/  pin negativi: snapd e telemetria non installabili
rootfs-overlay/       file copiati così come sono nel sistema
branding/assets/      sfondo e logo (vedi sotto)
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

Gli asset sono in `branding/assets/`. I file con prefisso `PLACEHOLDER-` sono provvisori:
sostituiscili mantenendo lo stesso nome (o aggiornando `config/horizon.conf`) e rifai `make iso`.
*(Dettagli completi quando il branding viene implementato, Fase 3.)*
