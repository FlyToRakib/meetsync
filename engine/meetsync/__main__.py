"""Start the engine. The desktop app runs this and reads one JSON line from stdout."""

import argparse
import json
import logging
import os
import socket
import sys
import threading
from pathlib import Path

import uvicorn

from meetsync.api.app import create_app
from meetsync.models.downloads import ModelLibrary
from meetsync.models.hardware import detect
from meetsync.service import Service
from meetsync.storage.database import MigrationError, open_database

log = logging.getLogger("meetsync")


def announce(message: dict[str, object]) -> None:
    print(json.dumps(message), flush=True)


def stop_with_parent(server: uvicorn.Server) -> None:
    """Stdin closes when the desktop app exits, even after a crash."""
    sys.stdin.buffer.read()
    server.should_exit = True


def main() -> int:
    parser = argparse.ArgumentParser(prog="meetsync")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--models-dir", type=Path)
    parser.add_argument("--origin", action="append", required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)

    # Removed at once so that child processes never inherit it.
    token = os.environ.pop("MEETSYNC_TOKEN", "")
    if len(token) < 32:
        announce({"event": "failed", "code": "token_missing"})
        return 2

    try:
        database = open_database(args.data_dir / "meetsync.sqlite")
    except MigrationError:
        log.exception("Database update failed")
        announce({"event": "failed", "code": "database_update_failed"})
        return 3

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    service = Service(database, ModelLibrary(args.models_dir or args.data_dir / "models"), detect())
    app = create_app(token, frozenset(args.origin), service)
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    threading.Thread(target=stop_with_parent, args=(server,), daemon=True).start()
    # The socket already accepts connections once uvicorn starts listening.
    listener.listen()
    announce({"event": "ready", "port": listener.getsockname()[1]})
    try:
        server.run(sockets=[listener])
    finally:
        database.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
