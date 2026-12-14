# AudioNotes — Pipeline Locale Voice-to-Markdown

Pipeline completamente locale e privata per trasformare registrazioni vocali catturate da smartphone Android in appunti Markdown strutturati sul PC, con sincronizzazione automatica bidirezionale tramite **Syncthing**.

## Come funziona

1. **Trascrizione (`faster-whisper`):** converte l'audio in testo grezzo in locale (modello `large-v3-turbo` quantizzato `int8` su CPU).
2. **Rielaborazione (`Ollama` + `gemma3:4b`):** ripulisce intercalari ed esitazioni, organizza il contenuto in Markdown standard (titoli, elenchi, grassetti, tabelle, blocchi di codice) e usa il titolo `#` principale come nome del file. Il titolo viene rimosso dal contenuto perché è già visibile nel nome della nota.
3. **Archiviazione e Sync (`Syncthing`):** salva la nota `.md` in `Notes/` (sincronizzata verso il telefono) e sposta l'audio originale in `Audio_Archive/` (fuori da Syncthing, liberando automaticamente spazio sullo smartphone).

---

## Struttura della Repository

```text
~/AudioNotes/
├── main.py                  # Entry point della CLI
├── cli/                     # Comandi setup, start, stop, status e syncthing
├── pipeline.py              # Watcher, Whisper e generazione delle note
├── config.py                # Configurazione predefinita
├── Audio_Inbox/             # Cartella sincronizzata in ingresso per gli audio (ignorata da Git)
├── Notes/                   # Cartella sincronizzata con le note .md generate (ignorata da Git)
├── Audio_Archive/           # Archivio locale degli audio già elaborati (ignorata da Git)
└── ollama/                  # Binario Ollama e pesi dei modelli locali (ignorata da Git)
```

---

## Installazione e Setup

Clona la repository in `~/AudioNotes`, entra nella cartella ed esegui il comando CLI di setup:

```bash
cd ~/AudioNotes
python3 main.py setup
```

È supportato anche l'alias `python3 main.py --setup`. Il comando non richiede che `.venv` o le dipendenze Python del progetto siano già installate.

Per installare un modello Ollama diverso dal valore predefinito:

```bash
python3 main.py setup --ollama-model gemma3:12b
```

Il comando esegue automaticamente:

1. Verifica e installa eventuali pacchetti di sistema mancanti (`curl`, `zstd`, `python3-venv`) tramite `apt`.
2. Crea l'ambiente virtuale `.venv` e installa `faster-whisper`, PyAV `<19` (richiesto dalla versione corrente di `faster-whisper`), `watchdog` e `requests`.
3. Scarica il binario di **Ollama** in `~/AudioNotes/ollama` senza sporcare il sistema globale.
4. Scarica il modello Ollama selezionato (predefinito: **`gemma3:4b`**) nella cartella isolata `~/AudioNotes/ollama/models`.

Il nuovo flusso di installazione è mantenuto nel comando Python. `setup.sh` resta nel repository esclusivamente come implementazione legacy; per nuove installazioni usa `python3 main.py setup`.

---

## Scelta dei Modelli e Gestione Risorse

- **LLM (`gemma3:4b`):** scelto per il miglior compromesso tra qualità di strutturazione in italiano e consumo di memoria. Occupa circa **3,4 GB di RAM**, risultando sostenibile su laptop/PC senza GPU dedicata o con RAM limitata.
- **Gestione automatica della RAM di Ollama:** quando non riceve richieste per circa 5 minuti, Ollama **scarica automaticamente il modello dalla RAM** liberando risorse per il sistema, mantenendo i pesi salvati su disco in `~/AudioNotes/ollama/models` per i riavvii successivi.
- **Speech-to-Text (`large-v3-turbo`):** configurato con `compute_type="int8"` su CPU per mantenere alta precisione anche su termini tecnici inglesi mescolati all'italiano. Per una singola esecuzione puoi selezionare `--device cuda`; la CLI usa allora `float16` per Whisper. I valori predefiniti permanenti si trovano in `config.py`.

---

## Utilizzo della CLI

La CLI Python è l'interfaccia principale del progetto. Dalla cartella della repository:

```bash
cd ~/AudioNotes
.venv/bin/python main.py --help
```

Ogni comando può essere scritto sia in forma posizionale sia con il prefisso `--`. Le forme seguenti sono equivalenti:

```bash
.venv/bin/python main.py setup
.venv/bin/python main.py --setup
.venv/bin/python main.py start
.venv/bin/python main.py --start
```

### Avviare la pipeline

```bash
.venv/bin/python main.py start
```

Cosa fa il comando `start`:

- Imposta `OLLAMA_MODELS=~/AudioNotes/ollama/models` e avvia il server Ollama locale in background (se non è già attivo sulla porta `11434`).
- Crea le cartelle `Audio_Inbox/`, `Notes/` e `Audio_Archive/` se mancanti.
- Carica il modello Whisper selezionato.
- Elabora subito eventuali file audio arrivati in `Audio_Inbox/` mentre lo script era spento, poi resta in ascolto di nuovi file.

I valori predefiniti sono letti da `config.py`. Il comando equivalente con tutti i valori espliciti è:

```bash
.venv/bin/python main.py start \
  --whisper-model large-v3-turbo \
  --device cpu \
  --ollama-model gemma3:4b
```

Puoi cambiare i modelli per una singola esecuzione:

```bash
.venv/bin/python main.py --start \
  --whisper-model small \
  --ollama-model gemma3:4b
```

Questo comando è valido: `--start` è un alias di `start` e le opzioni successive modificano la configurazione effettivamente usata dalla pipeline. Per utilizzare un server Ollama già gestito esternamente, aggiungi `--no-ollama`; in tal caso il comando non avvia il binario locale.

### Verificare lo stato

```bash
.venv/bin/python main.py status
```

È supportato anche `.venv/bin/python main.py --status`. Il comando controlla senza modificare lo stato del sistema e mostra separatamente:

- se il watcher Python è in esecuzione;
- se il server Ollama locale è in esecuzione;
- se è consigliato avviare la pipeline con `start` o arrestarla con `stop`.

### Fermare la pipeline

```bash
.venv/bin/python main.py stop
```

Il comando invia `SIGTERM` al watcher e al server Ollama locale. Per richiedere la chiusura forzata:

```bash
.venv/bin/python main.py stop --force
```

Se il comando `start` è in esecuzione in primo piano, puoi anche premere `Ctrl+C`: il watcher e l'eventuale processo Ollama avviato da quella sessione vengono arrestati durante la pulizia.

### Configurare Syncthing

```bash
.venv/bin/python main.py syncthing "<DEVICE_ID_ANDROID>"
```

Se ometti il Device ID, la CLI lo chiede interattivamente. Opzionalmente puoi impostare il nome del telefono:

```bash
.venv/bin/python main.py syncthing "<DEVICE_ID_ANDROID>" --phone-name "Il mio telefono"
```

Le forme con `--stop`, `--status` e `--syncthing` sono accettate come alias dei rispettivi comandi posizionali. Per l'utilizzo quotidiano usa direttamente la CLI Python invece degli script shell.

---

## Sincronizzazione Mobile (Android) <-> PC con Syncthing

La sincronizzazione usa due cartelle condivise:

- **`Audio_Inbox` (ID: `audio-inbox`):** bidirezionale. Quando il PC elabora un audio e lo sposta in `Audio_Archive/`, la rimozione viene propagata allo smartphone liberando memoria.
- **`Notes` (ID: `audionotes-notes`):** sincronizza le note `.md` generate dal PC verso il telefono, con versioning _Staggered_ e `.stignore` preconfigurato per ignorare file temporanei di editor come Obsidian.

### Fase 1: Preparazione su Android

1. Installa **Syncthing-Fork** su Android (consigliata rispetto all'app ufficiale deprecata, disponibile su F-Droid / GitHub / Play Store).
2. Avvia l'app, concedi il permesso **Accesso a tutti i file** e disattiva l'ottimizzazione della batteria per evitare che Android interrompa la sincronizzazione in background.
3. Apri il menu laterale -> **Mostra ID dispositivo** (Device ID) e copialo (ti servirà sul PC).

### Fase 2: Configurazione lato PC

Puoi configurare il PC **automaticamente da terminale (CLI)** oppure **manualmente tramite interfaccia web**.

#### Opzione A — Da terminale con `syncthing cli` (Consigliata)

Puoi usare il comando CLI automatico passando il Device ID del telefono:

```bash
.venv/bin/python ~/AudioNotes/main.py syncthing <DEVICE_ID_ANDROID>
```

Oppure eseguire manualmente i singoli comandi `syncthing cli` che lo script utilizza sotto il cofano:

```bash
# 1. Installa Syncthing (se assente) e abilita il servizio utente systemd
sudo apt update && sudo apt install -y syncthing
systemctl --user enable --now syncthing

# 2. Registra il telefono tra i dispositivi remoti
syncthing cli config devices add --device-id "<DEVICE_ID_ANDROID>" --name "Android-Phone"

# 3. Crea e condividi la cartella Audio_Inbox
mkdir -p ~/AudioNotes/Audio_Inbox
syncthing cli config folders add --id "audio-inbox" --label "Audio Inbox" --path "$HOME/AudioNotes/Audio_Inbox"
syncthing cli config folders "audio-inbox" devices add --device-id "<DEVICE_ID_ANDROID>"

# 4. Crea e condividi la cartella Notes con versioning Staggered
mkdir -p ~/AudioNotes/Notes
syncthing cli config folders add --id "audionotes-notes" --label "AudioNotes" --path "$HOME/AudioNotes/Notes"
syncthing cli config folders "audionotes-notes" devices add --device-id "<DEVICE_ID_ANDROID>"
syncthing cli config folders "audionotes-notes" versioning type set "staggered"

# 5. Recupera il Device ID del PC da inserire su Android
syncthing cli show system | grep -oE '"myID": *"[^"]+"' | cut -d'"' -f4
```

#### Opzione B — Dalla pagina Web (Web GUI)

1. Assicurati che Syncthing sia in esecuzione sul PC:
   ```bash
   systemctl --user enable --now syncthing
   ```
2. Apri la Web GUI dal browser all'indirizzo:
   **`http://127.0.0.1:8384`**
   _(In alternativa puoi aprirla direttamente da terminale con il comando `syncthing browser`)._
3. **Aggiungi lo smartphone:**
   - Clicca su **+ Aggiungi dispositivo remoto** in basso a destra.
   - Incolla il **Device ID** copiato da Android, imposta un nome (es. `Android-Phone`) e clicca **Salva**.
4. **Condividi `Audio_Inbox`:**
   - Clicca su **+ Aggiungi cartella** (a sinistra).
   - **Etichetta cartella:** `Audio Inbox` | **ID cartella:** `audio-inbox` | **Percorso cartella:** `~/AudioNotes/Audio_Inbox`.
   - Vai nella scheda **Condivisione**, spunta `Android-Phone` e clicca **Salva**.
5. **Condividi `Notes`:**
   - Clicca nuovamente su **+ Aggiungi cartella**.
   - **Etichetta cartella:** `AudioNotes` | **ID cartella:** `audionotes-notes` | **Percorso cartella:** `~/AudioNotes/Notes`.
   - Nella scheda **Condivisione**, spunta `Android-Phone`.
   - Nella scheda **Controllo versioni file**, seleziona **Scaglionato (Staggered)** e clicca **Salva**.
6. **Copia l'ID del PC:**
   - In alto a destra clicca su **Azioni -> Mostra ID** e copia il codice QR/testuale del PC.

### Fase 3: Collegamento finale su Android

1. Apri **Syncthing-Fork** su Android, vai nella scheda **Dispositivi**, tocca **+** e incolla il **Device ID del PC** (oppure accetta la notifica di richiesta connessione che compare in alto).
2. Dopo pochi secondi compariranno due notifiche per le cartelle condivise dal PC (`Audio Inbox` e `AudioNotes`):
   - Accetta **`Audio Inbox`** associandola a una cartella locale sul telefono (es. `/storage/emulated/0/AudioNotes/Audio_Inbox`).
   - Accetta **`AudioNotes`** associandola a una seconda cartella locale (es. `/storage/emulated/0/AudioNotes/Notes`).

### Gestione rapida del servizio Syncthing su PC

| Azione                 | Comando                                    | Effetto                                                       |
| :--------------------- | :----------------------------------------- | :------------------------------------------------------------ |
| **Controlla stato**    | `systemctl --user status syncthing`        | Mostra se il servizio è `active (running)` o eventuali errori |
| **Avvia ora**          | `systemctl --user start syncthing`         | Avvia Syncthing solo per la sessione corrente                 |
| **Ferma ora**          | `systemctl --user stop syncthing`          | Arresta il processo liberando RAM e banda                     |
| **Abilita al boot**    | `systemctl --user enable --now syncthing`  | Avvia subito e in automatico a ogni login                     |
| **Disabilita al boot** | `systemctl --user disable --now syncthing` | Ferma subito e disattiva l'avvio automatico                   |
| **Visualizza log**     | `journalctl --user -u syncthing -n 30`     | Mostra le ultime 30 righe di log per debug                    |

---

## Sequenza di Utilizzo Quotidiano (Workflow Mobile)

1. **Avvia il ricevitore sul PC:** lancia `~/AudioNotes/.venv/bin/python ~/AudioNotes/main.py start` (verifica che Syncthing sia attivo su PC e Android).
2. **Registra la nota vocale sul telefono:** usa qualsiasi app di registrazione vocale (esportando in `.m4a`, `.mp3`, `.wav`, `.ogg`, `.flac`, `.aac` o `.opus`) e salva il file nella cartella locale `Audio_Inbox` dello smartphone.
3. **Trasferimento automatico:** Syncthing invia l'audio al PC. La pipeline ignora i file temporanei e gli elementi nascosti, quindi attende il completamento della scrittura su disco prima di partire.
4. **Elaborazione locale sul PC:**
   - Whisper trascrive il parlato.
   - `gemma3:4b` struttura gli appunti e genera il titolo `# ...`.
   - Viene salvato il file `Notes/Titolo Generato.md`, usando il titolo del modello come nome e rimuovendo il titolo `#` dal contenuto (con in fondo un callout collassabile `> [!note]- Trascrizione grezza` contenente il testo originale).
   - L'audio viene spostato in `Audio_Archive/` sul PC (e rimosso automaticamente da `Audio_Inbox` sul telefono).
5. **Lettura su Mobile:** attendi qualche secondo che Syncthing sincronizzi `Notes/` e apri la nota Markdown appena generata direttamente dallo smartphone (con Obsidian, Markor, Zettel Notes o qualsiasi viewer Markdown).

---

## Note Aggiuntive e Personalizzazione

- **Personalizzare prompt, lingua o valori predefiniti:** le costanti principali (`WHISPER_MODEL`, `WHISPER_DEVICE`, `OLLAMA_MODEL`, `LANGUAGE`, `SYSTEM_PROMPT`) si trovano in `config.py`. Per cambiare i modelli senza modificare il file usa le opzioni del comando `start`.
- **Pulizia di `Audio_Archive/`:** poiché gli audio archiviati non vengono cancellati dal PC ma solo spostati fuori dalla cartella sincronizzata, ricorda di svuotare periodicamente `~/AudioNotes/Audio_Archive` se registri molti file lunghi.
- **Coda offline:** se registri più note vocali quando il PC è spento, Syncthing le accumulerà in `Audio_Inbox/` alla prima riconnessione e il comando `start` le elaborerà tutte in sequenza prima di passare all'ascolto dei nuovi file.
