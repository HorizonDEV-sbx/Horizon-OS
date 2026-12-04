# Horizon Kinect

Le app di Horizon Kinect (telefono o tablet Android, iPhone e iPad, Mac e Windows come secondo schermo del PC) hanno una repo loro:
**<https://github.com/HorizonDEV-sbx/Horizon-Kinect>** — installazione, gesti, build e release.

La parte per PC (l'app "Horizon Kinect" di Horizon OS, `apps/kinect/`) resta in questa repo.
Da Horizon OS 0.2.7 il codice è di 8 cifre: sul telefono serve Horizon Kinect 0.2.2 o successivo.
Per Mac e Windows c'è Horizon Kinect 0.2.6 (`.app` e `.dmg` per Mac, installer `-windows-setup.exe` e `.zip` per Windows).
Per iPhone e iPad (iOS 16 o successivo) c'è Horizon Kinect 0.2.7: un `.ipa` senza firma da installare con
AltStore o Sideloadly e il proprio Apple ID (istruzioni nella repo di Horizon Kinect).

## Tra due PC Horizon (dalla 0.3.0)

Horizon Kinect funziona anche tra PC:

- **Sul PC da guardare**: Horizon Kinect → *Condividi questo PC* → attiva **Duplica lo schermo** → *Avvia*.
  Lo schermo virtuale ripete lo schermo principale (`kscreen-doctor output.<virtuale>.mirror.<principale>`);
  se Plasma non accetta il comando, l'app indica di scegliere *Replica di* in Impostazioni → Schermi.
  Senza "Duplica" l'altro PC diventa un secondo schermo, come il tablet.
- **Sul PC che guarda**: Horizon Kinect → *Guarda un altro PC*: l'app chiede `HZK?` in broadcast sulla porta
  UDP 47800 ed elenca i PC che rispondono (o si scrive l'indirizzo a mano). Con il codice di 8 cifre si apre
  una finestra con lo schermo dell'altro PC: mouse, rotellina e tastiera vengono inviati all'altro PC; in alto
  ci sono *Schermo intero* e *Chiudi*.
- Il client è in Python (`apps/kinect/rfb.py`, `viewer.py`): VNC con autenticazione DES, codifiche Zlib,
  CopyRect e Raw, pixel BGRX disegnati direttamente con QImage.

Provato sul Mac contro un server x11vnc in Docker (immagine `hz-vnc-test`) e il PC finto
`tablet/kinect/desktop/test/fake-pc.py`: ricerca, codice errato, immagine, mouse e tastiera.
Non ancora provato tra due PC Horizon reali né la duplicazione con kscreen-doctor.
