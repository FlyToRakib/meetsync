"""Read and write meetings."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import Engine, bindparam, text
from sqlalchemy.types import JSON

from meetsync.api.messages import (
    ActionItem,
    Channel,
    Meeting,
    NotesLanguage,
    NotesState,
    Person,
    SearchResult,
    Segment,
)


class NewActionItem(BaseModel):
    text: dict[str, str]
    owner: str | None
    deadline: str | None
    evidence: list[int]


MEETING = "m.id, m.title, m.started_at, m.ended_at, m.notes_language, m.notes_state"
SEGMENT = (
    "s.id, s.channel, s.start_ms, s.end_ms, s.language, s.text, s.other_text, s.confidence, "
    "s.speaker"
)
ACTION_FIELDS = ("id", "meeting_id", "meeting_title", "owner", "deadline", "done")
SEARCH_LIMIT = 100


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def search_query(words: str) -> str:
    """Quote each word so that symbols are never read as search commands."""
    return " ".join('"{}"*'.format(word.replace('"', '""')) for word in words.split())


class Store:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def _rows(self, sql: str, **values: Any) -> Sequence[Any]:
        with self._engine.connect() as connection:
            return connection.execute(text(sql), values).mappings().all()

    def _write(self, sql: str, json: Sequence[str] = (), **values: Any) -> int:
        statement = text(sql)
        if json:
            statement = statement.bindparams(*(bindparam(name, type_=JSON) for name in json))
        with self._engine.begin() as connection:
            return connection.execute(statement, values).lastrowid

    def create_meeting(self, notes_language: NotesLanguage) -> Meeting:
        identity = self._write(
            "INSERT INTO meetings (started_at, notes_language, notes_state) "
            "VALUES (:now, :language, 'none')",
            now=now(),
            language=notes_language,
        )
        return self.meeting(identity)

    def meeting(self, meeting_id: int) -> Meeting:
        rows = self._rows(f"SELECT {MEETING} FROM meetings m WHERE m.id = :id", id=meeting_id)
        if not rows:
            raise KeyError(meeting_id)
        return Meeting(**rows[0])

    def meetings(self) -> list[Meeting]:
        rows = self._rows(f"SELECT {MEETING} FROM meetings m ORDER BY m.id DESC")
        return [Meeting(**row) for row in rows]

    def rename_meeting(self, meeting_id: int, title: str) -> None:
        self._write("UPDATE meetings SET title = :title WHERE id = :id", id=meeting_id, title=title)

    def end_meeting(self, meeting_id: int) -> None:
        self._write(
            "UPDATE meetings SET ended_at = :now WHERE id = :id AND ended_at IS NULL",
            id=meeting_id,
            now=now(),
        )

    def reopen_meeting(self, meeting_id: int) -> Meeting:
        self._write(
            "UPDATE meetings SET ended_at = NULL, notes_state = 'none' WHERE id = :id",
            id=meeting_id,
        )
        return self.meeting(meeting_id)

    def unfinished_meetings(self) -> list[Meeting]:
        """Meetings cut off when the app or computer stopped."""
        rows = self._rows(f"SELECT {MEETING} FROM meetings m WHERE m.ended_at IS NULL")
        return [Meeting(**row) for row in rows]

    def delete_meeting(self, meeting_id: int) -> None:
        self._write("DELETE FROM meetings WHERE id = :id", id=meeting_id)

    def add_segment(
        self,
        meeting_id: int,
        channel: Channel,
        start_ms: int,
        end_ms: int,
        language: Literal["bn", "en"],
        words: str,
        confidence: float,
        other_text: str | None = None,
        speaker: int | None = None,
    ) -> Segment:
        identity = self._write(
            "INSERT INTO segments (meeting_id, channel, start_ms, end_ms, language, text, "
            "other_text, confidence, speaker) VALUES (:meeting, :channel, :start, :end, :language, "
            ":text, :other, :confidence, :speaker)",
            meeting=meeting_id,
            channel=channel,
            start=start_ms,
            end=end_ms,
            language=language,
            text=words,
            other=other_text,
            confidence=confidence,
            speaker=speaker,
        )
        return Segment(
            id=identity,
            channel=channel,
            start_ms=start_ms,
            end_ms=end_ms,
            language=language,
            text=words,
            other_text=other_text,
            confidence=confidence,
            speaker=speaker,
        )

    def set_other_text(self, segment_id: int, other_text: str) -> None:
        self._write(
            "UPDATE segments SET other_text = :text WHERE id = :id", id=segment_id, text=other_text
        )

    def segments(self, meeting_id: int) -> list[Segment]:
        rows = self._rows(
            f"SELECT {SEGMENT} FROM segments s WHERE s.meeting_id = :id ORDER BY s.start_ms, s.id",
            id=meeting_id,
        )
        return [Segment(**row) for row in rows]

    def speakers(self, meeting_id: int) -> list[Person]:
        rows = self._rows(
            "SELECT DISTINCT s.speaker AS number, COALESCE(n.name, '') AS name FROM segments s "
            "LEFT JOIN speakers n ON n.meeting_id = s.meeting_id AND n.number = s.speaker "
            "WHERE s.meeting_id = :id AND s.speaker IS NOT NULL ORDER BY s.speaker",
            id=meeting_id,
        )
        return [Person(**row) for row in rows]

    def name_speaker(self, meeting_id: int, number: int, name: str) -> None:
        self._write(
            "INSERT INTO speakers (meeting_id, number, name) VALUES (:id, :number, :name) "
            "ON CONFLICT (meeting_id, number) DO UPDATE SET name = excluded.name",
            id=meeting_id,
            number=number,
            name=name,
        )

    def search(self, words: str) -> list[SearchResult]:
        query = search_query(words)
        if not query:
            return []
        found = self._rows(
            "SELECT s.id AS id, s.meeting_id AS meeting_id FROM segments_fts "
            "JOIN segments s ON s.id = segments_fts.rowid "
            "WHERE segments_fts MATCH :query ORDER BY s.meeting_id DESC, s.start_ms LIMIT :limit",
            query=query,
            limit=SEARCH_LIMIT,
        )
        results: list[SearchResult] = []
        for row in found:
            segment = self._rows(f"SELECT {SEGMENT} FROM segments s WHERE s.id = :id", id=row["id"])
            results.append(
                SearchResult(meeting=self.meeting(row["meeting_id"]), segment=Segment(**segment[0]))
            )
        return results

    def set_notes_state(self, meeting_id: int, state: NotesState) -> None:
        self._write(
            "UPDATE meetings SET notes_state = :state WHERE id = :id", id=meeting_id, state=state
        )

    def set_notes_language(self, meeting_id: int, language: NotesLanguage) -> None:
        self._write(
            "UPDATE meetings SET notes_language = :language WHERE id = :id",
            id=meeting_id,
            language=language,
        )

    def meetings_waiting_for_notes(self) -> list[Meeting]:
        rows = self._rows(
            f"SELECT {MEETING} FROM meetings m "
            "WHERE m.notes_state IN ('waiting', 'working') ORDER BY m.id"
        )
        return [Meeting(**row) for row in rows]

    def notes_progress(self, meeting_id: int) -> dict[str, Any]:
        """Finished steps, so that interrupted notes continue where they stopped."""
        statement = text("SELECT notes_progress FROM meetings WHERE id = :id").columns(
            notes_progress=JSON
        )
        with self._engine.connect() as connection:
            return connection.execute(statement, {"id": meeting_id}).scalar() or {}

    def save_notes_progress(self, meeting_id: int, progress: dict[str, Any]) -> None:
        self._write(
            "UPDATE meetings SET notes_progress = :progress WHERE id = :id",
            json=["progress"],
            id=meeting_id,
            progress=progress,
        )

    def save_notes(self, meeting_id: int, language: str, content: dict[str, Any]) -> None:
        self._write(
            "INSERT INTO notes (meeting_id, language, content) VALUES (:id, :language, :content) "
            "ON CONFLICT (meeting_id, language) DO UPDATE SET content = excluded.content",
            json=["content"],
            id=meeting_id,
            language=language,
            content=content,
        )

    def notes(self, meeting_id: int) -> dict[str, dict[str, Any]]:
        statement = text("SELECT language, content FROM notes WHERE meeting_id = :id").columns(
            content=JSON
        )
        with self._engine.connect() as connection:
            rows = connection.execute(statement, {"id": meeting_id}).all()
        return {row[0]: row[1] for row in rows}

    def delete_notes(self, meeting_id: int) -> None:
        self._write("DELETE FROM notes WHERE meeting_id = :id", id=meeting_id)

    def replace_action_items(self, meeting_id: int, items: Sequence[NewActionItem]) -> None:
        statement = text(
            "INSERT INTO action_items (meeting_id, text, owner, deadline, evidence, done) "
            "VALUES (:meeting, :text, :owner, :deadline, :evidence, 0)"
        ).bindparams(bindparam("text", type_=JSON), bindparam("evidence", type_=JSON))
        with self._engine.begin() as connection:
            connection.execute(
                text("DELETE FROM action_items WHERE meeting_id = :id"), {"id": meeting_id}
            )
            for item in items:
                connection.execute(statement, {"meeting": meeting_id, **item.model_dump()})

    def action_items(self) -> list[ActionItem]:
        statement = text(
            "SELECT a.id, a.meeting_id, m.title AS meeting_title, a.text, a.owner, a.deadline, "
            "a.done FROM action_items a JOIN meetings m ON m.id = a.meeting_id "
            "ORDER BY a.done, a.meeting_id DESC, a.id"
        ).columns(text=JSON)
        with self._engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()
        return [
            ActionItem(
                bangla=row["text"].get("bn"),
                english=row["text"].get("en"),
                **{key: row[key] for key in ACTION_FIELDS},
            )
            for row in rows
        ]

    def set_action_done(self, item_id: int, done: bool) -> None:
        self._write("UPDATE action_items SET done = :done WHERE id = :id", id=item_id, done=done)

    def dictionary(self) -> list[str]:
        return [row["term"] for row in self._rows("SELECT term FROM dictionary ORDER BY term")]

    def add_term(self, term: str) -> None:
        self._write("INSERT OR IGNORE INTO dictionary (term) VALUES (:term)", term=term)

    def delete_term(self, term: str) -> None:
        self._write("DELETE FROM dictionary WHERE term = :term", term=term)
