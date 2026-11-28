# Profili hardware Neo

I profili Neo sono **ottimizzazioni aggiuntive** per i PC Neo certificati. Non sono requisiti minimi:
Horizon OS funziona su qualsiasi PC compatibile (profilo "PC generico"; minimi: Intel Core i3-5005U /
i5-5200U / i7-5500U, AMD Ryzen 3000, 8 GB di RAM).

| Profilo | CPU | RAM | Disco | GPU | Ottimizzazioni |
|---|---|---|---|---|---|
| Neo Starter | Intel i3 14ª gen | 16 GB DDR4 | SSD SATA 512 GB | integrata | EPP `balance_performance`, mq-deadline, sysctl writeback/cache |
| Neo Basic | Intel i5 14ª gen | 16 GB DDR4 | NVMe 512 GB | integrata | EPP `balance_performance`, NVMe senza scheduler, sysctl |
| Neo Pro | Intel i7 14ª gen | 16 GB DDR4 | NVMe 1 TB | RTX 5070 | EPP `performance`, NVIDIA: memoria video preservata in sospensione, `nvidia-drm.modeset=1`, servizi nvidia-suspend/resume/hibernate, cache shader 10 GB |

Per **tutti** i PC: scheduler I/O per tipo di disco (`/etc/udev/rules.d/60-horizon-iosched.rules`),
zram, sysctl per il gaming (`/etc/sysctl.d/90-horizon.conf`).

## Rilevamento

`/usr/lib/horizon/neo-profile` (servizio `horizon-neo-profile.service`, a ogni avvio):

1. **DMI/SMBIOS** — se `sys_vendor`, `product_name` o `board_name` contengono "Neo Starter", "Neo Basic"
   o "Neo Pro", vale quel profilo. **È il metodo consigliato per i PC Neo**: il produttore imposta il
   nome del modello nel firmware (es. `product_name = "Neo Pro"`).
2. **Euristica** (se il DMI non lo indica): tutte le condizioni del profilo devono essere vere —
   modello CPU (regex sulla 14ª gen), RAM tra 14 e 18 GB, tipo del disco di sistema, GPU (integrata o
   RTX 5070).
3. Altrimenti "PC generico": nessuna ottimizzazione specifica.

> ⚠️ Gli identificativi DMI reali dei PC Neo non sono ancora stati forniti: finché non lo sono vale
> l'euristica. Per aggiungerli basta modificare la regex in `detect()` o il campo `match` dei profili
> in `neo/profiles/*.json`.

Il risultato è in `/run/horizon/neo-profile.json` (letto da Specsheet e Neo Diagnostics); sui PC Neo
viene creato anche `/run/horizon/neo-pc`, che abilita il controllo automatico di Neo Diagnostics.

```bash
/usr/lib/horizon/neo-profile detect      # cosa verrebbe rilevato (non modifica nulla)
sudo /usr/lib/horizon/neo-profile apply  # applica (lo fa già il servizio all'avvio)
/usr/lib/horizon/neo-profile status
```

## Neo Diagnostics

Motore: `horizon-neo-diagnostics` (solo analisi) / `sudo horizon-neo-diagnostics --fix`. Sui PC Neo
gira da solo 10 minuti dopo l'avvio e poi ogni giorno (`horizon-neo-diagnostics.timer`); su tutti i
PC si può usare dall'app "Neo Diagnostics" (la correzione chiede la password di amministratore).

| Controllo | Correzione automatica |
|---|---|
| Servizi di sistema falliti | `reset-failed` + riavvio, verifica |
| Pacchetti danneggiati / installazioni interrotte | `dpkg --configure -a`, `apt-get -f install` |
| Spazio su disco (< 5 GB o < 10%) | cache APT, kernel vecchi, log a 200 MB, runtime Flatpak inutilizzati |
| Driver grafici | GPU NVIDIA senza driver → `ubuntu-drivers install`; segnala MOK con Secure Boot |
| Rete (interfacce "unmanaged") | override NetworkManager + riavvio |
| zram | riattivazione dello swap compresso |
| Flathub / Flatpak scelti nell'installazione | aggiunta di Flathub, installazione in sospeso |
| Profilo hardware Neo | riapplicazione |
| Errori dall'ultimo avvio | solo informativo (ultime righe nel dettaglio) |

Registro leggibile: `/var/log/horizon/neo-diagnostics.log`; registro JSON (cronologia nell'app):
`/var/log/horizon/neo-diagnostics.jsonl`.
