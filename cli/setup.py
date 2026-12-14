import logging
import os
import shutil
import subprocess
from argparse import Namespace
from pathlib import Path

import config
from cli.start import is_ollama_running, wait_for_ollama

OLLAMA_DOWNLOAD_URL = "https://ollama.com/download/ollama-linux-amd64.tar.zst"
PYTHON_PACKAGES = ("faster-whisper", "av<19", "watchdog", "requests")


def run_command(command: list[str], **kwargs) -> None:
    subprocess.run(command, check=True, **kwargs)


def missing_system_packages() -> list[str]:
    missing = []
    for command, package in (("curl", "curl"), ("zstd", "zstd")):
        if shutil.which(command) is None:
            missing.append(package)

    try:
        subprocess.run(
            ["python3", "-m", "venv", "--help"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        missing.append("python3-venv")

    return missing


def install_system_prerequisites() -> None:
    logging.info("=== 1/4 Verifica prerequisiti di sistema ===")
    missing = missing_system_packages()
    if not missing:
        logging.info("Prerequisiti di sistema già presenti.")
        return

    logging.info("Installazione pacchetti di sistema mancanti: %s", ", ".join(missing))
    run_command(["sudo", "apt", "update"])
    run_command(["sudo", "apt", "install", "-y", *missing])


def prepare_directories() -> Path:
    venv_dir = config.AUDIO_NOTES_DIR / ".venv"
    for directory in (
        config.AUDIO_INBOX_DIR,
        config.NOTES_DIR,
        config.AUDIO_ARCHIVE_DIR,
        config.OLLAMA_DIR / "models",
    ):
        directory.mkdir(parents=True, exist_ok=True)
    return venv_dir


def setup_python_environment(venv_dir: Path) -> Path:
    logging.info("=== 2/4 Setup ambiente virtuale Python (.venv) ===")
    if not venv_dir.exists():
        run_command(["python3", "-m", "venv", str(venv_dir)])

    pip = venv_dir / "bin" / "pip"
    if not pip.exists():
        raise RuntimeError(f"Virtualenv non valido: manca {pip}")

    run_command([str(pip), "install", "--upgrade", "pip"])
    run_command([str(pip), "install", *PYTHON_PACKAGES])
    return pip


def install_ollama_binary() -> Path:
    logging.info("=== 3/4 Download binario locale Ollama ===")
    ollama_bin = config.OLLAMA_DIR / "bin" / "ollama"
    if ollama_bin.exists():
        logging.info("Binario Ollama già presente, salto il download.")
        return ollama_bin

    archive = config.AUDIO_NOTES_DIR / "ollama.tar.zst"
    try:
        run_command(["curl", "-L", OLLAMA_DOWNLOAD_URL, "-o", str(archive)])
        run_command(
            ["tar", "--zstd", "-xf", str(archive), "-C", str(config.OLLAMA_DIR)]
        )
    finally:
        archive.unlink(missing_ok=True)

    if not ollama_bin.exists():
        raise RuntimeError(f"Installazione Ollama incompleta: manca {ollama_bin}")
    return ollama_bin


def install_ollama_model(ollama_bin: Path, model: str) -> None:
    logging.info("=== 4/4 Download modello locale (%s) ===", model)
    environment = os.environ.copy()
    environment["OLLAMA_MODELS"] = str(config.OLLAMA_DIR / "models")
    ollama_process = None

    try:
        if not is_ollama_running():
            ollama_process = subprocess.Popen(
                [str(ollama_bin), "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=environment,
                start_new_session=True,
            )
            if not wait_for_ollama():
                raise RuntimeError("Il server Ollama temporaneo non è riuscito ad avviarsi.")

        run_command([str(ollama_bin), "pull", model], env=environment)
    finally:
        if ollama_process is not None and ollama_process.poll() is None:
            ollama_process.terminate()
            try:
                ollama_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                ollama_process.kill()

def cmd_setup(args: Namespace) -> None:
    try:
        install_system_prerequisites()
        venv_dir = prepare_directories()
        setup_python_environment(venv_dir)
        ollama_bin = install_ollama_binary()
        install_ollama_model(ollama_bin, args.ollama_model)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        logging.error("Setup non completato: %s", error)
        raise SystemExit(1) from error

    python = config.AUDIO_NOTES_DIR / ".venv" / "bin" / "python"
    logging.info("Setup completato.")
    print(f"Avvia AudioNotes con: {python} {config.AUDIO_NOTES_DIR / 'main.py'} start")
