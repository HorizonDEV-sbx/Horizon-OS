# Cassaforte

App di Horizon OS (dalla 0.3.0) per tenere i file riservati in una cartella cifrata e protetta da password.

## Come si usa

1. Apri **Cassaforte** dal menu e scegli una password (almeno 8 caratteri).
2. Si apre la cartella `~/Cassaforte`: quello che metti lì viene cifrato da solo.
3. **Chiudi** quando hai finito: `~/Cassaforte` sparisce e i file restano solo in forma cifrata.
   La Cassaforte si chiude anche da sola dopo 5 minuti, 15 minuti o 1 ora senza uso (oppure mai), e allo spegnimento.

Se dimentichi la password e non hai attivato il recupero, **i file non si possono recuperare**.

## Recupero con Horizon Account (dalla 0.3.2)

Con l'accesso a [Horizon Account](ACCOUNT.md) puoi attivare il recupero (alla creazione o dopo, con la
password attuale). Se dimentichi la password: **Password dimenticata?** → **Mandami il codice** → scrivi il
codice arrivato all'email dell'account e la nuova password. I file restano come sono.

La chiave principale di gocryptfs è divisa in due: il PC tiene la chiave mescolata (XOR) con un segreto
casuale (`~/.local/share/horizon-vault/recupero.json`), il server custodisce solo il segreto e lo consegna
dopo il codice via email (6 cifre, 15 minuti, 5 tentativi). Né il server né chi ha solo il disco hanno
entrambe le metà. La nuova password si imposta con `gocryptfs -passwd -masterkey=stdin`.
Serve un server di Horizon Account che possa mandare email.

## Come funziona

- Cifratura con [gocryptfs](https://nuetzlich.net/gocryptfs/) (AES-256-GCM, nomi dei file cifrati), come utente
  normale tramite FUSE: non servono permessi di amministratore.
- File cifrati: `~/.local/share/horizon-vault/dati` (cartella con permessi 700). Copiandola in un backup si
  salvano i file in forma cifrata; si riaprono con la stessa password.
- Chiusura automatica: opzione `-i` di gocryptfs (smonta dopo il tempo scelto senza accessi).
- Logica in `apps/vault/vault.py` (anche da terminale: `vault.py status|create|open|close|passwd`,
  la password arriva da stdin), interfaccia in `apps/vault/main.py` e `qml/Main.qml`.
