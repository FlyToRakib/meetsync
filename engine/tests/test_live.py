import asyncio
import struct
from pathlib import Path

import numpy as np

from meetsync.api.messages import Channel, Segment
from meetsync.session.audio_server import AudioServer
from meetsync.session.echo import Heard, is_echo
from meetsync.session.live import LiveMeeting
from meetsync.speech.detector import RATE, Audio
from meetsync.speech.recognizer import Language, Recognized
from meetsync.storage.database import open_database
from meetsync.storage.store import Store


class LoudIsSpeech:
    def probability(self, window: Audio) -> float:
        return 1.0 if np.abs(window).max() > 0.1 else 0.0

    def reset(self) -> None:
        pass


class ByLoudness:
    """Each loudness stands for one sentence, and one of them makes recognition fail."""

    def recognize(
        self, audio: Audio, language: Language | None, last: Language | None = None
    ) -> Recognized | None:
        level = round(float(np.abs(audio).max()), 1)
        if level == 0.9:
            raise RuntimeError("broken")
        return Recognized({0.3: "How much will it cost?", 0.5: "এক হাজার ডলার।"}[level], "en", 0.9)


def test_saves_sentences_and_survives_a_failure(tmp_path: Path) -> None:
    async def scenario() -> None:
        store = Store(open_database(tmp_path / "meetsync.sqlite"))
        shown: list[Segment] = []
        live = LiveMeeting(
            store.create_meeting("en"),
            store,
            ByLoudness(),
            LoudIsSpeech,
            shown.append,
            lambda behind: None,
        )
        speech: list[tuple[Channel, int, float]] = [
            ("meeting", 0, 0.3),
            ("microphone", 2000, 0.9),
            ("microphone", 4000, 0.5),
        ]
        for channel, start_ms, level in speech:
            live.add_audio(channel, start_ms, np.full(RATE, level, dtype=np.float32))
        live.pause(True)
        live.add_audio("meeting", 9000, np.full(RATE, 0.3, dtype=np.float32))
        await live.finish()
        saved = store.segments(live.meeting.id)
        assert [segment.channel for segment in saved] == ["meeting", "microphone"]
        assert sorted(shown, key=lambda segment: segment.start_ms) == saved
        assert store.meeting(live.meeting.id).ended_at

    asyncio.run(scenario())


def test_audio_needs_the_token() -> None:
    async def scenario() -> None:
        heard: list[tuple[Channel, int, float]] = []
        server = AudioServer(
            "secret", lambda channel, ms, audio: heard.append((channel, ms, float(audio[0])))
        )
        port = await server.start()
        frame = struct.pack("<BQH2h", 1, 1500, 2, 16384, 0)
        for token in (b"wrong\n", b"secret\n"):
            _, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(token + frame + frame[:5])
            await writer.drain()
            writer.close()
            await asyncio.sleep(0.1)
        await server.stop()
        assert heard == [("meeting", 1500, 0.5)]

    asyncio.run(scenario())


def test_notices_loudspeaker_echo() -> None:
    client = Heard("How much will the complete project cost?", 1000, 4000)
    assert is_echo("how much will the complete project costs", 1200, 4200, [client])
    assert not is_echo("The complete project is a thousand dollars", 5000, 7000, [client])
    assert not is_echo("How much will the complete project cost?", 60_000, 63_000, [client])


def test_notices_its_own_translated_voice() -> None:
    voice = Heard("খুব ভালো বুদ্ধি! এটা সহজ।", 70_000, 72_500)
    assert is_echo("খুব ভালো বুদ্ধি এটার সহজ", 70_335, 73_087, [voice])
    assert not is_echo("আমি কাল আপনাকে জানাবো", 70_335, 73_087, [voice])


class Counting:
    def __init__(self, text: str) -> None:
        self.text = text
        self.heard = 0

    def recognize(
        self, audio: Audio, language: Language | None, last: Language | None = None
    ) -> Recognized | None:
        self.heard += 1
        return Recognized(self.text, "en", 0.9)


def test_a_complete_sentence_does_not_wait_for_the_whole_pause(tmp_path: Path) -> None:
    async def saved_after(text: str, silence_ms: int) -> tuple[int, int]:
        store = Store(open_database(tmp_path / f"{len(text)}-{silence_ms}.sqlite"))
        recognizer = Counting(text)
        shown: list[Segment] = []
        live = LiveMeeting(
            store.create_meeting("en"),
            store,
            recognizer,
            LoudIsSpeech,
            shown.append,
            lambda behind: None,
        )
        live.add_audio("microphone", 0, np.full(RATE, 0.5, dtype=np.float32))
        for ms in range(0, silence_ms, 20):
            live.add_audio("microphone", 1000 + ms, np.zeros(320, dtype=np.float32))
            await asyncio.sleep(0.002)
        await asyncio.sleep(0.1)
        found = len(shown)
        await live.finish()
        return found, recognizer.heard

    async def scenario() -> None:
        # Recognized once, although it began before the sentence was over.
        assert await saved_after("It is ready.", 700) == (1, 1)
        assert await saved_after("Now I actually", 700) == (0, 1)
        assert await saved_after("Now I actually", 1100) == (1, 1)

    asyncio.run(scenario())
