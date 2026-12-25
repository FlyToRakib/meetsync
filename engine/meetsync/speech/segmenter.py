"""Cut a stream of sound into sentences."""

from dataclasses import dataclass

import numpy as np

from meetsync.speech.detector import RATE, WINDOW, Audio, Detector

WINDOW_MS = WINDOW * 1000 // RATE
SPEECH_STARTS = 0.5
SPEECH_CONTINUES = 0.35
# Sound kept before the first and after the last detected speech.
PADDING_MS = 200
SHORTEST_SPEECH_MS = 250
LONGEST_MS = 12_000
# When a sentence is too long, look for a quiet place in this last part.
SPLIT_SEARCH_MS = 4_000
# A gap in arriving sound longer than this is silence, not a late frame.
GAP_MS = 250


@dataclass(frozen=True)
class Utterance:
    start_ms: int
    end_ms: int
    audio: Audio


class Segmenter:
    def __init__(self, detector: Detector, silence_ms: int = 600) -> None:
        self._detector = detector
        self._silence_windows = max(1, silence_ms // WINDOW_MS)
        self._padding = PADDING_MS // WINDOW_MS
        self._pending = np.zeros(0, dtype=np.float32)
        self._windows: list[Audio] = []
        self._speech: list[bool] = []
        self._speaking = False
        self._silent = 0
        self._start_ms = 0
        self._next_ms: int | None = None

    def add(self, start_ms: int, audio: Audio) -> list[Utterance]:
        """Add sound that began at `start_ms` and return finished sentences."""
        finished: list[Utterance] = []
        if self._next_ms is not None and start_ms - self._next_ms > GAP_MS:
            finished += self.flush()
        if self._next_ms is None:
            self._start_ms = start_ms
        self._next_ms = start_ms + len(audio) * 1000 // RATE

        self._pending = np.concatenate([self._pending, audio])
        while len(self._pending) >= WINDOW:
            window, self._pending = self._pending[:WINDOW], self._pending[WINDOW:]
            if utterance := self._add_window(window):
                finished.append(utterance)
        return finished

    def flush(self) -> list[Utterance]:
        """Finish the current sentence, for a pause or the end of a meeting."""
        utterance = self._take(len(self._windows)) if self._speaking else None
        self._detector.reset()
        self._pending = np.zeros(0, dtype=np.float32)
        self._windows, self._speech = [], []
        self._speaking, self._silent, self._next_ms = False, 0, None
        return [utterance] if utterance else []

    def _add_window(self, window: Audio) -> Utterance | None:
        probability = self._detector.probability(window)
        speech = probability >= (SPEECH_CONTINUES if self._speaking else SPEECH_STARTS)
        self._windows.append(window)
        self._speech.append(speech)

        if not self._speaking:
            if speech:
                self._speaking, self._silent = True, 0
            else:
                self._drop(len(self._windows) - self._padding)
            return None

        self._silent = 0 if speech else self._silent + 1
        if self._silent >= self._silence_windows:
            utterance = self._take(len(self._windows) - self._silent + self._padding)
            self._speaking, self._silent = False, 0
            self._drop(len(self._windows) - self._padding)
            return utterance
        if len(self._windows) * WINDOW_MS >= LONGEST_MS:
            return self._take(self._quietest())
        return None

    def _quietest(self) -> int:
        first = len(self._windows) - SPLIT_SEARCH_MS // WINDOW_MS
        loudness = [float(np.abs(window).mean()) for window in self._windows[first:]]
        # Average three windows so that one quiet consonant is not chosen.
        smooth = np.convolve(loudness, np.ones(3) / 3, mode="same")
        return first + int(np.argmin(smooth[1:-1])) + 2

    def _take(self, count: int) -> Utterance | None:
        count = min(max(count, 0), len(self._windows))
        windows, speech = self._windows[:count], self._speech[:count]
        start_ms = self._start_ms
        self._drop(count)
        if sum(speech) * WINDOW_MS < SHORTEST_SPEECH_MS:
            return None
        return Utterance(start_ms, start_ms + count * WINDOW_MS, np.concatenate(windows))

    def _drop(self, count: int) -> None:
        if count > 0:
            del self._windows[:count]
            del self._speech[:count]
            self._start_ms += count * WINDOW_MS
