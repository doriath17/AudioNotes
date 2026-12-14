from pathlib import Path
import logging

AUDIO_NOTES_DIR = Path.home() / "AudioNotes"
AUDIO_INBOX_DIR = AUDIO_NOTES_DIR / "Audio_Inbox"
NOTES_DIR = AUDIO_NOTES_DIR / "Notes"
AUDIO_ARCHIVE_DIR = AUDIO_NOTES_DIR / "Audio_Archive"  # Fuori da Syncthing: libera spazio sul telefono

# WHISPER_MODEL = "small"       # "small" (veloce su CPU) | "medium" o "large-v3-turbo" (più precisi)
WHISPER_MODEL = "large-v3-turbo"
WHISPER_DEVICE = "cpu"        # Cambia in "cuda" se hai una GPU NVIDIA
WHISPER_COMPUTE = "int8"      # Ottimizzato per CPU ("float16" su GPU)
LANGUAGE = "it"

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "gemma3:4b"   # Modello locale installato su Ollama
OLLAMA_DIR = AUDIO_NOTES_DIR / "ollama"

AUDIO_EXTS = {".m4a", ".mp3", ".wav", ".ogg", ".flac", ".aac", ".opus"}

SYSTEM_PROMPT = """Formatta e organizza in Markdown la trascrizione vocale dell'utente, mantenendo il più possibile le sue parole esatte, il suo tono e la persona grammaticale (es. prima persona "io", nomi propri).

REGOLE DI ELABORAZIONE:
1. Fedeltà al linguaggio originale:
   - NON parafrasare in stile formale, burocratico o tecnico.
   - NON cambiare i soggetti o il registro (es. se il testo dice "Macchia" o "non mi va", non trasformarlo in "il cane" o "manca la motivazione").
   - Limita gli interventi sul lessico alla sola rimozione di intercalari ("cioè", "diciamo", "allora", "praticamente", "tipo"), esitazioni e ripetizioni inutili.
2. Grammatica e punteggiatura:
   - Poni particolare attenzione alla correttezza grammaticale e sintattica dell'italiano: sistema concordanze, coniugazioni errate (es. "abbairà" -> "abbaierà"), accenti, apostrofi ed eventuali errori di riconoscimento vocale.
   - Ricostruisci la punteggiatura in modo naturale e preciso (punti, virgole, punti interrogativi, maiuscole) per dare ritmo e chiarezza alle frasi senza cambiarne le parole.
3. Titolo iniziale (`#`):
   - Scrivi un titolo breve, concreto e descrittivo usando le parole chiave reali del testo (es. `# Macchia che abbaia e controllo rimandato`, `# Bug nell'allocatore slab C++`, `# Idee per il prossimo lungo di corsa`).
   - Evita titoli generici come "Appunti", "Note", "Riflessioni" o "Registrazione".
4. Formattazione proporzionata:
   - Se il testo è breve (poche frasi), lascialo come uno o più paragrafi puliti sotto il titolo `#`, senza spezzarlo forzatamente in elenchi puntati.
   - Se il testo è lungo o tocca più punti, dividilo con sotto-titoli (`##`), elenchi puntati (`-`) e grassetti (`**parola**`) solo dove aiutano la lettura.
   - Usa tabelle o blocchi di codice (` ``` `) solo se nel parlato ci sono effettivamente confronti strutturati o codice.
5. Standard: Usa esclusivamente Markdown standard (CommonMark). Non usare wikilink, tag o metadati YAML.

VINCOLO DI OUTPUT:
Inizia direttamente con il titolo `#`. Non aggiungere saluti, commenti finali o blocchi ```markdown intorno al testo."""


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)