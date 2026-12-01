# Pubblicare un aggiornamento (dal Mac, trascinando i file)

Horizon OS (PC) controlla da solo le **release GitHub** di questa repo
<https://github.com/HorizonDEV-sbx/Horizon-OS/releases>: per distribuire una nuova versione basta
creare una release e trascinarci dentro i file. Qui vanno **solo i file per PC**.

Il tablet e Horizon Kinect hanno repo e release proprie:
[Horizon-OS-Tablet](https://github.com/HorizonDEV-sbx/Horizon-OS-Tablet/releases) (immagine del tablet,
`HorizonLauncher-VERSIONE.apk`) e [Horizon-Kinect](https://github.com/HorizonDEV-sbx/Horizon-Kinect/releases)
(`HorizonKinect-VERSIONE.apk`). Il tablet controlla quelle due.

## 1. Prepara i file

```bash
make iso
```


I file da caricare:

| File | Dove si trova | Chi lo usa |
|---|---|---|
| `horizon-update-VERSIONE-amd64.iso` | `out/updates/` | i PC con Horizon OS: lo scaricano da soli |
| `horizon-update-VERSIONE-amd64.iso.sha256` | `out/updates/` | controllo del download |
| `horizon-os-VERSIONE-amd64.iso` (facoltativo) | `out/` | nuove installazioni |

## 2. Crea la release e trascina i file

1. Apri <https://github.com/HorizonDEV-sbx/Horizon-OS/releases/new>.
2. Tag: `vVERSIONE` (per esempio `v0.2.5`). Titolo: `Horizon OS VERSIONE`.
   Nella descrizione puoi incollare `releases/VERSIONE.md`.
3. Apri la cartella `out/updates` nel Finder e **trascina** i file nel riquadro
   "Attach binaries" della pagina.
4. Aspetta che tutti i file abbiano finito di caricarsi, poi **Publish release**.
   Non spuntare "Set as a pre-release": le pre-release vengono ignorate.

## Cosa succede dopo

- **PC:** entro 6 ore (o subito, con il pulsante **Cerca online** dell'app Aggiornamenti) il PC
  scarica la ISO di aggiornamento in `~/Aggiornamenti`, controlla la firma e mostra la notifica
  "Horizon OS VERSIONE disponibile". L'installazione resta una scelta dell'utente.

## Sicurezza

Ogni ISO di aggiornamento è firmata con la chiave privata `keys/horizon-update.key` (solo sul tuo
Mac). Un file caricato da altri, o modificato, viene rifiutato perché la firma non corrisponde.
Gli APK del tablet e di Horizon Kinect (nelle loro repo) si installano come aggiornamento solo se
firmati con `keys/horizon-tablet.jks`.
Tieni una copia di sicurezza di entrambe le chiavi.

Per disattivare il controllo online su un PC: scrivi `enabled=false` in
`~/.config/horizon/update-online.conf`.
