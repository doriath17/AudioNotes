import logging
import os
import signal
import time
from argparse import Namespace
from pathlib import Path

import config


def is_watcher_process(cmd_args: list[str]) -> bool:
    for index, arg in enumerate(cmd_args[:-1]):
        if Path(arg).name == "main.py":
            return cmd_args[index + 1] in {"start", "--start"}
    return False


def is_local_ollama_process(cmd_args: list[str]) -> bool:
    ollama_bin = str(config.OLLAMA_DIR / "bin" / "ollama")
    return len(cmd_args) >= 2 and cmd_args[0] == ollama_bin and cmd_args[1] == "serve"


def find_pids_by_match(predicate) -> list[int]:
    """Scansiona /proc e restituisce i PID la cui cmdline soddisfa predicate(args)."""
    my_pid = os.getpid()
    matched_pids = []

    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue

        pid = int(entry.name)
        if pid == my_pid:  # Critico: evita che 'stop' uccida se stesso
            continue

        try:
            raw_cmdline = (entry / "cmdline").read_bytes()
            if not raw_cmdline:
                continue
            # Gli argomenti in cmdline sono separati da byte nulli (\x00)
            cmd_args = [arg.decode("utf-8", errors="ignore") for arg in raw_cmdline.split(b"\x00") if arg]
            if predicate(cmd_args):
                matched_pids.append(pid)
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            # Il processo è terminato durante la scansione o appartiene a un altro utente
            continue

    return matched_pids


def terminate_pids(pids: list[int], label: str, force: bool = False) -> None:
    """Invia SIGTERM (o SIGKILL con --force) e attende la chiusura effettiva."""
    if not pids:
        logging.info(f"- {label} non era in esecuzione.")
        return

    sig = signal.SIGKILL if force else signal.SIGTERM
    for pid in pids:
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            pass

    # Attende fino a 3 secondi che i processi spariscano da /proc
    deadline = time.time() + 3.0
    while time.time() < deadline:
        alive = [pid for pid in pids if Path(f"/proc/{pid}").exists()]
        if not alive:
            break
        time.sleep(0.1)

    logging.info(f"- {label} arrestato (PID: {', '.join(map(str, pids))}).")


def cmd_stop(args: Namespace) -> None:
    logging.info("Arresto di AudioNotes in corso...")

    # 1. Cerca il processo 'main.py start' (gestisce sia path relativo che assoluto)
    watcher_pids = find_pids_by_match(is_watcher_process)
    terminate_pids(watcher_pids, "Watcher Python", force=args.force)

    # 2. Cerca il server Ollama locale (se ancora attivo o avviato separatamente)
    ollama_pids = find_pids_by_match(is_local_ollama_process)
    terminate_pids(ollama_pids, "Server locale Ollama", force=args.force)

    logging.info("Chiusura completata.")