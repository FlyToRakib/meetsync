import json
from pathlib import Path
from typing import Any

import pytest

from meetsync.language.text_model import TextModelError
from meetsync.notes import writer
from meetsync.notes.writer import NotEnoughSpeech, write_notes
from meetsync.storage.database import open_database
from meetsync.storage.store import Store


class ScriptedModel:
    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.asked: list[str] = []

    def answer(
        self,
        instructions: str,
        text: str,
        schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
        timeout: float = 600,
    ) -> str:
        self.asked.append(text)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, str) else json.dumps(answer)


def fact(text: str, lines: list[int], kind: str = "decision", **more: Any) -> dict[str, Any]:
    return {"kind": kind, "text": text, "lines": lines, "owner": None, "deadline": None, **more}


def notes(*facts: str, important: tuple[int, ...] = (1,)) -> dict[str, Any]:
    return {"title": "Website", "facts": list(facts), "important": list(important)}


@pytest.fixture
def store(tmp_path: Path) -> Store:
    store = Store(open_database(tmp_path / "meetsync.sqlite"))
    meeting = store.create_meeting("en")
    store.add_segment(meeting.id, "meeting", 0, 900, "en", "How much will the website cost?", 0.9)
    store.add_segment(meeting.id, "microphone", 1000, 2000, "bn", "এক হাজার ডলার লাগবে।", 0.9)
    return store


def ignore(step: writer.Step, done: int, total: int) -> None:
    pass


def test_links_facts_and_marks_wrong_numbers(store: Store) -> None:
    model = ScriptedModel(
        {
            "facts": [
                fact("The website costs $1,000.", [2]),
                fact("Send the offer", [2], "action", owner="You"),
                fact("Invented", [99]),
            ]
        },
        notes("The website costs $1,000.", "Send the offer for $2,000.", important=(2, 9)),
        "Send the $2,000 offer",
    )
    write_notes(model, store, 1, ["en"], ignore)
    saved = store.notes(1)["en"]
    assert [item["check"] for item in saved["items"]] == [False, True]
    assert saved["summary"] == "Send the $2,000 offer."
    assert saved["check_summary"] is True
    assert saved["items"][0]["evidence"] == [store.segments(1)[1].id]
    assert store.meeting(1).title == "Website"
    (action,) = store.action_items()
    assert action.owner == "You"


def test_repairs_a_lost_not(store: Store) -> None:
    store.add_segment(1, "microphone", 3000, 4000, "bn", "শুক্রবারের আগে কাজ শুরু করবো না", 0.9)
    lost, kept = "শুক্রবারের আগে কাজ শুরু হবে।", "শুক্রবারের আগে কাজ শুরু হবে না।"
    facts = {"facts": [fact("Work will not start before Friday.", [3])]}
    write_notes(ScriptedModel(facts, notes(lost), f"১. {kept}"), store, 1, ["bn"], ignore)
    saved = store.notes(1)["bn"]
    assert (saved["summary"], saved["check_summary"]) == (kept, False)

    write_notes(ScriptedModel(facts, notes(lost), lost), store, 1, ["bn"], ignore)
    assert store.notes(1)["bn"]["items"][0]["check"] is True


def test_continues_after_an_interruption(store: Store) -> None:
    facts = {"facts": [fact("The website costs $1,000.", [2])]}
    with pytest.raises(TextModelError):
        write_notes(
            ScriptedModel(facts, TextModelError(), TextModelError()), store, 1, ["bn"], ignore
        )
    # Only the last step is asked for again.
    write_notes(ScriptedModel(notes("ওয়েবসাইটের দাম 1000 ডলার।")), store, 1, ["bn"], ignore)
    assert store.notes(1)["bn"]["items"][0]["check"] is False


def test_repairs_a_missing_sentence(store: Store) -> None:
    model = ScriptedModel(
        {"facts": [fact("A", [1]), fact("B", [2])]}, notes("Only one"), "First.", "Second."
    )
    write_notes(model, store, 1, ["en"], ignore)
    assert [item["text"] for item in store.notes(1)["en"]["items"]] == ["First.", "Second."]


def test_one_failed_part_does_not_lose_the_rest(
    store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(writer, "PART_CHARACTERS", 10)
    model = ScriptedModel(
        "not json",
        "not json",
        {"facts": [fact("The website costs $1,000.", [2])]},
        {"facts": [fact("The website costs $1,000.", [2])]},
        notes("The website costs $1,000."),
    )
    write_notes(model, store, 1, ["en"], ignore)
    assert store.notes(1)["en"]["incomplete"] is True


def test_too_little_speech(store: Store) -> None:
    meeting = store.create_meeting("en")
    store.add_segment(meeting.id, "meeting", 0, 500, "en", "Hello.", 0.9)
    with pytest.raises(NotEnoughSpeech):
        write_notes(ScriptedModel(), store, meeting.id, ["en"], ignore)
