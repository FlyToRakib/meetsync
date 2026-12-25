"""Open the database and bring it up to date safely."""

import sqlite3
from contextlib import closing
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.pool import ConnectionPoolEntry

MIGRATIONS = Path(__file__).parent / "migrations"


class MigrationError(Exception):
    """The update failed and the previous database was restored."""


def connect(path: Path) -> Engine:
    engine = create_engine(f"sqlite:///{path}")

    def configure(connection: DBAPIConnection, _: ConnectionPoolEntry) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    event.listen(engine, "connect", configure)
    return engine


def copy_database(source: Path, target: Path) -> None:
    """SQLite's own copy, which includes changes still in the WAL file."""
    with closing(sqlite3.connect(source)) as old, closing(sqlite3.connect(target)) as new:
        old.backup(new)


def open_database(path: Path, migrations: Path = MIGRATIONS) -> Engine:
    path.parent.mkdir(parents=True, exist_ok=True)
    config = Config()
    # Alembic reads % as the start of a variable.
    config.set_main_option("script_location", str(migrations).replace("%", "%%"))

    existed = path.exists()
    engine = connect(path)
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    if current == ScriptDirectory.from_config(config).get_current_head():
        return engine

    backup = path.with_suffix(".backup.sqlite")
    if existed:
        copy_database(path, backup)
    try:
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
    except Exception as error:
        engine.dispose()
        if existed:
            copy_database(backup, path)
        raise MigrationError(str(error)) from error
    return engine
