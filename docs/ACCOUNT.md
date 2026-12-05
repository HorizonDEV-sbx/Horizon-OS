# Horizon Account

Account di sistema di Horizon OS (dalla 0.3.2). Si gestisce in **Impostazioni → Sistema → Horizon Account**
(app `horizon-account`); al primo accesso di ogni utente compare il benvenuto con **Più tardi**.

## Cosa lo usa

| Funzione | Cosa fa con l'account |
|---|---|
| Profilo | Nome e foto → nome e immagine dell'utente (AccountsService: schermata di accesso, menu Start) |
| Impostazioni sincronizzate | Tema dei colori, accento, icone, puntatore, sfondo (max 4 MB) tra i PC dell'account |
| Horizon Workspace | iPhone e Apple Watch dell'account trovano il PC e lo comandano anche fuori casa ([WORKSPACE.md](WORKSPACE.md)) |
| Horizon Kinect | Il PC con lo schermo condiviso acceso si annuncia agli altri PC dell'account (indirizzo e porta, mai il codice) |
| Cassaforte | Recupero della password con un codice via email ([CASSAFORTE.md](CASSAFORTE.md)) |

## Come funziona sul PC

- Sessione: `~/.config/horizon-account/session.json` (permessi 600), scritta solo dall'app Horizon Account.
  Le altre app la leggono con `hzaccount.py` (`/usr/lib/horizon/python`).
- Servizio utente `horizon-account-agent` (`systemctl --user status horizon-account-agent`): ogni 30 s
  pubblica la presenza, applica profilo e impostazioni ricevute, manda quelle cambiate. Vince l'ultima
  modifica; su un PC appena collegato vincono quelle dell'account.
- Le app annunciano i loro servizi scrivendo in `$XDG_RUNTIME_DIR/horizon-account/presence/`.
- Voce delle Impostazioni: `/usr/share/plasma/systemsettings/externalmodules/horizon-account-settings.desktop`.
- Benvenuto: `/etc/xdg/autostart/horizon-account-welcome.desktop` (esce subito se hai già fatto l'accesso o
  hai scelto «Più tardi»).

## Server

Per ora ognuno usa il proprio server (Horizon-Workspace `server/horizon_account.py`, 0.2.0, solo libreria
standard di Python e SQLite). Il server predefinito di Horizon OS è in `config/account.conf` →
`/usr/share/horizon/account.conf` ed è **vuoto**: quando ci sarà un server Horizon unico basta scriverlo lì e
pubblicare una versione. Su un singolo PC `/etc/horizon/account.conf` ha la precedenza.

Email (codici per la nuova password e per la Cassaforte): variabili `HORIZON_ACCOUNT_SMTP_*`, vedi
`server/mail.env.example`. Senza SMTP l'account funziona, ma il recupero via email è spento (le app lo dicono).

## Prove

- `python3 tests/account-test.py` — server + due PC simulati: accesso, recupero password via email, profilo,
  sincronizzazione, presenza, Cassaforte.
- `tests/vault-recovery-test.py` — recupero della Cassaforte con il vero gocryptfs (istruzioni nel file).
- `python3 tests/workspace-test.py` — Workspace con l'accesso di sistema e il passaggio dalla 0.3.1.

Non provato su Plasma vero: applicazione di tema/icone/sfondo con `plasma-apply-*`, nome e foto tramite
AccountsService, voce nelle Impostazioni e benvenuto all'avvio.
