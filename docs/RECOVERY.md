# Disinstalla Horizon OS e Horizon Recovery (dalla 1.0.0)

## Per chi usa il PC

**Disinstalla Horizon OS** è una scheda di Impostazioni → Sistema. Chiede cosa mettere al suo posto:

| Scelta | Cosa succede al riavvio |
|---|---|
| Horizon Recovery (consigliato) | si scarica, si verifica e prende il posto di Horizon OS |
| Horizon Recovery da un file | come sopra, con `horizon-recovery-…-amd64.iso` già scaricata |
| Niente | si toglie solo Horizon OS; parte l'altro sistema, se c'è |

I file nelle cartelle personali restano **sempre**. Spariscono i programmi, le app e i file fuori dalle cartelle
personali (`/var`, `/opt`, `/usr`…). Fino al riavvio si può annullare.

**Horizon Recovery** installa Horizon OS, Ubuntu, Kubuntu, Xubuntu, Lubuntu, Linux Mint, Windows 10, Windows 11 o un
file ISO basato su Ubuntu. Due modi: *Conserva i miei file* (restringe la partizione e usa lo spazio liberato) oppure
*Cancella il disco*. Windows si scarica dalla pagina ufficiale di Microsoft, aperta dentro la Recovery.

Limiti: sul disco servono 4 GB di RAM; con il disco cifrato la Recovery si usa solo da chiavetta; Windows richiede un
PC UEFI e **non legge** i file del disco di Horizon OS; solo le partizioni ext4 si possono restringere.

## Horizon SoftLock

Attivo di serie. Con SoftLock attivo il PC avvia i sistemi installati prima di chiavette e rete (UEFI), le partizioni di
Horizon OS hanno l'attributo GPT `RequiredPartition`, una chiavetta di installazione fa comparire un avviso e Horizon
Recovery rifiuta ogni sistema diverso da Horizon OS. Si disattiva da **Impostazioni → Sistema → Horizon SoftLock** (password
di amministratore), nella Recovery, o con *Disinstalla Horizon OS*. Riga di comando: `horizon-softlock status|on|off`.

**Impostazioni del BIOS** (dalla 1.0.2): con SoftLock attivo Horizon OS non le apre. Una regola polkit nega la richiesta
(`40-horizon-softlock.rules`), `horizon-softlock.service` toglie allo spegnimento quella fatta da root (bit 0 di
`OsIndications`) e la voce sparisce dal menu di GRUB (`31_horizon-bios`, variabile `horizon_softlock` in `grubenv`).

**Non è un blocco totale**: il tasto del BIOS e il menu di avvio all'accensione arrivano prima di Horizon OS, e gli
installer Linux ignorano l'attributo. Il blocco completo è la password del BIOS/UEFI, che si mette dal BIOS. Niente
password del disco: perderla vorrebbe dire perdere i file.

Le due schede sono plugin di Impostazioni in `apps/settings/` (C++ e QML); il lavoro lo fanno sempre `engine.py`.

## Come funziona

1. `apps/uninstall/engine.py prepare` verifica la Recovery (SHA256SUMS firmato Ed25519, stessa chiave degli
   aggiornamenti), la copia in `/horizon-recovery`, prepara un `/etc` minimo (utenti, password, reti, nome del PC) e il
   nuovo menu di avvio in `/.horizon-uninstall`, aggiorna l'initramfs e per ultimo scrive `plan`.
2. Al riavvio `apps/uninstall/initramfs/horizon-uninstall` (initramfs, `local-bottom`) controlla che il piano sia di quel
   PC (`machine-id`) e cancella **solo** le cartelle di sistema elencate nello script. Se manca la corrente, riprende.
3. GRUB avvia `/horizon-recovery` con `boot=horizonrec` (`recovery/initramfs/horizonrec`): tutto in RAM, disco libero.
4. `recovery/app/engine.py` decide lo spazio (`decide()`, senza toccare il disco), restringe, scrive il programma di
   installazione nella partizione `HZ_INSTALLER` in fondo al disco e prepara l'avvio. Se qualcosa fallisce toglie le
   partizioni create e riallarga quella dei file.
5. Dopo la reinstallazione di Horizon OS, `reclaim-installer` toglie `HZ_INSTALLER` e recupera lo spazio.

Build: `make stage FROM=96 TO=96` → `out/recovery/`. Nella release servono la ISO di installazione con `.sha256` **e**
`.sha256.sig`, e la ISO della Recovery: senza, le due app non trovano niente online.

Test: `tests/test_recovery.py` (decisioni e menu), `tests/uninstall-disk-test.sh` (rimozione su un disco finto).
