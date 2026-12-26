import asyncio
from pathlib import Path

import numpy as np
from helpers import database

from meetsync.api.messages import Segment, Speech, VoiceState
from meetsync.language.interpreter import Interpreted
from meetsync.session.audio_server import Target
from meetsync.session.voices import VoiceOptions, Voices, spoken_parts
from meetsync.storage.store import Store
from meetsync.voice.english import Sound


class Repeat:
    def interpret(
        self, text: str, language: Speech, target: Speech, recent: list[str]
    ) -> Interpreted:
        return Interpreted(text, True)


class FiveSeconds:
    def say(self, text: str) -> Sound:
        return Sound(100, np.zeros(500, dtype=np.float32))


class Call:
    """A live call without real models. It must be made inside the event loop."""

    def __init__(self, folder: Path) -> None:
        self.store = Store(database(folder))
        self.meeting = self.store.create_meeting("en")
        self.played: list[Target] = []
        self.states: list[VoiceState] = []
        self.captions: list[str] = []
        self.four_captions = asyncio.Event()
        self.voiced: list[tuple[str, float]] = []
        self.voices = Voices(
            self.meeting.id,
            self.store,
            VoiceOptions(speak=True, review=False, listen="voice"),
            Repeat(),
            FiveSeconds(),
            FiveSeconds(),
            self._play,
            self.states.append,
            self._caption,
            lambda text, seconds: self.voiced.append((text, seconds)),
        )

    def _caption(self, segment_id: int, text: str) -> None:
        self.captions.append(text)
        if len(self.captions) == 4:
            self.four_captions.set()

    async def _play(self, target: Target, sound: Sound) -> bool:
        self.played.append(target)
        return True

    def add(self, channel: str, text: str, confidence: float) -> Segment:
        segment = self.store.add_segment(
            self.meeting.id,
            "meeting" if channel == "meeting" else "microphone",
            0,
            900,
            "en",
            text,
            confidence,
        )
        self.voices.add(segment)
        return segment


def test_asks_before_sending_an_unclear_sentence(tmp_path: Path) -> None:
    async def scenario() -> None:
        call = Call(tmp_path)
        unclear = call.add("microphone", "Backpack.", 0.39)
        call.add("microphone", "The website is ready.", 0.8)
        await call.voices.finish()
        # The mode is muted while finishing, so nothing is said at the end of a call.
        assert call.played == []
        review = next(state for state in call.states if state.state == "review")
        assert (review.segment_id, review.check) == (unclear.id, True)

    asyncio.run(scenario())


def test_a_late_translated_voice_catches_up(tmp_path: Path) -> None:
    async def scenario() -> None:
        call = Call(tmp_path)
        for number in range(4):
            call.add("meeting", f"Sentence {number}.", 0.9)
        await call.four_captions.wait()
        await asyncio.sleep(0.05)
        # The third would start 10 seconds late, so it is only written.
        assert call.played == ["user", "user"]
        assert [round(seconds) for _, seconds in call.voiced] == [5, 10]

    asyncio.run(scenario())


def test_a_long_sentence_is_spoken_in_parts() -> None:
    long = "Yesterday I finished the login page, but the client did not like the color, so I will."
    assert spoken_parts(long) == [
        "Yesterday I finished the login page,",
        "but the client did not like the color, so I will.",
    ]
    assert spoken_parts("Yes, the price is $1,200.50, sir.") == [
        "Yes, the price is $1,200.50, sir."
    ]
    assert len(spoken_parts("I will send the new files today to Mr. Rahman and Dr. Khan.")) == 1
    assert spoken_parts("আমি কাল আপনাকে নতুন ডিজাইন পাঠাবো। তারপর আমরা একসঙ্গে কথা বলব।") == [
        "আমি কাল আপনাকে নতুন ডিজাইন পাঠাবো।",
        "তারপর আমরা একসঙ্গে কথা বলব।",
    ]
