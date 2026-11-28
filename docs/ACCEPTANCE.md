# Criteri di accettazione — stato

Legenda: ✅ verificato · 🟡 verificato solo in VM (QEMU TCG, Mac Apple Silicon) · ⬜ da verificare su hardware reale ·
⚠️ accettato con deroga.

| Criterio | Stato | Come è stato verificato |
|---|---|---|
| ISO avviabile in VM UEFI senza Secure Boot | ✅ | `make test-uefi` |
| ISO avviabile in VM UEFI con Secure Boot | ✅ | `make test-sb`: shim → GRUB → kernel firmati, "SecureBoot enabled", kernel lockdown |
| ISO avviabile in BIOS legacy | ✅ | `make test-bios` |
| ISO avviabile su hardware reale | ✅ / ⬜ | Fase 1 (console) confermata dall'utente; ISO finale con installer da riprovare |
| Installazione Essential | 🟡 | `tests/install-test.py essential`: pacchetti, browser, EFI, servizi |
| Installazione Tipica | 🟡 | `tests/install-test.py typical` (più esecuzioni complete) |
| Installazione MAX | 🟡 | `tests/install-test.py max --fw sb` (installazione con Secure Boot attivo) |
| Sistema installato si avvia con Secure Boot | 🟡 | MAX: "SecureBoot enabled" sul sistema installato |
| Nessuna modalità "Prova" | ✅ | GRUB senza voce Prova; il live avvia solo l'installer, chiuderlo spegne |
| Splash con logo | 🟡 | screenshot Plymouth (`make test-splash`) |
| Tema viola #cc4df0 | 🟡 | schema HorizonDark, GRUB, Plymouth, installer, app |
| Barra in basso semi-trasparente | 🟡 | `panelOpacity=2`, `floating=1` in plasmashellrc + screenshot |
| Widget sulla Home Screen | 🟡 | orologio grande + calendario |
| Selettore GPU nell'installer | 🟡 | pagina "Driver grafici" con rilevamento via lspci |
| Driver NVIDIA (RTX 5070) e firma per Secure Boot | ⬜ | moduli firmati Canonical; nessuna GPU NVIDIA in VM |
| Neo Diagnostics funzionante | 🟡 | correzioni reali (servizio guasto, zram), polkit, registro e cronologia; 7 test unitari |
| Specsheet funzionante | 🟡 | GUI + `--text` nel sistema installato |
| App Store funzionante | 🟡 | installazione Flatseal (Flathub) e KCalc (APT) dall'interfaccia; catalogo di 45 app verificato |
| Profili Neo | 🟡 / ⬜ | 10 test unitari su sistemi simulati; "PC generico" rilevato in VM; hardware Neo reale da provare |
| LocalSend, KDE Connect, File manager, Impostazioni, Console Attività preinstallati | 🟡 | verifica dei pacchetti e dei nomi del menu nel sistema installato |
| README con build, struttura del repo, sostituzione degli asset | ✅ | `README.md` |
| RAM ultra bassa (obiettivo iniziale ≤ 700 MiB) | ⚠️ | VM ~1,1–1,25 GB; hardware reale 1,9 GB; **accettato dall'utente** il 2026-11-28 |

## Da verificare su hardware reale (in ordine di priorità)

1. Installazione completa da USB su un PC reale (UEFI, con e senza Secure Boot).
2. PC con NVIDIA RTX: pagina "Driver grafici" → NVIDIA, avvio con Secure Boot, `nvidia-smi`, gioco Steam/Proton.
3. PC Neo (o simili): `/usr/lib/horizon/neo-profile detect`, Specsheet → riga "Profilo Neo".
4. Wi-Fi, audio, sospensione/ripresa, monitor ad alta frequenza.
5. Ridisegno delle pagine QML dell'installer: in VM a volte servono eventi di input (probabile artefatto
   della grafica software).

## Note note di progetto

- Logo e icona Start sono **placeholder** (`branding/assets/PLACEHOLDER-*.svg`).
- Identificativi DMI dei PC Neo non forniti: rilevamento per euristica (docs/NEO.md).
- L'installazione richiede Internet (Opera GX, Steam, NVIDIA, LACT e Claude Desktop non vengono
  ridistribuiti nella ISO).
