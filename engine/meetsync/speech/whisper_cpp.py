"""English recognition on Apple silicon and on computers without an NVIDIA card."""

from importlib import import_module
from pathlib import Path
from typing import Any

import numpy as np

from meetsync.speech.detector import RATE, Audio
from meetsync.speech.recognizer import Language, Spoken

# Whisper needs at least one second of sound.
SHORTEST = RATE * 11 // 10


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
        segments = self._model.transcribe(
            long_enough(audio), language=language, extract_probability=True, no_context=True
        )
        known = [segment.probability for segment in segments if segment.probability >= 0]
        confidence = float(np.mean(known)) if known else 0.0
        return Spoken(" ".join(segment.text.strip() for segment in segments).strip(), confidence)

    def language_probabilities(self, audio: Audio) -> dict[str, float]:
        return self._model.auto_detect_language(long_enough(audio))[1]


def long_enough(audio: Audio) -> Audio:
    return np.pad(audio, (0, max(0, SHORTEST - len(audio))))
