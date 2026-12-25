"""Recognition on Apple silicon and on computers without an NVIDIA card."""

import threading
from importlib import import_module
from pathlib import Path
from typing import Any

import numpy as np

from meetsync.speech.detector import RATE, Audio
from meetsync.speech.recognizer import Language, Recognized, is_invented

# Whisper needs at least one second of sound.
SHORTEST = RATE * 11 // 10


class WhisperCpp:
    """English and Bangla use different models; the English one also detects the language."""

    def __init__(self, english: Path, bangla: Path) -> None:
        library: Any = import_module("pywhispercpp.model")
        paths: dict[Language, Path] = {"en": english, "bn": bangla}
        self._models: dict[Language, Any] = {
            language: library.Model(
                str(path),
                print_progress=False,
                print_realtime=False,
                print_timestamps=False,
                redirect_whispercpp_logs_to=None,
            )
            for language, path in paths.items()
        }
        # A model handles one sentence at a time.
        self._lock = threading.Lock()

    def recognize(self, audio: Audio, language: Language | None) -> Recognized | None:
        if len(audio) < SHORTEST:
            audio = np.pad(audio, (0, SHORTEST - len(audio)))
        with self._lock:
            chosen = language or self._detect(audio)
            segments = self._models[chosen].transcribe(
                audio, language=chosen, extract_probability=True, no_context=True
            )
        text = " ".join(segment.text for segment in segments).strip()
        known = [segment.probability for segment in segments if segment.probability >= 0]
        confidence = float(np.mean(known)) if known else 0.0
        if is_invented(text, confidence):
            return None
        return Recognized(text, chosen, round(confidence, 3))

    def _detect(self, audio: Audio) -> Language:
        _, probabilities = self._models["en"].auto_detect_language(audio)
        # Bangla is often mistaken for these related languages.
        bangla = sum(float(probabilities.get(code, 0)) for code in ("bn", "as", "hi", "ne", "sa"))
        return "bn" if bangla > float(probabilities.get("en", 0)) else "en"
