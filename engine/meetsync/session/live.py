"""One running meeting: sound in, saved sentences out."""

import asyncio
import logging
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

from meetsync.api.messages import Channel, Meeting, Segment
from meetsync.session.echo import Heard, is_echo
from meetsync.speech.detector import Audio, Detector
from meetsync.speech.recognizer import Language, Recognized, Recognizer
from meetsync.speech.segmenter import Segmenter, Utterance
from meetsync.speech.speakers import Speakers
from meetsync.storage.store import Store

log = logging.getLogger(__name__)

BACKLOG_WARNING_MS = 30_000
RECENT_MEETING_SEGMENTS = 20
# People stop to find a word in a second language. Half a sentence cannot be corrected.
MICROPHONE_SILENCE_MS = 900
# Enough when the words already form a complete sentence.
COMPLETE_SILENCE_MS = 550
SENTENCE_ENDS = (".", "?", "!", "।")


@dataclass(frozen=True)
class Draft:
    """Recognition that started during a pause, before the sentence was surely over."""

    utterance: Utterance
    result: Future[Recognized | None]

    def complete(self) -> bool:
        if not self.result.done() or self.result.cancelled() or self.result.exception():
            return False
        found = self.result.result()
        return bool(found) and found.text.endswith(SENTENCE_ENDS) and "..." not in found.text


class LiveMeeting:
    """Use from the event loop. Recognition runs in its own thread, in order."""

    def __init__(
        self,
        meeting: Meeting,
        store: Store,
        recognizer: Recognizer,
        new_detector: Callable[[], Detector],
        on_segment: Callable[[Segment], None],
        on_backlog: Callable[[bool], None],
        languages: dict[Channel, Language | None] | None = None,
        offset_ms: int = 0,
        speakers: Speakers | None = None,
    ) -> None:
        self.meeting = meeting
        self.paused = False
        self._store = store
        self._recognizer = recognizer
        self._on_segment = on_segment
        self._on_backlog = on_backlog
        self._languages = languages or {}
        self._speakers = speakers
        self._segmenters: dict[Channel, Segmenter] = {
            "microphone": Segmenter(new_detector(), MICROPHONE_SILENCE_MS),
            "meeting": Segmenter(new_detector()),
        }
        self._queue: asyncio.Queue[tuple[Channel, Utterance, Draft | None] | None] = asyncio.Queue()
        self._spoke: dict[Channel, Language] = {}
        self._drafts: dict[Channel, Draft] = {}
        self._waiting_ms = 0
        # The helper counts from zero each time it connects.
        self._started = time.monotonic() - offset_ms / 1000
        self._offset_ms = offset_ms
        self._behind = False
        self._recent: list[Heard] = []
        self._thread = ThreadPoolExecutor(1, "recognition")
        self._task = asyncio.create_task(self._recognize())

    def add_audio(self, channel: Channel, start_ms: int, audio: Audio) -> None:
        if self.paused:
            return
        segmenter = self._segmenters[channel]
        finished = segmenter.add(self._offset_ms + start_ms, audio)
        if not finished:
            self._update_draft(channel, segmenter)
            draft = self._drafts.get(channel)
            if draft and segmenter.silent_ms >= COMPLETE_SILENCE_MS and draft.complete():
                finished = segmenter.finish()
        self._enqueue(channel, finished)

    def _update_draft(self, channel: Channel, segmenter: Segmenter) -> None:
        """Use the pause after a sentence to recognize it, so that nobody waits twice."""
        utterance = segmenter.draft
        draft = self._drafts.get(channel)
        if draft and draft.utterance is not utterance:
            # The speaker went on.
            draft.result.cancel()
            del self._drafts[channel]
            draft = None
        # Finished sentences come first when the computer is busy.
        if utterance and not draft and not self._waiting_ms:
            result = self._thread.submit(
                self._recognizer.recognize,
                utterance.audio,
                self._languages.get(channel),
                self._spoke.get(channel),
            )
            self._drafts[channel] = Draft(utterance, result)

    def audio_connected(self) -> None:
        """Keep the meeting's clock running when the helper restarts."""
        self._flush()
        self._offset_ms = int((time.monotonic() - self._started) * 1000)

    def heard_voice(self, text: str, seconds: float) -> None:
        """The user's loudspeakers now play this, and the microphone may hear it."""
        start_ms = int((time.monotonic() - self._started) * 1000)
        self._remember(Heard(text, start_ms, start_ms + int(seconds * 1000)))

    def _remember(self, heard: Heard) -> None:
        self._recent = [*self._recent[1 - RECENT_MEETING_SEGMENTS :], heard]

    def pause(self, paused: bool) -> None:
        if paused:
            self._flush()
        self.paused = paused

    async def finish(self) -> None:
        """Recognize everything already heard, then end the meeting."""
        self.paused = True
        self._flush()
        self._queue.put_nowait(None)
        await self._task
        self._thread.shutdown()
        await asyncio.to_thread(self._store.end_meeting, self.meeting.id)

    def _flush(self) -> None:
        # Meeting sound first, so that an echo of it can be recognized as one.
        for channel in ("meeting", "microphone"):
            self._enqueue(channel, self._segmenters[channel].flush())

    def _enqueue(self, channel: Channel, utterances: list[Utterance]) -> None:
        if utterances and (draft := self._drafts.pop(channel, None)):
            first = utterances[0]
            same = (first.start_ms, first.end_ms) == (
                draft.utterance.start_ms,
                draft.utterance.end_ms,
            )
            if not same:
                draft.result.cancel()
                draft = None
        else:
            draft = None
        for utterance in utterances:
            self._waiting_ms += utterance.end_ms - utterance.start_ms
            self._queue.put_nowait((channel, utterance, draft))
            draft = None
        self._report_backlog()

    def _report_backlog(self) -> None:
        behind = self._waiting_ms > BACKLOG_WARNING_MS
        if behind != self._behind:
            self._behind = behind
            self._on_backlog(behind)

    async def _recognize(self) -> None:
        loop = asyncio.get_running_loop()
        while item := await self._queue.get():
            channel, utterance, draft = item
            try:
                if draft:
                    recognized = await asyncio.wrap_future(draft.result)
                else:
                    recognized = await loop.run_in_executor(
                        self._thread,
                        self._recognizer.recognize,
                        utterance.audio,
                        self._languages.get(channel),
                        self._spoke.get(channel),
                    )
                if recognized:
                    self._spoke[channel] = recognized.language
                    await self._save(channel, utterance, recognized)
            except Exception:
                # One bad sentence must not end the meeting. Its words are never logged.
                log.exception("A sentence could not be recognized")
            self._waiting_ms -= utterance.end_ms - utterance.start_ms
            self._report_backlog()

    def _speaker(self, audio: Audio) -> int | None:
        """Who spoke. The words matter more, so a failure here is not an error."""
        if self._speakers is None:
            return None
        try:
            return self._speakers.number(audio)
        except Exception:
            log.exception("A voice could not be compared")
            return None

    async def _save(self, channel: Channel, utterance: Utterance, found: Recognized) -> None:
        if channel == "microphone" and is_echo(
            found.text, utterance.start_ms, utterance.end_ms, self._recent
        ):
            return
        speaker = None
        if channel == "meeting":
            loop = asyncio.get_running_loop()
            speaker = await loop.run_in_executor(self._thread, self._speaker, utterance.audio)
        segment = await asyncio.to_thread(
            self._store.add_segment,
            self.meeting.id,
            channel,
            utterance.start_ms,
            utterance.end_ms,
            found.language,
            found.text,
            found.confidence,
            None,
            speaker,
        )
        if channel == "meeting":
            self._remember(Heard(segment.text, segment.start_ms, segment.end_ms))
        self._on_segment(segment)
