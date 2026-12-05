# Horizon Workspace

Comanda il PC da iPhone e Apple Watch (dalla 0.3.1). Sul PC: app **Horizon Workspace** (`apps/workspace/`:
`main.py` + `qml/` interfaccia, `agent.py` servizio utente `horizon-workspace-agent`, `actions.py` elenco
fisso delle azioni, `hwcrypto.py` X25519/HKDF/HMAC con la sola libreria standard).

App Apple, server di Horizon Account, istruzioni di installazione e protocollo:
<https://github.com/HorizonDEV-sbx/Horizon-Workspace> (submodule `workspace/`).

Configurazione per utente in `~/.config/horizon-workspace/config.json` (0600: contiene le chiavi dei
dispositivi) e `admin-token` (lo usa l'app del PC per parlare con l'agente su 127.0.0.1).
Porte: TCP 47810, UDP 47811. Prova: `python3 tests/workspace-test.py`.
