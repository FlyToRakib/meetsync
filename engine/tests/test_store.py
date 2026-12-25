from pathlib import Path

import pytest

from meetsync.storage.database import open_database
from meetsync.storage.store import NewActionItem, Store


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return Store(open_database(tmp_path / "meetsync.sqlite"))


def test_finds_bangla_and_english_words(store: Store) -> None:
    meeting = store.create_meeting("bn")
    bangla = store.add_segment(
        meeting.id, "microphone", 0, 1000, "bn", "সম্পূর্ণ প্রজেক্টটির খরচ কত হবে?", 0.9
    )
    english = store.add_segment(
        meeting.id, "meeting", 1000, 2000, "en", "The deadline is Friday.", 0.9, "শেষ সময় শুক্রবার।"
    )

    def found(words: str) -> list[int]:
        return [result.segment.id for result in store.search(words)]

    assert found("সম্পূর্ণ") == [bangla.id]
    assert found("প্রজেক্ট") == [bangla.id]
    assert found("শুক্রবার") == [english.id]
    assert found("DEADLINE") == [english.id]
    # A vowel sign must not split one word into two matches.
    assert found("ম্পূর্ণ") == []
    assert found('"friday* OR (') == []
    assert found("  ") == []


def test_deleting_a_meeting_removes_everything(store: Store) -> None:
    meeting = store.create_meeting("en")
    segment = store.add_segment(meeting.id, "meeting", 0, 1000, "en", "secret plan", 0.9)
    store.save_notes(meeting.id, "en", {"summary": "secret"})
    store.replace_action_items(
        meeting.id,
        [NewActionItem(text={"en": "Do it"}, owner=None, deadline=None, evidence=[segment.id])],
    )
    assert len(store.action_items()) == 1
    store.delete_meeting(meeting.id)
    assert store.segments(meeting.id) == []
    assert store.search("secret") == []
    assert store.notes(meeting.id) == {}
    assert store.action_items() == []


def test_finds_meetings_that_were_cut_off(store: Store) -> None:
    ended, cut_off = store.create_meeting("en"), store.create_meeting("en")
    store.end_meeting(ended.id)
    assert [meeting.id for meeting in store.unfinished_meetings()] == [cut_off.id]


def test_remembers_finished_steps(store: Store) -> None:
    meeting = store.create_meeting("en")
    assert store.notes_progress(meeting.id) == {}
    store.save_notes_progress(meeting.id, {"facts": ["দাম ৫০০"]})
    assert store.notes_progress(meeting.id) == {"facts": ["দাম ৫০০"]}
