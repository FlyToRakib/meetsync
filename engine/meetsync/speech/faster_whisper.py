"""Recognition with CTranslate2, on NVIDIA cards, Apple silicon or the processor."""

import math
from importlib import import_module
from pathlib import Path
from typing import Any, Literal

from meetsync.speech.detector import Audio
from meetsync.speech.recognizer import Language, Spoken

Device = Literal["cuda", "mps", "cpu"]
PRECISION: dict[Device, str] = {"cuda": "int8_float16", "mps": "float16", "cpu": "int8"}
# Bangla needs about five tokens per word. The library stops at half of this number.
LONGEST_ANSWER = 880


class FasterWhisper:
    def __init__(self, path: Path, device: Device) -> None:
        library: Any = import_module("faster_whisper")
        self._model: Any = library.WhisperModel(
            str(path), device=device, compute_type=PRECISION[device], cpu_threads=4
        )
        self._model.max_length = LONGEST_ANSWER

    def transcribe(self, audio: Audio, language: Language) -> Spoken:
        found, _ = self._model.transcribe(
            audio,
            language=language,
            beam_size=1,
            without_timestamps=True,
            condition_on_previous_text=False,
        )
        segments = list(found)
        if not segments:
            return Spoken("", 0)
        confidence = math.exp(sum(segment.avg_logprob for segment in segments) / len(segments))
        return Spoken(" ".join(segment.text.strip() for segment in segments).strip(), confidence)

    def language_probabilities(self, audio: Audio) -> dict[str, float]:
        return dict(self._model.detect_language(audio)[2])
