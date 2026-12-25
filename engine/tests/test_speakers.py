from pathlib import Path

import numpy as np
from helpers import ByPitch, database

from meetsync.api.messages import MeetingDetail, Person
from meetsync.notes.export import to_markdown
from meetsync.notes.people import client_name, owner_name
from meetsync.speech.detector import RATE, Audio
from meetsync.speech.speakers import Speakers, features
from meetsync.storage.store import Store


def voice(level: float, seconds: float = 2) -> Audio:
    return np.full(int(RATE * seconds), level, dtype=np.float32)


def test_numbers_voices_in_order() -> None:
    speakers = Speakers(ByPitch())
    levels = [0.9, 0.3, 0.8, 0.2]
    assert [speakers.number(voice(level)) for level in levels] == [1, 2, 1, 2]
    assert speakers.number(voice(0.9, 0.5)) is None
    assert Speakers(ByPitch(), first=3).number(voice(0.9)) == 3


def test_features() -> None:
    noise = np.random.default_rng(0).normal(0, 0.1, RATE).astype(np.float32)
    assert features(noise).shape == (98, 80)


def test_names() -> None:
    one, two = Person(number=1, name=""), Person(number=2, name="Sara")
    assert client_name(1, [one]) == "Client"
    assert client_name(None, [one, two]) == "Client"
    assert [client_name(number, [one, two]) for number in (1, 2)] == ["Client 1", "Sara"]
    assert owner_name("Client 2", [one, two], "আপনি", "ক্লায়েন্ট") == "Sara"
    assert owner_name("You", [], "আপনি", "ক্লায়েন্ট") == "আপনি"


def test_saves_and_exports_names(tmp_path: Path) -> None:
    store = Store(database(tmp_path))
    meeting = store.create_meeting("en")
    for number in (1, 2):
        store.add_segment(
            meeting.id, "meeting", number, number, "en", f"Hello {number}", 1, None, number
        )
    store.name_speaker(meeting.id, 2, "Sam")
    store.name_speaker(meeting.id, 2, "Sara")
    detail = MeetingDetail(
        meeting=meeting,
        segments=store.segments(meeting.id),
        speakers=store.speakers(meeting.id),
        bangla_notes=None,
        english_notes=None,
    )
    text = to_markdown(detail, "en")
    assert "**Client 1** 0:00: Hello 1" in text
    assert "**Sara** 0:00: Hello 2" in text
