# Aggiornamenti di Horizon OS (ISO di aggiornamento)

Horizon OS si aggiorna da **ISO di aggiornamento** create dalla build: funzionano anche senza
Internet e contengono tutto ciò che è cambiato dalla versione precedente.

## Sul PC con Horizon OS

1. Porta la ISO sul PC in uno di questi modi (il file si chiama `horizon-update-<versione>-amd64.iso`):
   - **LocalSend** dal PC di build: finisce in `~/Scaricati`;
   - copiala in **`~/Aggiornamenti`** (la cartella c'è già nella home);
   - lasciala su una **chiavetta USB**, nella cartella principale o in `Aggiornamenti/`.
2. Arriva una notifica "Horizon OS x.y.z disponibile". In alternativa apri **Aggiornamenti** dal menu,
   oppure usa "Scegli un file…" per una ISO che si trova altrove.
3. **Installa** → password di amministratore → avanzamento → **Riavvia ora**.

Da riga di comando: `horizon-update scan`, `horizon-update info FILE.iso`,
`sudo horizon-update apply FILE.iso`, `horizon-update status` (versione e cronologia).
Registro: `/var/log/horizon/update.log`; cronologia: `/var/lib/horizon/update-history.jsonl`.

### Aggiornamenti automatici (dalla 0.3.0)

In **Aggiornamenti → Aggiornamenti automatici** si attivano due interruttori: le nuove versioni di Horizon OS
e, a parte, gli aggiornamenti di app e Flatpak. Il timer di sistema `horizon-update-auto.timer` (15 minuti
dopo l'avvio, poi ogni giorno, solo con il PC alla corrente) esegue `horizon-update auto`: scarica in
`/var/lib/horizon/updates`, verifica la firma, installa la ISO più recente e avvisa gli utenti che serve
riavviare. Gli aggiornamenti APT si installano da soli solo se non tolgono pacchetti; altrimenti si lasciano
a mano. Configurazione: `/etc/horizon/update-auto.conf` (`sudo horizon-update auto-config enabled=1 apps=1`),
stato: `horizon-update auto-status --json`.

### Da Horizon OS 0.1.0

La 0.1.0 non ha ancora l'app né la chiave pubblica. Usa lo strumento contenuto nella ISO (solo con ISO
che hai creato tu, perché la firma viene verificata con la chiave inclusa nella ISO stessa):

```bash
sudo mkdir -p /mnt/upd && sudo mount -o loop,ro ~/Aggiornamenti/horizon-update-0.2.0-amd64.iso /mnt/upd
sudo /mnt/upd/tools/horizon-update apply ~/Aggiornamenti/horizon-update-0.2.0-amd64.iso --trust-iso-key
sudo umount /mnt/upd && sudo reboot
```

Dalla 0.2.0 in poi basta l'app.

## Sicurezza

- `SHA256SUMS` elenca l'hash di ogni file della ISO ed è firmato con **Ed25519**
  (`SHA256SUMS.sig`). La chiave pubblica è installata in `/usr/share/horizon/keys/horizon-update.pub`.
- Prima di installare, l'app verifica la firma, l'hash di **ogni** file e che non ci siano file non
  firmati. Una ISO modificata o danneggiata viene rifiutata.
- La chiave privata (`keys/horizon-update.key`) resta solo sul PC di build e non va in git.
  **Fanne una copia di sicurezza**: senza la stessa chiave i sistemi installati non accetteranno le
  prossime ISO.
- L'aggiornamento usa come sorgente APT **solo** la ISO (i repository online non vengono toccati) e si
  ferma se dovesse rimuovere pacchetti installati, a parte quelli elencati in
  `config/packages/update-remove.list`.
- Durante l'installazione sospensione e spegnimento sono bloccati (`systemd-inhibit`) e la finestra
  non si chiude.

## Contenuto della ISO

| Percorso | Contenuto |
|---|---|
| `horizon-update.json` | versione, versione minima di partenza, novità, pacchetti nuovi/da rimuovere |
| `repo/` | repository APT: pacchetti Ubuntu cambiati rispetto a `releases/<base>.manifest`, pacchetti nuovi, `horizon-os-core` |
| `scripts/post-update` | eseguito come root alla fine (initramfs per lo splash, menu GRUB) |
| `tools/` | `horizon-update` e la chiave pubblica (per le versioni senza app) |
| `SHA256SUMS`, `SHA256SUMS.sig` | hash e firma |

L'application ID del volume è `HORIZON-OS-UPDATE <versione> FROM <minima>`: l'app lo legge dal
settore 16 della ISO per riconoscerla senza montarla.

**horizon-os-core**: dalla 0.2.0 tutti i file di Horizon (app, tema, splash, configurazione) sono un
pacchetto `.deb` creato dalla build (`build/mkcore.py`, lista `config/core-files.list`). dpkg li tiene
in ordine: un aggiornamento sostituisce i file cambiati e cancella quelli eliminati. I file che
appartengono anche a pacchetti Ubuntu (es. `/etc/gtk-3.0/settings.ini`) sono in
`/usr/share/horizon/overrides` e li copia il postinst.

## Creare una nuova versione (sul PC di build)

```bash
# config/horizon.conf: HORIZON_VERSION="0.3.0"  UPDATE_BASE="0.2.0"
# releases/0.3.0.md: le novità (righe che iniziano con "- " → mostrate nell'app)
make iso                      # ISO di installazione + out/updates/horizon-update-0.3.0-amd64.iso
git add releases/0.3.0.md releases/0.3.0.manifest
```

Un aggiornamento è cumulativo dalla `UPDATE_BASE`: per saltare versioni intermedie imposta la base più
vecchia ancora in uso (i suoi `releases/<base>.manifest` devono essere in git).

ISO di prova senza cambiare versione: `make update-test VERSION=0.2.1-test` → `out/updates-test/` (solo `horizon-os-core`
con versione nuova; base = versione corrente).
