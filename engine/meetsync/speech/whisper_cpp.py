"""English recognition on Apple silicon and on computers without an NVIDIA card."""

import re
from importlib import import_module
from pathlib import Path
from typing import Any

import numpy as np

from meetsync.speech.detector import RATE, Audio
from meetsync.speech.recognizer import Language, Spoken

# Whisper needs at least one second of sound.
SHORTEST = RATE * 11 // 10
# The model looks at 30 seconds (1500 steps) even for a short sentence. A window that fits
# the sentence gave the same words four times faster. Much smaller ones become unreliable.
STEPS_PER_SECOND = 50
SMALLEST_WINDOW = 512
SPARE_STEPS = 64
LARGEST_WINDOW = 1500
REPEATED = re.compile(r"\b(\w.{7,}?)\W+\1(?!\w)", re.IGNORECASE)


def window(audio: Audio) -> int:
    needed = len(audio) * STEPS_PER_SECOND // RATE + SPARE_STEPS
    return min(max(needed, SMALLEST_WINDOW), LARGEST_WINDOW)


class WhisperCpp:
    def __init__(self, path: Path) -> None:
        library: Any = import_module("pywhispercpp.model")
        self._model: Any = library.Model(
            str(path),
            n_threads=4,
            print_progress=False,
            print_realtime=False,
            print_timestamps=False,
            redirect_whispercpp_logs_to=None,
        )

    def transcribe(self, audio: Audio, language: Language) -> Spoken:
        found = self._transcribe(audio, language, window(audio))
        # A small window sometimes makes the model say the same words again and again.
        return self._transcribe(audio, language, LARGEST_WINDOW) if repeats(found.text) else found

    def _transcribe(self, audio: Audio, language: Language, steps: int) -> Spoken:
        segments = self._model.transcribe(
            long_enough(audio),
            language=language,
            extract_probability=True,
            no_context=True,
            audio_ctx=steps,
        )
        known = [segment.probability for segment in segments if segment.probability >= 0]
        confidence = float(np.mean(known)) if known else 0.0
        return Spoken(" ".join(segment.text.strip() for segment in segments).strip(), confidence)

    def language_probabilities(self, audio: Audio) -> dict[str, float]:
        return self._model.auto_detect_language(long_enough(audio))[1]


def repeats(text: str) -> bool:
    return bool(REPEATED.search(text))


def long_enough(audio: Audio) -> Audio:
    return np.pad(audio, (0, max(0, SHORTEST - len(audio))))
