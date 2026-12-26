"""Send each finished sentence to the other person in the right language."""

import asyncio
import logging
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from meetsync.api.messages import Listen, Segment, Speech, VoiceMode, VoiceState
from meetsync.language.interpreter import Interpreted
from meetsync.session.audio_server import Target
from meetsync.storage.store import Store
from meetsync.voice.english import Sound

log = logging.getLogger(__name__)

RECENT = 4
# Below this, the words may be a wrong guess, and the user decides.
UNCLEAR = 0.55
# When the translated voice is this far behind, only the caption is shown.
LATE_SECONDS = 6


# A long sentence is spoken in parts, so that its beginning does not wait for its end.
FIRST_PART = 25
LAST_PART = 15
PAUSE = re.compile(r"(?<=[.,;:?!।])(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bDr\.)\s+")


def spoken_parts(text: str) -> list[str]:
    parts: list[str] = []
    for piece in PAUSE.split(text.strip()):
        if parts and len(parts[-1]) < FIRST_PART:
            parts[-1] += f" {piece}"
        else:
            parts.append(piece)
    if len(parts) > 1 and len(parts[-1]) < LAST_PART:
        last = parts.pop()
        parts[-1] += f" {last}"
    return parts


class Interprets(Protocol):
    def interpret(
        self, text: str, language: Speech, target: Speech, recent: list[str]
    ) -> Interpreted: ...


class Voice(Protocol):
    def say(self, text: str) -> Sound: ...


@dataclass
class VoiceOptions:
    speak: bool
    review: bool
    listen: Listen


class Voices:
    """The client's and the user's sentences each keep their own order."""

    def __init__(
        self,
        meeting_id: int,
        store: Store,
        options: VoiceOptions,
        interpreter: Interprets,
        english: Voice | None,
        bangla: Voice | None,
        play: Callable[[Target, Sound], Awaitable[bool]],
        on_state: Callable[[VoiceState], None],
        on_translated: Callable[[int, str], None],
        on_voice: Callable[[str, float], None] = lambda text, seconds: None,
    ) -> None:
        self.mode: VoiceMode = "ai" if options.speak else "real"
        self.options = options
        self._meeting_id = meeting_id
        self._store = store
        self._interpreter = interpreter
        self._english = english
        self._bangla = bangla
        self._play = play
        self._on_state = on_state
        self._on_translated = on_translated
        self._on_voice = on_voice
        self._voice_ends = 0.0
        self._recent: list[str] = []
        self._waiting: set[int] = set()
        self._mine: asyncio.Queue[tuple[Segment, list[str]]] = asyncio.Queue()
        self._theirs: asyncio.Queue[tuple[Segment, list[str]]] = asyncio.Queue()
        self._tasks = [
            asyncio.create_task(self._work(self._mine, self._to_client)),
            asyncio.create_task(self._work(self._theirs, self._to_user)),
        ]

    def add(self, segment: Segment) -> None:
        recent = list(self._recent)
        speaker = "Speaker" if segment.channel == "microphone" else "Other person"
        self._recent = [*self._recent[1 - RECENT :], f"{speaker}: {segment.text}"]
        if segment.channel == "microphone":
            # With their real voice on, the client has already heard this sentence.
            if self.options.speak and self.mode == "ai":
                self._report(segment.id, "correcting")
                self._mine.put_nowait((segment, recent))
        elif self.options.listen != "off" and segment.language == "en":
            self._theirs.put_nowait((segment, recent))

    async def finish(self) -> None:
        """Finish the captions that were already started. Nothing more is said."""
        self.mode = "muted"
        await asyncio.gather(self._mine.join(), self._theirs.join())
        for task in self._tasks:
            task.cancel()

    async def decide(self, segment_id: int, text: str | None) -> None:
        """The user approved, edited or discarded a sentence."""
        if segment_id not in self._waiting:
            raise KeyError(segment_id)
        self._waiting.discard(segment_id)
        if text and text.strip():
            await self._say(segment_id, text.strip())
        else:
            self._report(segment_id, "not_sent")

    async def _work(
        self,
        queue: asyncio.Queue[tuple[Segment, list[str]]],
        handle: Callable[[Segment, list[str]], Awaitable[None]],
    ) -> None:
        while True:
            segment, recent = await queue.get()
            try:
                await handle(segment, recent)
            except Exception:
                log.exception("A sentence could not be interpreted")
                if segment.channel == "microphone":
                    self._report(segment.id, "failed")
            finally:
                queue.task_done()

    async def _to_client(self, segment: Segment, recent: list[str]) -> None:
        found = await asyncio.to_thread(
            self._interpreter.interpret, segment.text, segment.language, "en", recent
        )
        unsure = not found.safe or segment.confidence < UNCLEAR
        if self.options.review or unsure:
            self._waiting.add(segment.id)
            self._report(segment.id, "review", found.text, unsure)
            return
        await self._say(segment.id, found.text)

    async def _say(self, segment_id: int, text: str) -> None:
        # The user may have muted or taken over while this was being prepared.
        if self.mode != "ai" or self._english is None:
            self._report(segment_id, "not_sent", text)
            return
        for index, part in enumerate(spoken_parts(text)):
            sound = await asyncio.to_thread(self._english.say, part)
            if self.mode != "ai" or not await self._play("client", sound):
                if index == 0:
                    self._report(segment_id, "not_sent", text)
                    return
                break  # The client heard the beginning.
        self._store.set_other_text(segment_id, text)
        self._report(segment_id, "sent", text)

    async def _to_user(self, segment: Segment, recent: list[str]) -> None:
        found = await asyncio.to_thread(
            self._interpreter.interpret, segment.text, "en", "bn", recent
        )
        if not found.text:
            return
        self._store.set_other_text(segment.id, found.text)
        self._on_translated(segment.id, found.text)
        if self.options.listen == "voice" and self._bangla:
            if self._voice_ends - time.monotonic() > LATE_SECONDS:
                return
            for part in spoken_parts(found.text):
                if self.mode == "muted":
                    return
                sound = await asyncio.to_thread(self._bangla.say, part)
                if not await self._play("user", sound):
                    return
                seconds = len(sound.audio) / sound.rate
                self._voice_ends = max(self._voice_ends, time.monotonic()) + seconds
                self._on_voice(part, self._voice_ends - time.monotonic())

    def _report(
        self, segment_id: int, state: str, text: str | None = None, check: bool = False
    ) -> None:
        self._on_state(
            VoiceState.model_validate(
                {
                    "meeting_id": self._meeting_id,
                    "segment_id": segment_id,
                    "state": state,
                    "text": text,
                    "check": check,
                }
            )
        )
