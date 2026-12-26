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
| Tema Sunrise #1593bf (e Horizon Viola) | 🟡 | schema HorizonDark, GRUB, Plymouth, installer, app |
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
| **0.2.0** Aggiornamento da ISO 0.1.0 → 0.2.0 (senza app, `--trust-iso-key`) | 🟡 | `tests/update-test.py bootstrap` + `verify` su copia di un'installazione Tipica 0.1.0: 92 s, riavvio, 0 servizi falliti |
| **0.2.0** Aggiornamento dall'app (notifica → Installa → password → Riavvia ora) | 🟡 | ISO di prova 0.2.1-test in `~/Aggiornamenti`: notifica, firma verificata, avanzamento, cronologia, riavvio, versione nuova |
| **0.2.0** ISO modificata/non firmata rifiutata | 🟡 | `tests/test_updater.py` (10 test: firma errata, manifesto alterato, file danneggiati o non firmati) |
| **0.2.0** Pulsanti delle finestre rosso/giallo/verde a sinistra | 🟡 | tema Aurorae "Horizon", screenshot in VM (sistema aggiornato) |
| **0.2.0** Pallino rosso tolto dalla schermata di benvenuto | ✅ | `welcomeq.qml` |
| **0.2.0** Horizon Workstation (driver generici, Firefox, tema blu #68b2f7) | 🟡 | `tests/install-test.py workstation`: pagina driver bloccata su Mesa, Firefox predefinito, niente Opera/Steam, variante blu, 0 servizi falliti, RAM 1112 MiB; sfondo provvisorio |
| RAM ultra bassa (obiettivo iniziale ≤ 700 MiB) | ⚠️ | VM ~1,1–1,25 GB; hardware reale 1,9 GB; **accettato dall'utente** il 2026-11-28 |

## Da verificare su hardware reale (in ordine di priorità)

1. Installazione completa da USB su un PC reale (UEFI, con e senza Secure Boot).
2. PC con NVIDIA RTX: pagina "Driver grafici" → NVIDIA, avvio con Secure Boot, `nvidia-smi`, gioco Steam/Proton.
3. PC Neo (o simili): `/usr/lib/horizon/neo-profile detect`, Specsheet → riga "Profilo Neo".
4. Wi-Fi, audio, sospensione/ripresa, monitor ad alta frequenza.
5. Ridisegno delle pagine QML dell'installer: in VM a volte servono eventi di input (probabile artefatto
   della grafica software).

## Note note di progetto

- Sfondo di Horizon Workstation: finché manca `branding/assets/wallpaper-workstation.jpg` la build usa
  uno sfondo blu provvisorio.
- La chiave privata degli aggiornamenti (`keys/horizon-update.key`) non è in git: va conservata.

- Logo e icona Start sono **placeholder** (`branding/assets/PLACEHOLDER-*.svg`).
- Identificativi DMI dei PC Neo non forniti: rilevamento per euristica (docs/NEO.md).
- L'installazione richiede Internet (Opera GX, Steam, NVIDIA, LACT e Claude Desktop non vengono
  ridistribuiti nella ISO).
