from argparse import Namespace

from cli.stop import find_pids_by_match, is_local_ollama_process, is_watcher_process


def cmd_status(_args: Namespace) -> None:
    watcher_pids = find_pids_by_match(is_watcher_process)
    ollama_pids = find_pids_by_match(is_local_ollama_process)

    if watcher_pids:
        print(f"Pipeline: IN ESECUZIONE (watcher PID: {', '.join(map(str, watcher_pids))})")
    else:
        print("Pipeline: NON IN ESECUZIONE (watcher assente)")

    if ollama_pids:
        print(f"Ollama locale: IN ESECUZIONE (PID: {', '.join(map(str, ollama_pids))})")
    else:
        print("Ollama locale: NON IN ESECUZIONE")

    command = "stop" if watcher_pids else "start"
    print(f"Azione consigliata: python main.py {command}")
