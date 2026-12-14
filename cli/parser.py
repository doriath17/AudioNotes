import argparse
import config
from cli.setup import cmd_setup
from cli.start import cmd_start
from cli.status import cmd_status
from cli.stop import cmd_stop
from cli.syncthing import cmd_syncthing


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audionotes",
        description="Pipeline locale Voice-to-Markdown",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_setup = subparsers.add_parser(
        "setup",
        help="Installa dipendenze, Ollama e il modello predefinito",
    )
    p_setup.add_argument(
        "--ollama-model",
        default=config.OLLAMA_MODEL,
        help=f"Modello Ollama da scaricare (default: {config.OLLAMA_MODEL})",
    )
    p_setup.set_defaults(func=cmd_setup)

    # Sottocomando: start
    p_start = subparsers.add_parser("start", help="Avvia Ollama e il watcher audio")
    
    # I default arrivano direttamente da config.py
    p_start.add_argument(
        "--whisper-model",
        default=config.WHISPER_MODEL,
        help=f"Modello Whisper (default: {config.WHISPER_MODEL})",
    )
    p_start.add_argument(
        "--device",
        default=config.WHISPER_DEVICE,
        choices=["cpu", "cuda"],
        help=f"Device di inferenza (default: {config.WHISPER_DEVICE})",
    )
    p_start.add_argument(
        "--ollama-model",
        default=config.OLLAMA_MODEL,
        help=f"Modello Ollama (default: {config.OLLAMA_MODEL})",
    )
    # Flag booleano puro: False se omesso, True se passato (--no-ollama)
    p_start.add_argument(
        "--no-ollama",
        action="store_true",
        help="Non avviare automaticamente il server Ollama locale",
    )

    # Associa la funzione handler a questo sottocomando
    p_start.set_defaults(func=cmd_start)


    p_stop = subparsers.add_parser("stop", help="Arresta watcher e server Ollama locale")
    p_stop.add_argument(
        "-f", "--force",
        action="store_true",
        help="Forza la chiusura immediata (SIGKILL invece di SIGTERM)",
    )
    p_stop.set_defaults(func=cmd_stop)

    p_status = subparsers.add_parser(
        "status",
        help="Mostra se watcher e server Ollama locale sono in esecuzione",
    )
    p_status.set_defaults(func=cmd_status)

    p_sync = subparsers.add_parser("syncthing", help="Configura dispositivi e cartelle Syncthing")
    p_sync.add_argument(
        "device_id",
        nargs="?",
        default=None,
        help="Device ID dello smartphone Android (se omesso, viene richiesto interattivamente)",
    )
    p_sync.add_argument(
        "--phone-name",
        default="Android-Phone",
        help="Nome da assegnare al dispositivo su Syncthing (default: Android-Phone)",
    )
    p_sync.set_defaults(func=cmd_syncthing)

    return parser