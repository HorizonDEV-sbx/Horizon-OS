# Cassaforte

App di Horizon OS (dalla 0.3.0) per tenere i file riservati in una cartella cifrata e protetta da password.

## Come si usa

1. Apri **Cassaforte** dal menu e scegli una password (almeno 8 caratteri).
2. Si apre la cartella `~/Cassaforte`: quello che metti lì viene cifrato da solo.
3. **Chiudi** quando hai finito: `~/Cassaforte` sparisce e i file restano solo in forma cifrata.
   La Cassaforte si chiude anche da sola dopo 5 minuti, 15 minuti o 1 ora senza uso (oppure mai), e allo spegnimento.

Se dimentichi la password **i file non si possono recuperare**: non esiste una chiave di riserva.

## Come funziona

- Cifratura con [gocryptfs](https://nuetzlich.net/gocryptfs/) (AES-256-GCM, nomi dei file cifrati), come utente
  normale tramite FUSE: non servono permessi di amministratore.
- File cifrati: `~/.local/share/horizon-vault/dati` (cartella con permessi 700). Copiandola in un backup si
  salvano i file in forma cifrata; si riaprono con la stessa password.
- Chiusura automatica: opzione `-i` di gocryptfs (smonta dopo il tempo scelto senza accessi).
- Logica in `apps/vault/vault.py` (anche da terminale: `vault.py status|create|open|close|passwd`,
  la password arriva da stdin), interfaccia in `apps/vault/main.py` e `qml/Main.qml`.
