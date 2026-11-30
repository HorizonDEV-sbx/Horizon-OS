# Horizon OS Tablet — Lenovo Tab M10 FHD Plus (TB-X606X)

Horizon OS Tablet sostituisce Android di Lenovo con **Android 14 (LineageOS 21 GSI)** con lo stile di
Horizon OS: animazione di avvio Horizon, **Horizon Launcher** (barra a pillola viola sospesa, pulsante
Start, app fissate nei cerchi, orologio grande sul desktop), sfondo Horizon e colori di sistema viola.
Include Google Play.

Il tablet ha un processore ARM (MediaTek Helio P22T): la ISO di Horizon OS per PC non funziona qui.
I driver (Wi-Fi, schermo, touch, LTE, fotocamera) restano quelli di Lenovo, nella partizione vendor del
tablet: Horizon OS Tablet sostituisce solo la partizione system.

> **Attenzione.** Sbloccare il bootloader **cancella tutti i dati** del tablet. La procedura è fatta
> dalla comunità e non è supportata da Lenovo. Horizon OS Tablet 0.1.0 **non è ancora stato provato su
> un TB-X606X**: è costruito e controllato al computer, ma la prima installazione è una prova.
> Per tornare ad Android di Lenovo vedi l'ultima sezione.

## File

Nella cartella `tablet/work/out/` (dopo la build) o nella release su GitHub:

| File | Cosa è |
|---|---|
| `horizon-os-tablet-0.1.0-arm64_bgN.img.gz` | il sistema (da decomprimere: 1,4 GB → 3,1 GB) |
| `vbmeta-disabled.img` | disattiva la verifica dell'immagine di Lenovo (4 KB) |
| `horizon-os-tablet-0.1.0-arm64_bgN.sha256` | impronte per controllare i file |

## Prima di iniziare

- Batteria sopra il 50% e un cavo USB-C che trasferisce dati.
- Sul computer: gli strumenti `adb` e `fastboot`.
  - Mac: `brew install android-platform-tools`
  - Windows: "SDK Platform-Tools" dal sito Android Developers, più il driver USB di Lenovo.
- Salva foto e documenti: verranno cancellati.
- Il tablet deve avere l'ultimo aggiornamento Lenovo (Android 10).

Controlla i file:

```bash
shasum -a 256 -c horizon-os-tablet-0.1.0-arm64_bgN.sha256
```

```bash
gunzip -k horizon-os-tablet-0.1.0-arm64_bgN.img.gz
```

## 1. Opzioni sviluppatore

Sul tablet: **Impostazioni → Info sul tablet** → tocca 7 volte **Numero build**. Poi in
**Impostazioni → Sistema → Opzioni sviluppatore** attiva **Sblocco OEM** e **Debug USB**.
Collega il tablet e accetta la richiesta "Consentire il debug USB?".

```bash
adb devices
```

## 2. Sblocco del bootloader (cancella tutto)

```bash
adb reboot bootloader
```

```bash
fastboot flashing unlock
```

Sul tablet conferma con i tasti del volume e il tasto di accensione. Poi:

```bash
fastboot reboot
```

Il tablet si riavvia azzerato: completa la configurazione in fretta (senza account), riattiva
**Opzioni sviluppatore → Debug USB** come al punto 1.

## 3. Installazione di Horizon OS Tablet

```bash
adb reboot bootloader
```

```bash
fastboot --disable-verity --disable-verification flash vbmeta vbmeta-disabled.img
```

```bash
fastboot flash system horizon-os-tablet-0.1.0-arm64_bgN.img
```

Se `fastboot` risponde che la partizione system non esiste o di usare fastbootd:

```bash
fastboot reboot fastboot
```

```bash
fastboot flash system horizon-os-tablet-0.1.0-arm64_bgN.img
```

Poi azzera i dati (obbligatorio: Android 14 usa una cifratura diversa da quella di Lenovo) e riavvia:

```bash
fastboot -w
```

```bash
fastboot reboot
```

Il primo avvio dura qualche minuto, con l'animazione Horizon.

## 4. Dopo il primo avvio

1. Completa la configurazione (lingua, Wi-Fi, account Google).
2. Sulla schermata Home tocca **"Tocca qui per usare Horizon come schermata Home"** e scegli Horizon.
   Al primo avvio Horizon imposta lo sfondo, e Android 14 prende da lì i colori viola.
3. Tocca l'avviso del **tema scuro** (Horizon è pensato scuro).
4. Correzioni consigliate dalla comunità per questo tablet, in
   **Impostazioni → Phh Treble Settings → Misc**:
   - **Bluetooth workarounds**: *Mediatek*
   - **Use alternate way to detect headsets**: attivo
   - **Force headset switch**: attivo
   e riavvia.

Uso del launcher: **Start** apre il menu con tutte le app e la ricerca; **tieni premuta** un'app (nel
menu o nella barra) per fissarla o toglierla dalla barra; tocca l'orologio della barra per le sveglie.

## Problemi noti (segnalati dalla comunità con le GSI Android 13/14 su questo tablet)

- In video, fotocamera e GIF i colori possono apparire sbiaditi o verdastri.
- Alcune app bancarie possono non funzionare (controlli di sicurezza di Google).
- LTE, fotocamera e GPS non sono ancora verificati con Horizon OS Tablet.

## Tornare ad Android di Lenovo

Con **Lenovo Rescue and Smart Assistant** (LMSA, per Windows): *Rescue* → modello **TB-X606X** →
scarica e installa il firmware originale. Il tablet torna come nuovo (i dati vengono cancellati).
Facoltativo, dopo: `fastboot flashing lock` per richiudere il bootloader, **solo** con il firmware
Lenovo originale installato (con Horizon OS Tablet il tablet non si avvierebbe più).

## Come si costruisce

```bash
docker build --platform linux/amd64 -t horizon-tablet-tools tablet/
```

```bash
docker run --rm --platform linux/amd64 -v "$PWD":/src horizon-tablet-tools bash /src/tablet/build-launcher.sh
```

```bash
docker run --rm --platform linux/amd64 -v "$PWD":/src horizon-tablet-tools bash /src/tablet/build-image.sh
```

La base `lineage-21.0-20250621-UNOFFICIAL-arm64_bgN-signed.img.gz` (GSI di Andy Yan, basata su
TrebleDroid) va scaricata in `tablet/work/download/` da sourceforge.net/projects/andyyan-gsi
(cartella `lineage-21-td`). La chiave di firma del launcher è `keys/horizon-tablet.jks` (esclusa da git:
fanne una copia, serve per aggiornare il launcher).

Crediti: LineageOS, Andy Yan (GSI), TrebleDroid/phhusson, e la comunità XDA del TB-X606.
