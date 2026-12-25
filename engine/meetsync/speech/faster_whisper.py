"""Recognition on NVIDIA cards."""

import math
import threading
from importlib import import_module
from pathlib import Path
from typing import Any

from meetsync.speech.detector import Audio
from meetsync.speech.recognizer import Language, Recognized, is_invented


class FasterWhisper:
    def __init__(self, english: Path, bangla: Path) -> None:
        library: Any = import_module("faster_whisper")
        paths: dict[Language, Path] = {"en": english, "bn": bangla}
        self._models: dict[Language, Any] = {
            language: library.WhisperModel(str(path), device="cuda", compute_type="int8_float16")
            for language, path in paths.items()
        }
        self._lock = threading.Lock()

    def recognize(self, audio: Audio, language: Language | None) -> Recognized | None:
        with self._lock:
            chosen = language or self._detect(audio)
            found, _ = self._models[chosen].transcribe(
                audio, language=chosen, beam_size=1, condition_on_previous_text=False
            )
            segments = list(found)
        text = " ".join(segment.text.strip() for segment in segments).strip()
        if not segments:
            return None
        confidence = math.exp(sum(segment.avg_logprob for segment in segments) / len(segments))
        if is_invented(text, confidence):
            return None
        return Recognized(text, chosen, round(confidence, 3))

    def _detect(self, audio: Audio) -> Language:
        _, _, probabilities = self._models["en"].detect_language(audio)
        found = dict(probabilities)
        bangla = sum(float(found.get(code, 0)) for code in ("bn", "as", "hi", "ne", "sa"))
        return "bn" if bangla > float(found.get("en", 0)) else "en"
