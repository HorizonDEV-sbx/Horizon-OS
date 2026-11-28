# Piano di sviluppo di Horizon OS

| Fase | Contenuto | Verifica |
|---|---|---|
| 0 | Repo, container di build, verifica disponibilità pacchetti | ✅ |
| 1 | ISO minima: debootstrap + kernel + casper + shim/GRUB firmati | ✅ QEMU UEFI / SB / BIOS + hardware reale |
| 2 | Debloat + Plasma 6 ridotto + misura RAM | ⚠️ VM 1143–1205 MiB (llvmpipe); hardware reale 1,9 GB (accettato dall'utente il 2026-11-28) |
| 3 | Branding: Plymouth, GRUB, SDDM, tema #cc4df0, barra flottante semi-trasparente, widget | ✅ screenshot VM (`make test-splash`, `make test-desktop`) |
| 4 | Installer Calamares (QML animato, selettore GPU, Essential/Tipica/MAX) | 🟡 installazione in VM nelle 3 modalità (MAX con Secure Boot) |
| 5 | Software base: Dolphin, Impostazioni, Console Attività, KDE Connect, LocalSend, Flatpak | 🟡 pacchetti e voci di menu nel sistema installato |
| 6 | Specsheet, Neo Diagnostics, App Store (Python + PySide6/QML) | 🟡 GUI e operazioni reali in VM + test unitari |
| 7 | Profili Neo (rilevamento + ottimizzazioni) | 🟡 10 test unitari; ⬜ hardware Neo reale |
| 8 | Collaudo e documentazione | ✅ docs/ACCEPTANCE.md, docs/NEO.md, README |

## Decisioni confermate (2026-11-27)

- Base Ubuntu 26.04 LTS, kernel e bootloader Ubuntu invariati.
- Desktop: KDE Plasma 6 ridotto. Obiettivo RAM: ≤ 700 MiB usati (MemTotal − MemAvailable)
  120 s dopo il login, senza app aperte, VM da 8 GB, media di 5 avvii.
- Build: script debootstrap/casper/xorriso in Docker; installer: Calamares con moduli QML.
- App custom: Python 3 + PySide6/QML.
- GPU: GPU-Viewer + nvtop + MangoHud; overclock: LACT (GPU), CPU Tuner (RAPL/EPP/governor).
- NVIDIA: moduli firmati Canonical (nessuna MOK); MOK solo come fallback DKMS.

## Verifiche di disponibilità (Fase 0)

- Ubuntu 26.04.1 LTS, kernel 7.0, Plasma 6.6, Calamares 3.3.14, PySide6 6.10: nei repo.
- NVIDIA open 595/615 con moduli precompilati firmati: nei repo.
- Steam, GameMode, MangoHud, Gamescope, GPU-Viewer, nvtop, KDE Connect: nei repo.
- LACT: **non** nei repo → `.deb` ufficiale GitHub o Flatpak.
- Opera GX: `.deb` ufficiale per Linux (da marzo 2026), repo `deb.opera.com`.
- Claude Desktop: beta ufficiale per Linux (giugno 2026), repo apt Anthropic.

## Riferimento UI

`docs/ui-reference.webp`: barra in basso flottante, arrotondata e semi-trasparente, con
pulsante a pillola "Start"; card di benvenuto in vetro con logo "H" e pulsante "Inizia Ora".

## Misure RAM (Fase 2)

VM QEMU TCG, 8 GB, sistema live, rendering software llvmpipe, 120 s dopo l'avvio di Plasma:

| Iterazione | RAM usata | Note |
|---|---|---|
| Plasma ridotto base | 1156 MiB | widget CPU/RAM, proxy X11 attivi |
| + unità/kded disattivati, widget leggeri | 1131–1143 MiB | plasmashell USS 335 MiB, kwin 89 MiB, shmem 110 MiB |

Con llvmpipe i buffer grafici (che su GPU reale stanno in VRAM) finiscono nella RAM dei processi
e in shmem: la misura in VM è pessimistica. Va confermata su hardware reale e sul sistema
installato (Fase 4).

## Fase 4–5: note di verifica

- Problemi trovati e risolti solo grazie ai test in VM: NetworkManager lasciava "unmanaged" le schede
  Ethernet (regola Ubuntu senza netplan), mancavano `squashfs-tools`/`rsync` (Recommends di Calamares),
  il layout "cancella disco" non creava la partizione `/` senza `partitionLayout`, l'opzione
  `--force-extra-removable` non esiste nel grub-install di Ubuntu (che fa già la copia di fallback).
- In VM (QEMU TCG + llvmpipe) le superfici QML di Calamares a volte non si ridisegnano finché non
  arriva un evento di input: da verificare su hardware reale.
