# Piano di sviluppo di Horizon OS

| Fase | Contenuto | Verifica |
|---|---|---|
| 0 | Repo, container di build, verifica disponibilità pacchetti | ✅ |
| 1 | ISO minima: debootstrap + kernel + casper + shim/GRUB firmati | QEMU UEFI / SB / BIOS |
| 2 | Debloat + Plasma 6 ridotto + misura RAM | `tests/ramcheck` ≤ 700 MiB |
| 3 | Branding: Plymouth, GRUB, SDDM, tema #cc4df0, barra flottante semi-trasparente, widget | screenshot VM |
| 4 | Installer Calamares (QML animato, selettore GPU, Essential/Tipica/MAX) | installazione in VM nelle 3 modalità |
| 5 | Software base: Dolphin, Impostazioni, Console Attività, KDE Connect, LocalSend, Flatpak | avvio app |
| 6 | Specsheet, Neo Diagnostics, App Store (Python + PySide6/QML) | test funzionali |
| 7 | Profili Neo (rilevamento + ottimizzazioni) | test simulati; reali sull'hardware |
| 8 | Collaudo e documentazione | checklist criteri di accettazione |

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
