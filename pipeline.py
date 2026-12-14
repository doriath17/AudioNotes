import time
import shutil
import logging
from pathlib import Path
import requests
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from faster_whisper import WhisperModel

import re

import config

def clean_model_markdown(md_text: str) -> str:
    """Rimuove un blocco Markdown che racchiude l'intera risposta del modello."""
    cleaned = md_text.strip()
    lines = cleaned.splitlines()
    if (
        len(lines) >= 2
        and re.fullmatch(r"```(?:markdown|md)?", lines[0].strip(), re.IGNORECASE)
        and lines[-1].strip() == "```"
    ):
        cleaned = "\n".join(lines[1:-1]).strip()
    return cleaned


def safe_filename(title: str) -> str:
    """Mantiene il titolo leggibile sostituendo i soli caratteri non validi nei file."""
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", title).strip().rstrip(".")
    return filename or "Nota"


def extract_title_from_md(md_text: str, fallback_stem: str) -> tuple[str, str]:
    """Estrae e rimuove il titolo H1, restituendo anche il corpo Markdown."""
    lines = clean_model_markdown(md_text).splitlines()
    for index, line in enumerate(lines):
        if line.strip().startswith("# "):
            title = line.strip()[2:].strip()
            if title:
                body = "\n".join(lines[:index] + lines[index + 1:]).strip()
                return safe_filename(title), body
            break

    return safe_filename(fallback_stem), "\n".join(lines).strip()

def wait_for_sync_complete(filepath: Path, stability_seconds: float = 2.0) -> bool:
    """Attende che Syncthing finisca di scrivere il file prima di elaborarlo."""
    last_size = -1
    while True:
        if not filepath.exists():
            return False
        current_size = filepath.stat().st_size
        if current_size > 0 and current_size == last_size:
            return True
        last_size = current_size
        time.sleep(stability_seconds)

def transcribe_audio(model: WhisperModel, filepath: Path) -> str:
    logging.info(f"Trascrizione in corso: {filepath.name}...")
    segments, _ = model.transcribe(
        str(filepath),
        language=config.LANGUAGE,
        beam_size=5,
        vad_filter=True,  # Ignora i silenzi lunghi
    )
    return " ".join(segment.text.strip() for segment in segments).strip()


def refine_with_ollama(
    raw_text: str,
    ollama_model: str = config.OLLAMA_MODEL,
) -> str:
    logging.info(f"Rielaborazione Markdown tramite Ollama ({ollama_model})...")
    payload = {
        "model": ollama_model,
        "system": config.SYSTEM_PROMPT,
        "prompt": f"Trascrizione da rielaborare:\n\n{raw_text}",
        "stream": False,
        "options": {
            "temperature": 0.3,  # Bassa creatività per restare fedele agli appunti
        },
    }
    response = requests.post(config.OLLAMA_URL, json=payload, timeout=300)
    response.raise_for_status()
    return clean_model_markdown(response.json().get("response", ""))


def process_audio_file(
    model: WhisperModel,
    filepath: Path,
    ollama_model: str = config.OLLAMA_MODEL,
) -> None:
    # Ignora file temporanei di Syncthing o file non audio
    if filepath.name.startswith(".") or filepath.suffix.lower() not in config.AUDIO_EXTS:
        return

    if not wait_for_sync_complete(filepath):
        return

    try:
        raw_text = transcribe_audio(model, filepath)
        if not raw_text:
            logging.warning(f"Nessun parlato rilevato in {filepath.name}.")
            return

        refined_md = refine_with_ollama(raw_text, ollama_model)
        note_title, note_body = extract_title_from_md(refined_md, filepath.stem)
        md_filename = f"{note_title}.md"
        md_path = config.NOTES_DIR / md_filename

        # Evita sovrascritture se generi due note con lo stesso titolo
        counter = 1
        while md_path.exists():
            md_path = config.NOTES_DIR / f"{note_title}_{counter}.md"
            counter += 1

        final_content = (
            f"{note_body}\n\n"
            f"---\n\n"
            f"> [!note]- Trascrizione grezza ({filepath.name})\n"
            f"> {raw_text}\n"
        )

        config.NOTES_DIR.mkdir(parents=True, exist_ok=True)
        md_path.write_text(final_content, encoding="utf-8")
        logging.info(f"Nota salvata in Obsidian: {md_path}")

        # Sposta l'audio fuori dalla cartella sincronizzata
        config.AUDIO_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
        shutil.move(str(filepath), str(config.AUDIO_ARCHIVE_DIR / filepath.name))
        logging.info(f"Audio archiviato in {config.AUDIO_ARCHIVE_DIR / filepath.name}")

    except Exception as e:
        logging.error(f"Errore durante l'elaborazione di {filepath.name}: {e}")


class AudioInboxHandler(FileSystemEventHandler):
    def __init__(self, model: WhisperModel, ollama_model: str = config.OLLAMA_MODEL):
        self.model = model
        self.ollama_model = ollama_model

    def on_created(self, event):
        if not event.is_directory:
            process_audio_file(self.model, Path(event.src_path), self.ollama_model)

    def on_moved(self, event):
        # Syncthing crea un file .tmp e poi lo rinomina: on_moved intercetta il file pronto
        if not event.is_directory:
            process_audio_file(self.model, Path(event.dest_path), self.ollama_model)

def run_watcher(
    whisper_model: str = config.WHISPER_MODEL,
    device: str = config.WHISPER_DEVICE,
    compute_type: str = config.WHISPER_COMPUTE,
    ollama_model: str = config.OLLAMA_MODEL,
) -> None:
    logging.info(f"Caricamento modello Whisper '{whisper_model}'...")
    model = WhisperModel(whisper_model, device=device, compute_type=compute_type)

    for existing_file in sorted(config.AUDIO_INBOX_DIR.iterdir()):
        if existing_file.is_file():
            process_audio_file(model, existing_file, ollama_model)

    observer = Observer()
    observer.schedule(
        AudioInboxHandler(model, ollama_model),
        str(config.AUDIO_INBOX_DIR),
        recursive=False,
    )
    observer.start()
    logging.info(f"In ascolto su {config.AUDIO_INBOX_DIR} (Ctrl+C per uscire)...")

    try:
        while True:
            time.sleep(1)
    finally:
        observer.stop()
        observer.join()
