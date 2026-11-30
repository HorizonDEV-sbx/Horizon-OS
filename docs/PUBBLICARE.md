# Pubblicare un aggiornamento (dal Mac, trascinando i file)

Horizon OS (PC) e le app di Horizon OS Tablet controllano da sole le **release GitHub** del progetto
<https://github.com/HorizonDEV-sbx/Horizon-OS/releases>: per distribuire una nuova versione basta
creare una release e trascinarci dentro i file.

## 1. Prepara i file

```bash
make iso
```

```bash
docker run --rm --platform linux/amd64 -v "$PWD":/src horizon-tablet-tools bash /src/tablet/build-apps.sh
```

I file da caricare:

| File | Dove si trova | Chi lo usa |
|---|---|---|
| `horizon-update-VERSIONE-amd64.iso` | `out/updates/` | i PC con Horizon OS: lo scaricano da soli |
| `horizon-update-VERSIONE-amd64.iso.sha256` | `out/updates/` | controllo del download |
| `HorizonLauncher-VERSIONE.apk` | `tablet/work/out/app/` | il tablet: avviso "Disponibile Horizon …" |
| `HorizonKinect-VERSIONE.apk` | `tablet/work/out/app/` | il tablet |
| `horizon-os-VERSIONE-amd64.iso` (facoltativo) | `out/` | nuove installazioni |

## 2. Crea la release e trascina i file

1. Apri <https://github.com/HorizonDEV-sbx/Horizon-OS/releases/new>.
2. Tag: `vVERSIONE` (per esempio `v0.2.5`). Titolo: `Horizon OS VERSIONE`.
   Nella descrizione puoi incollare `releases/VERSIONE.md`.
3. Apri la cartella `out/updates` nel Finder e **trascina** i file nel riquadro
   "Attach binaries" della pagina. Fai lo stesso con gli APK da `tablet/work/out/app`.
4. Aspetta che tutti i file abbiano finito di caricarsi, poi **Publish release**.
   Non spuntare "Set as a pre-release": le pre-release vengono ignorate.

## Cosa succede dopo

- **PC:** entro 6 ore (o subito, con il pulsante **Cerca online** dell'app Aggiornamenti) il PC
  scarica la ISO di aggiornamento in `~/Aggiornamenti`, controlla la firma e mostra la notifica
  "Horizon OS VERSIONE disponibile". L'installazione resta una scelta dell'utente.
- **Tablet:** sulla Home compare "Disponibile Horizon … : tocca per scaricarlo e installarlo".

## Sicurezza

Ogni ISO di aggiornamento è firmata con la chiave privata `keys/horizon-update.key` (solo sul tuo
Mac). Un file caricato da altri, o modificato, viene rifiutato perché la firma non corrisponde.
Gli APK del tablet si installano come aggiornamento solo se firmati con `keys/horizon-tablet.jks`.
Tieni una copia di sicurezza di entrambe le chiavi.

Per disattivare il controllo online su un PC: scrivi `enabled=false` in
`~/.config/horizon/update-online.conf`.
