# <img src="docs/logo.svg" width="44" alt=""> Horizon OS 1 "Sunrise"

Sviluppato da **Horizon**.

Distribuzione Linux per il gaming basata su **Ubuntu 26.04 LTS** ("Resolute Raccoon"):
niente snap, niente telemetria, consumo di RAM a riposo ridotto, tema Sunrise `#1593bf` (con il viola delle prime versioni ancora selezionabile).
Variante **Horizon Workstation** (scelta nell'installer): niente gaming, driver generici, Firefox, tema blu `#68b2f7`.

> Stato: **versione 1.0.2 "Sunrise"** — Fasi 0–8 + aggiornamenti offline da ISO, Horizon Workstation, pulsanti
> delle finestre in stile macOS (vedi `docs/ACCEPTANCE.md` per cosa è verificato e cosa resta da
> verificare su hardware reale).

Altre repo del progetto: [Horizon-OS-Tablet](https://github.com/HorizonDEV-sbx/Horizon-OS-Tablet)
(Lenovo TB-X606X, submodule `tablet/`) e [Horizon-Kinect](https://github.com/HorizonDEV-sbx/Horizon-Kinect)
(telefono o tablet come secondo schermo del PC).

**Horizon VR Station** (dalla 0.2.8): la VR con un Meta Quest, giochi VR di Steam e desktop del PC nel visore — guida in [docs/VR.md](docs/VR.md).

**Novità della 1.0.2** ([note](releases/1.0.2.md)): **Horizon SoftLock** e **Disinstalla Horizon OS** sono schede di Impostazioni, e
SoftLock blocca le impostazioni del BIOS.

**Novità della 1.0.1** ([note](releases/1.0.1.md)): l'installer si apre di nuovo (era rotto nelle ISO dalla 0.3.0.1 alla 1.0.0).

**Novità della 1.0.0** ([note](releases/1.0.0.md)): nuovo aspetto **Sunrise**, app **Disinstalla Horizon OS**, **Horizon SoftLock** e
**Horizon Recovery** per installare Horizon OS o un altro sistema senza chiavetta ([docs/RECOVERY.md](docs/RECOVERY.md)).

**Novità della 0.3.3** ([note](releases/0.3.3.md)): **Horizon Kinect** molto più veloce (fino a 60 immagini al
secondo, qualità che si adatta al Wi-Fi), con Horizon Kinect 0.2.8 sui dispositivi.

**Novità della 0.3.2** ([note](releases/0.3.2.md)): **Horizon Account** di sistema, in Impostazioni → Sistema
e al primo accesso: profilo (nome e foto), impostazioni sincronizzate tra i PC, Kinect che trova i PC
dell'account, recupero della password della Cassaforte via email ([docs/ACCOUNT.md](docs/ACCOUNT.md)).

**Novità della 0.3.1** ([note](releases/0.3.1.md)): **Horizon Workspace**, comanda il PC da iPhone e
Apple Watch con widget e profili personalizzabili ([docs/WORKSPACE.md](docs/WORKSPACE.md), app e server nel repo
[Horizon-Workspace](https://github.com/HorizonDEV-sbx/Horizon-Workspace)).

**Novità della 0.3.0** ([note complete](releases/0.3.0.md)): file .deb e gestori di pacchetti pacman/dnf
(Distrobox) nell'App Store, aggiornamenti automatici, anteprime degli sfondi, Horizon Kinect tra due PC
([docs/KINECT.md](docs/KINECT.md)) e la nuova app **Cassaforte** (cartella cifrata con gocryptfs, [docs/CASSAFORTE.md](docs/CASSAFORTE.md)).

Sito di presentazione: <https://horizondev-sbx.github.io/Horizon-OS/> (`docs/index.html`, GitHub Pages).
Wiki con guida utente, app e sviluppo: <https://horizondev-sbx.github.io/Horizon-OS-Wiki/> (repo [Horizon-OS-Wiki](https://github.com/HorizonDEV-sbx/Horizon-OS-Wiki)).

![Il desktop di Horizon OS](docs/screenshots/desktop.jpg)

| | |
|---|---|
| ![Scelta del tipo di installazione](docs/screenshots/installer-tipo.jpg) | ![Driver grafici](docs/screenshots/installer-driver.jpg) |
| **Installer**: Essential, Tipica, MAX o Workstation | **Driver**: NVIDIA ufficiali o Mesa, con la GPU rilevata |
| ![Horizon Workstation](docs/screenshots/desktop-workstation.jpg) | ![App Store](docs/screenshots/app-store.jpg) |
| **Horizon Workstation**: tema blu, Firefox, niente gaming | **App Store**: Flathub e repository |
| ![Specsheet](docs/screenshots/app-specsheet.jpg) | ![Aggiornamenti](docs/screenshots/app-aggiornamenti.jpg) |
| **Specsheet**: scheda tecnica del PC | **Aggiornamenti**: ISO firmate, anche offline |

<a id="build"></a>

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

L'ISO finisce in `out/horizon-os-<versione>-amd64.iso` con il relativo `.sha256`. La stessa build crea
anche la **ISO di aggiornamento** `out/updates/horizon-update-<versione>-amd64.iso` (dalla versione
`UPDATE_BASE` di `config/horizon.conf`), firmata con la chiave `keys/horizon-update.key`
(`make update-key` la crea una volta; non va in git: fanne una copia di sicurezza). Vedi `docs/UPDATES.md`.

Per una nuova versione: cambia `HORIZON_VERSION` (`UPDATE_BASE` resta la versione più vecchia da cui si può aggiornare) in
`config/horizon.conf`, scrivi le novità in `releases/<versione>.md`, `make iso`, e salva in git il
`releases/<versione>.md` e il `releases/<versione>.manifest` generato (base dei prossimi aggiornamenti).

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
    35-apps.sh        LocalSend (deb ufficiale, sha256), nomi Horizon nel menu (Console Attività, ...)
    40-branding.sh    logo, Plymouth, tema GRUB, colori/aspetto Plasma, sfondo, SDDM, GTK
    50-installer.sh   Calamares, sessione kiosk dell'installer, script di installazione
    60-horizon-apps.sh  Specsheet, Neo Diagnostics, App Store, profili hardware Neo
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
installer/
  calamares/          settings.conf, moduli, branding "horizon" (pagine QML animate)
  bin/                script eseguiti durante l'installazione (driver, profili, finalize, efi-finish)
  profiles/           pacchetti APT e Flatpak di Tipica e MAX
  session/            sessione Wayland dell'installer + hook casper
apps/
  common/             modulo QML org.horizon.ui (tema, card, pulsanti) + funzioni Python comuni
  specsheet/          Specsheet (specifiche del dispositivo)
  neo-diagnostics/    motore di diagnosi/correzione + GUI + timer systemd + policy polkit
  appstore/           App Store: catalogo curato, GUI, helper privilegiato (APT + Flatpak)
neo/                  profili hardware Neo (rilevamento + ottimizzazioni), vedi docs/NEO.md
tests/                test QEMU automatici
docs/                 piano, immagine di riferimento dell'interfaccia
```

## Installer

Il supporto live avvia **solo** l'installer (nessuna modalità "Prova"): l'autologin di casper apre
una sessione con KWin e Calamares a schermo intero.

Passaggi: Benvenuto → Disco → Posizione → Tastiera → Partizioni → Utente (profilo admin, gruppo `sudo`) →
Tipo di installazione → Driver grafici → Riepilogo → Installazione (slideshow + barra di avanzamento).

### Installa e conserva tutto

Nella pagina **Disco** l'installer mostra, accanto a "Cancella e installa", una scheda **Installa e
conserva tutto** per ogni sistema che trova sul PC (`installer/bin/detect-systems`, prima di aprire Calamares):

- **Linux** (Horizon OS, Ubuntu e altri; ext4, xfs, btrfs anche con i sottovolumi `@`/`@home`, LVM):
  Horizon OS prende il posto del sistema **senza formattare**. Restano la Home di ogni utente (file e
  impostazioni), gli utenti con le stesse password e gli stessi permessi di amministratore, le app
  Flatpak, le reti Wi-Fi e il nome del PC; il resto del vecchio sistema viene tolto e le app di sistema si
  installano in base al tipo scelto dopo. Le pagine Partizioni e Utente non ci sono. Servono 14 GB sulla
  partizione (spazio libero più quello del vecchio sistema); i sistemi cifrati (LUKS) compaiono ma non si possono scegliere.
- **Windows**: Horizon OS si installa *accanto* (Windows non viene toccato, si sceglie all'accensione);
  si apre la pagina delle partizioni con "Installa accanto" già scelto per decidere lo spazio. Servono
  40 GB liberi; con BitLocker attivo la scheda non si può scegliere e spiega di disattivarlo prima.

Come funziona: la pagina Disco (`branding/horizon/disk.qml`) scrive `/run/horizon-installer/next.json` e
`run-installer` riapre Calamares con `/etc/calamares/keep` (o `/etc/calamares/windows`). Nella modalità
"conserva" il job `horizonkeep` (`installer/calamares/modules/horizonkeep/`) monta il vecchio sistema,
salva utenti e impostazioni, toglie i vecchi file di sistema lasciando la Home, e dopo la copia del nuovo
sistema ricrea gli utenti e rimette Wi-Fi, nome del PC e Flatpak.

| Tipo | Contenuto |
|---|---|
| Essential | driver grafici, Opera GX (browser predefinito, repo ufficiale Opera) |
| Tipica | Essential + Steam, GameMode, MangoHud, Gamescope, GPU-Viewer, nvtop, Lutris, ProtonUp-Qt (Flatpak) |
| MAX | Tipica + LACT (GPU), CoreCtrl, cpupower-gui, GOverlay, Claude Desktop (repo ufficiale), Heroic, Bottles |
| **Workstation** | Horizon Workstation: driver generici open source (anche con GPU NVIDIA), Firefox (repo ufficiale Mozilla, browser predefinito), tema blu `#68b2f7` con il suo sfondo, nessun software per il gaming |

**Horizon Workstation** è una *variante* (`/usr/lib/horizon/variant`): la build genera da tutti i file
del tema una versione blu (`build/variant.py`: tinte azzurre → blu, `#1593bf` → `#68b2f7`, sfondo
`branding/assets/wallpaper-workstation.jpg`), installata in `/usr/share/horizon/variants/workstation`.
L'installer la applica e la ricorda in `/etc/horizon/variant`; ogni aggiornamento la riapplica. Il nome
del sistema diventa "Horizon Workstation" (`VARIANT_ID=workstation` in os-release).

- **Serve Internet**: Opera GX, Firefox, Steam, NVIDIA, LACT e Claude Desktop vengono scaricati dai repository
  ufficiali durante l'installazione (non vengono ridistribuiti nella ISO). I Flatpak si installano al
  primo avvio con rete (`horizon-firstboot.service`).
- **Driver**: il selettore propone NVIDIA se rileva una GPU `10de`, altrimenti Mesa. NVIDIA usa
  `nvidia-driver-*-open` + `linux-modules-nvidia-*-open-generic` (firmati Canonical, niente MOK).
- Log dell'installazione nel sistema installato: `/var/log/horizon/installer.log`.

### Test automatico dell'installazione

```bash
python3 tests/install-test.py typical      # anche: essential, max  (--fw sb per Secure Boot)
HZ_ISO=horizon-os-0.3.0-amd64.iso HZ_ISO2=horizon-os-0.3.0.1-amd64.iso python3 tests/install-test.py keep
```

`keep` installa la versione vecchia, ci mette file, una rete Wi-Fi e un nome del PC, poi reinstalla con
"Installa e conserva tutto" e controlla che utente, password, file e impostazioni siano rimasti.

Avvia la ISO in QEMU con un disco vuoto, compila l'installer con clic e tasti reali (credenziali di
test in `tests/fixtures/autotest.env`), aspetta la fine, avvia il sistema installato e verifica
pacchetti, browser predefinito, voce EFI, servizi falliti e RAM a riposo. Screenshot in
`tests/runs/install-<tipo>/`. `tests/vm.py` permette di pilotare a mano una VM (screenshot, clic,
testo, comandi sulla console seriale).

## Software incluso

Impostazioni, File (Dolphin), Console Attività (Plasma System Monitor), KDE Connect, LocalSend,
Konsole, Kate, Ark, Flatpak con Flathub.

## App di Horizon OS

| App | Comando | Cosa fa |
|---|---|---|
| **Specsheet** | `horizon-specsheet` (`--text` per l'output testuale) | sistema, CPU, RAM, GPU (driver, Vulkan), dischi, schermo, rete, audio, software; copia/esporta |
| **Neo Diagnostics** | `horizon-neo-diagnostics-gui` / `horizon-neo-diagnostics [--fix]` | rileva e corregge i problemi; cronologia di cosa è stato corretto (docs/NEO.md) |
| **App Store** | `horizon-appstore` | stile App Store: in evidenza, categorie, ricerca (catalogo + Flathub + APT), installa/rimuovi con avanzamento, aggiornamenti |
| **Aggiornamenti** | `horizon-update-gui` / `horizon-update scan\|info\|apply` | nuove versioni di Horizon OS da ISO di aggiornamento firmate, senza Internet (docs/UPDATES.md) |

Le app sono in Python 3 + PySide6/QML (`apps/`). Le operazioni privilegiate passano da `pkexec` con
policy polkit dedicate (`org.horizon.appstore.manage`, `org.horizon.neo-diagnostics.fix`): l'helper
dell'App Store accetta solo nomi di pacchetto/ID Flatpak validi. Il catalogo è
`apps/appstore/catalog.json` (45 app, tutte verificate su Flathub/APT).

Sviluppo rapido senza ricostruire la ISO: `python3 tests/dev-push.py`, poi servi `out/devpush/` con
`python3 -m http.server 18765 --bind 127.0.0.1 --directory out/devpush` e nella VM
`curl -s -o ~/i.sh http://10.0.2.2:18765/install.sh && sudo bash ~/i.sh`.

Test unitari (girano anche su macOS):

```bash
make test-unit    # Neo Diagnostics, profili Neo, aggiornamenti
```

I test degli aggiornamenti con ISO vere richiedono `xorriso` e `openssl` con Ed25519 (su macOS girano
nel container: `docker run --rm --platform linux/amd64 --entrypoint python3 -v "$PWD":/src
horizon-os-builder /src/tests/test_updater.py`). Prova completa in VM su una copia di un sistema 0.1.0
installato: `python3 tests/update-test.py bootstrap` e poi `verify`.

## Finestre

Decorazione **Aurorae** "Horizon" (`branding/aurorae/Horizon`): pulsanti rotondi rosso (chiudi), giallo
(riduci a icona) e verde (ingrandisci) a sinistra, come macOS; il simbolo compare al passaggio del
mouse. Impostata in `/etc/xdg/kwinrc` e nel look-and-feel.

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
| `wallpaper-workstation.jpg` | lo stesso, per Horizon Workstation | JPEG, 16:9 |
| `logo.svg` | logo di sistema, Plymouth, GRUB, "Info sul sistema" | SVG quadrato (viewBox 0 0 256 256) |
| `start-icon.svg` | icona del pulsante "Start" della barra | SVG quadrato |

I file con prefisso `PLACEHOLDER-` sono provvisori. Per sostituirli basta aggiungere il file
**senza** prefisso (es. `branding/assets/logo.svg`): ha sempre la precedenza sul placeholder.
Poi ricostruisci:

```bash
make stage FROM=40 TO=97
```

Il colore principale `#1593bf` è definito in `config/horizon.conf`, nello schema colori
`branding/plasma/color-schemes/HorizonDark.colors` (`DecorationFocus`, `Selection`) e in
`branding/xdg/kdeglobals` (`AccentColor`).

Stato attuale degli asset: `wallpaper.jpg` definitivo (2000×1125), logo e icona Start **placeholder**.

## Licenza

Horizon OS è software libero, distribuito con licenza [GNU GPL versione 3](LICENSE).
I pacchetti di Ubuntu, KDE e i programmi di terze parti (Steam, Opera GX, driver NVIDIA, Claude Desktop…)
mantengono le licenze dei rispettivi autori.
