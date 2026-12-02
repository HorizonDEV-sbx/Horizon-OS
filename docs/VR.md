# Horizon VR Station

La realtà virtuale di Horizon OS (solo PC, dalla 0.2.8) con un **Meta Quest 2, 3, 3S o Pro**.
Il PC fa i calcoli e manda l'immagine al visore, senza fili (Wi-Fi) o con il cavo USB-C.
Nel visore si apre la **Home VR di Horizon**: un paesaggio viola con la libreria dei giochi VR
installati in Steam, le app di Horizon e il pulsante **Desktop del PC**, che mostra lo schermo del PC
in una finestra nel visore.

![Horizon VR Station](screenshots/vr-station.jpg)

## Cosa serve

- Una scheda video NVIDIA o AMD adatta alla VR (indicativamente GTX 1070 / RX 5700 o superiori)
- Steam (dall'App Store) con SteamVR, il Quest in **modalità sviluppatore** e un cavo USB-C
  (serve per la prima configurazione anche se poi giochi senza fili)
- Per il Wi-Fi: PC collegato al router con il cavo di rete, Quest su Wi-Fi a 5 o 6 GHz

## Prima configurazione

Apri **Horizon VR Station** dal menu e segui i passi:

1. **Steam** e **SteamVR**: se mancano, l'app apre l'App Store o chiede a Steam di installare SteamVR.
2. **Componenti VR** (circa 180 MB, una volta sola): ALVR (streaming PC → Quest), il motore della Home VR
   (Godot 4) e WayVR (desktop nel visore). Versioni fisse, ognuna controllata con lo SHA-256
   (`apps/vrstation/components.json`); vengono salvate in `~/.local/share/horizon-vr`.
3. **Quest**: attiva la modalità sviluppatore (app Meta Horizon sul telefono → il visore → *Modalità
   sviluppatore*), collega il Quest con il cavo, nel visore conferma *Consenti debug USB*, poi premi
   **Installa app**. L'app ALVR si trova nel visore in *Libreria → Origini sconosciute*.
4. Scegli **Wi-Fi** o **Cavo USB-C**.

## Giocare

1. Premi **Avvia VR**: parte SteamVR con ALVR e poi la Home VR.
2. Indossa il Quest e apri l'app **ALVR** (con il cavo si apre da sola).
3. La prima volta il visore compare nell'app sul PC: premi **Accetta**.
4. Nella Home: punta con il controller e premi il grilletto; la levetta scorre la libreria.
   *Giochi VR* avvia i giochi di Steam, *App di Horizon* le apre sul desktop del PC,
   *Desktop del PC* mostra lo schermo del PC nel visore. **Ferma VR** spegne tutto.

**Anteprima Home** apre la Home in una finestra anche senza visore (tasto destro per guardarsi intorno).

## Come funziona

| Parte | Cosa fa |
|---|---|
| `apps/vrstation/main.py`, `qml/` | app sul PC: configurazione, avvio e spegnimento |
| `apps/vrstation/vr.py` | controlli, download, adb, libreria dei giochi, API locale di ALVR (provabile da terminale: `vr.py status`) |
| `apps/vrstation/home/` | Home VR (progetto Godot 4, OpenXR su SteamVR) |
| ALVR 20.14.1 | driver di SteamVR che manda l'immagine al Quest |
| WayVR 26.8.0 | desktop del PC nel visore |

## Cosa è verificato

Provato su un Mac: interfaccia dell'app, rilevamento dei giochi VR da Steam, download con controllo
SHA-256 (un file alterato viene scartato), estrazione di ALVR e Godot, Home VR in finestra con clic sui
pannelli. **Non ancora provato con un Quest, SteamVR e una scheda video vera.**
