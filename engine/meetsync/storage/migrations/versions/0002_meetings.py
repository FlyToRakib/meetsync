"""Create meetings, transcripts, notes, tasks and the dictionary."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# The default tokenizer splits Bangla words at vowel signs (Mn, Mc).
TOKENIZER = "unicode61 categories ''L* N* Co Mn Mc''"


def upgrade() -> None:
    op.create_table(
        "meetings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String, nullable=False, server_default=""),
        sa.Column("started_at", sa.String, nullable=False),
        sa.Column("ended_at", sa.String),
        sa.Column("notes_language", sa.String, nullable=False),
        sa.Column("notes_state", sa.String, nullable=False),
        sa.Column("notes_progress", sa.JSON),
    )
    op.create_table(
        "segments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "meeting_id",
            sa.Integer,
            sa.ForeignKey("meetings.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("channel", sa.String, nullable=False),
        sa.Column("start_ms", sa.Integer, nullable=False),
        sa.Column("end_ms", sa.Integer, nullable=False),
        sa.Column("language", sa.String, nullable=False),
        sa.Column("text", sa.String, nullable=False),
        sa.Column("other_text", sa.String),
        sa.Column("confidence", sa.Float, nullable=False),
    )
    op.create_table(
        "notes",
        sa.Column(
            "meeting_id",
            sa.Integer,
            sa.ForeignKey("meetings.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("language", sa.String, primary_key=True),
        sa.Column("content", sa.JSON, nullable=False),
    )
    op.create_table(
        "action_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "meeting_id",
            sa.Integer,
            sa.ForeignKey("meetings.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("text", sa.JSON, nullable=False),
        sa.Column("owner", sa.String),
        sa.Column("deadline", sa.String),
        sa.Column("evidence", sa.JSON, nullable=False),
        sa.Column("done", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.create_table(
        "dictionary",
        sa.Column("term", sa.String, primary_key=True),
    )
    op.execute(
        "CREATE VIRTUAL TABLE segments_fts USING fts5("
        f"text, other_text, content='segments', content_rowid='id', tokenize='{TOKENIZER}')"
    )
    op.execute(
        "CREATE TRIGGER segments_insert AFTER INSERT ON segments BEGIN "
        "INSERT INTO segments_fts(rowid, text, other_text) "
        "VALUES (new.id, new.text, new.other_text); END"
    )
    op.execute(
        "CREATE TRIGGER segments_delete AFTER DELETE ON segments BEGIN "
        "INSERT INTO segments_fts(segments_fts, rowid, text, other_text) "
        "VALUES ('delete', old.id, old.text, old.other_text); END"
    )
    op.execute(
        "CREATE TRIGGER segments_update AFTER UPDATE ON segments BEGIN "
        "INSERT INTO segments_fts(segments_fts, rowid, text, other_text) "
        "VALUES ('delete', old.id, old.text, old.other_text); "
        "INSERT INTO segments_fts(rowid, text, other_text) "
        "VALUES (new.id, new.text, new.other_text); END"
    )


def downgrade() -> None:
    for table in ("segments_fts", "dictionary", "action_items", "notes", "segments", "meetings"):
        op.execute(f"DROP TABLE {table}")
