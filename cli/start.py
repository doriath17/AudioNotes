import logging
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from argparse import Namespace

import config

def is_ollama_running(
    url: str = "http://localhost:11434/api/tags",
    warn: bool = True,
) -> bool:
    """Verifica se il server Ollama risponde già sulla porta 11434."""
    try:
        with urllib.request.urlopen(url, timeout=1.0) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError):
        if warn:
            logging.warning("Ollama non risponde sulla porta 11434.")
        return False


def wait_for_ollama(timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_ollama_running(warn=False):
            return True
        time.sleep(0.5)
    return False


def _handle_sigterm(signum: int, frame) -> None:
    """Converte SIGTERM in SystemExit per forzare l'esecuzione del blocco finally."""
    sys.exit(0)


def cmd_start(args: Namespace) -> None:
    # Lazy import: evita di caricare faster_whisper/watchdog quando si eseguono altri comandi (es. setup)
    from pipeline import run_watcher

    config.AUDIO_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    config.NOTES_DIR.mkdir(parents=True, exist_ok=True)
    config.AUDIO_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Prepara directory ed environment per Ollama (equivalente di mkdir -p + export)
    models_dir = config.OLLAMA_DIR / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    os.environ["OLLAMA_MODELS"] = str(models_dir)

    # Registra handler per SIGTERM (es. quando verrà lanciato il comando 'stop')
    signal.signal(signal.SIGTERM, _handle_sigterm)

    ollama_proc: subprocess.Popen | None = None

    try:
        # 2. Avvia Ollama in background solo se richiesto e non già attivo
        if not args.no_ollama and not is_ollama_running():
            ollama_bin = config.OLLAMA_DIR / "bin" / "ollama"
            if not ollama_bin.exists():
                logging.error(f"Binario Ollama non trovato in {ollama_bin}. Esegui prima 'setup'.")
                sys.exit(1)

            logging.info("Avvio del server Ollama locale...")
            ollama_proc = subprocess.Popen(
                [str(ollama_bin), "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,  # Isola Ollama dai Ctrl+C diretti sul terminale; lo chiudiamo noi nel finally
            )

        if ollama_proc is not None and not wait_for_ollama():
            raise RuntimeError("Il server Ollama locale non è riuscito ad avviarsi.")

        # 3. Esegue il watcher nel thread principale (sostituisce il lancio di voice_to_md.py)
        compute_type = "float16" if args.device == "cuda" else config.WHISPER_COMPUTE
        run_watcher(
            whisper_model=args.whisper_model,
            device=args.device,
            compute_type=compute_type,
            ollama_model=args.ollama_model,
        )

    except KeyboardInterrupt:
        logging.info("Interruzione ricevuta (Ctrl+C).")
    except RuntimeError as error:
        logging.error(str(error))
        raise SystemExit(1) from error
    finally:
        # 4. Cleanup garantito (equivalente di trap cleanup INT TERM EXIT)
        if ollama_proc is not None and ollama_proc.poll() is None:
            logging.info("Arresto del server Ollama locale...")
            ollama_proc.terminate()  # Invia SIGTERM al processo figlio
            try:
                ollama_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                ollama_proc.kill()   # Fallback SIGKILL se non risponde entro 5s
        logging.info("AudioNotes arrestato.")