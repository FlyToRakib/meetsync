from pathlib import Path

import pytest
from sqlalchemy import text

from meetsync.storage.database import MIGRATIONS, MigrationError, open_database


def add_setting(path: Path) -> None:
    engine = open_database(path)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO settings VALUES ('language', '\"bn\"')"))
    engine.dispose()


def read_setting(path: Path) -> str:
    engine = open_database(path)
    with engine.connect() as connection:
        value = connection.execute(text("SELECT value FROM settings")).scalar_one()
    engine.dispose()
    return value


def test_data_survives_reopening(tmp_path: Path) -> None:
    path = tmp_path / "50% বাংলা" / "meetsync.sqlite"
    add_setting(path)
    assert read_setting(path) == '"bn"'


def test_failed_update_restores_the_data(tmp_path: Path) -> None:
    path = tmp_path / "meetsync.sqlite"
    add_setting(path)

    broken = tmp_path / "migrations"
    (broken / "versions").mkdir(parents=True)
    (broken / "env.py").write_text((MIGRATIONS / "env.py").read_text(encoding="utf-8"))
    for source in (MIGRATIONS / "versions").glob("*.py"):
        (broken / "versions" / source.name).write_text(source.read_text(encoding="utf-8"))
    (broken / "versions" / "9999_broken.py").write_text(
        "from alembic import op\n"
        "revision = '9999'\n"
        "down_revision = '0002'\n"
        "def upgrade():\n"
        "    op.execute('DELETE FROM settings')\n"
        "    op.execute('COMMIT')\n"
        "    raise RuntimeError('broken')\n"
    )

    with pytest.raises(MigrationError):
        open_database(path, broken)
    assert read_setting(path) == '"bn"'
