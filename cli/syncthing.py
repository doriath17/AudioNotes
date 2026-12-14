import json
import logging
import shutil
import subprocess
import sys
import time
from argparse import Namespace

import config

INBOX_ID = "audio-inbox"
NOTES_ID = "audionotes-notes"


def run_cmd(cmd: list[str], ignore_errors: bool = False) -> subprocess.CompletedProcess:
    """Esegue un comando di sistema. Se ignore_errors=True, equivale a '2>/dev/null || true'."""
    return subprocess.run(
        cmd,
        check=not ignore_errors,
        stdout=subprocess.DEVNULL if ignore_errors else None,
        stderr=subprocess.DEVNULL if ignore_errors else None,
        text=True,
    )


def cmd_syncthing(args: Namespace) -> None:
    # 1. Recupera e pulisce il Device ID (da argomento posizionale oppure prompt interattivo)
    raw_id = args.device_id
    if not raw_id:
        raw_id = input("Inserisci il Device ID del telefono (da Syncthing-Fork): ")

    # Rimuove qualsiasi spazio bianco o newline (equivalente di tr -d '[:space:]')
    phone_device_id = "".join(raw_id.split())
    if not phone_device_id:
        logging.error("Errore: nessun Device ID inserito.")
        sys.exit(1)

    # 2. Verifica installazione di Syncthing (equivalente di command -v syncthing)
    if shutil.which("syncthing") is None:
        logging.info("Installazione di Syncthing...")
        run_cmd(["sudo", "apt", "update"])
        run_cmd(["sudo", "apt", "install", "-y", "syncthing"])

    run_cmd(["systemctl", "--user", "enable", "--now", "syncthing"])
    time.sleep(2)

    # 3. Registra dispositivo remoto (ignora errore se già esistente)
    run_cmd(
        ["syncthing", "cli", "config", "devices", "add", "--device-id", phone_device_id, "--name", args.phone_name],
        ignore_errors=True,
    )

    # 4. Configura e condivide Audio_Inbox
    config.AUDIO_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    run_cmd(
        ["syncthing", "cli", "config", "folders", "add", "--id", INBOX_ID, "--label", "Audio Inbox", "--path", str(config.AUDIO_INBOX_DIR)],
        ignore_errors=True,
    )
    run_cmd(
        ["syncthing", "cli", "config", "folders", INBOX_ID, "devices", "add", "--device-id", phone_device_id],
        ignore_errors=True,
    )

    # 5. Rimuove eventuale vecchio ID di prova e configura Notes con versioning Staggered
    run_cmd(["syncthing", "cli", "config", "folders", "delete", "--id", "audionotes-vault"], ignore_errors=True)
    config.NOTES_DIR.mkdir(parents=True, exist_ok=True)
    run_cmd(
        ["syncthing", "cli", "config", "folders", "add", "--id", NOTES_ID, "--label", "AudioNotes", "--path", str(config.NOTES_DIR)],
        ignore_errors=True,
    )
    run_cmd(
        ["syncthing", "cli", "config", "folders", NOTES_ID, "devices", "add", "--device-id", phone_device_id],
        ignore_errors=True,
    )
    run_cmd(["syncthing", "cli", "config", "folders", NOTES_ID, "versioning", "type", "set", "staggered"])

    # 6. Crea .stignore (equivalente di cat <<EOF > "$NOTES_DIR/.stignore")
    stignore_content = (
        ".obsidian/workspace.json\n"
        ".obsidian/workspace-mobile.json\n"
        ".trash\n"
    )
    (config.NOTES_DIR / ".stignore").write_text(stignore_content, encoding="utf-8")

    # 7. Estrae myID parsando direttamente il JSON restituito da 'syncthing cli show system'
    result = subprocess.run(
        ["syncthing", "cli", "show", "system"],
        capture_output=True,
        text=True,
        check=True,
    )
    pc_id = json.loads(result.stdout)["myID"]

    print("\n=== Configurazione PC completata ===")
    print("Inserisci questo ID su Syncthing-Fork (Android) e accetta le due cartelle:")
    print(pc_id)