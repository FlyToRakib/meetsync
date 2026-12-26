"""Turn a sentence of sound into text."""

import threading
from collections import Counter
from dataclasses import dataclass
from typing import NamedTuple, Protocol

from meetsync.api.messages import Speech as Language
from meetsync.speech.detector import Audio


@dataclass(frozen=True)
class Recognized:
    text: str
    language: Language
    confidence: float


class Recognizer(Protocol):
    def recognize(
        self, audio: Audio, language: Language | None, last: Language | None = None
    ) -> Recognized | None:
        """Return the text, or None if there was no real speech.

        Without a language, Bangla or English is detected. `last` is what the same person
        spoke before, which helps with very short sentences.
        """
        ...


class Spoken(NamedTuple):
    text: str
    confidence: float


class SpeechModel(Protocol):
    def transcribe(self, audio: Audio, language: Language) -> Spoken: ...


class DetectingModel(SpeechModel, Protocol):
    def language_probabilities(self, audio: Audio) -> dict[str, float]: ...


# Bangla is often mistaken for these related languages.
LIKE_BANGLA = ("bn", "as", "hi", "ne", "sa")
# English speech scores almost zero for these, while short Bangla speech often scores low.
BANGLA_SHARE = 0.03
# Short Bangla speech can look like any language, but rarely like certain English.
SURE_ENGLISH: dict[Language | None, float] = {"en": 0.5, None: 0.7, "bn": 0.9}


class TwoLanguages:
    """English and Bangla use different models. The English one also detects the language."""

    def __init__(self, english: DetectingModel, bangla: SpeechModel) -> None:
        self._english = english
        self._bangla = bangla
        # A model handles one sentence at a time.
        self._lock = threading.Lock()

    def recognize(
        self, audio: Audio, language: Language | None, last: Language | None = None
    ) -> Recognized | None:
        with self._lock:
            chosen = language or self._detect(audio, last)
            model = self._bangla if chosen == "bn" else self._english
            text, confidence = model.transcribe(audio, chosen)
        if is_invented(text, confidence):
            return None
        return Recognized(text, chosen, round(confidence, 3))

    def _detect(self, audio: Audio, last: Language | None) -> Language:
        found = self._english.language_probabilities(audio)
        bangla = sum(float(found.get(code, 0)) for code in LIKE_BANGLA)
        english = float(found.get("en", 0))
        if not bangla + english:
            return last or "en"
        if bangla / (bangla + english) > BANGLA_SHARE:
            return "bn"
        return "en" if english >= SURE_ENGLISH[last] else "bn"


# Whisper was trained on subtitles and writes these when it hears only noise.
INVENTED = {
    "thank you for watching",
    "thanks for watching",
    "please subscribe",
    "subscribe to my channel",
    "you",
    "সাবস্ক্রাইব করুন",
    "ধন্যবাদ দেখার জন্য",
}
LOW_CONFIDENCE = 0.5
# Sounds of thinking. Nobody needs to hear or read them.
THINKING = {"uh", "uhh", "um", "umm", "er", "erm", "hmm", "mm"}


def is_invented(text: str, confidence: float) -> bool:
    """Whether the text is probably noise rather than something that was said."""
    # Marks inside Bangla words are not word characters, so split on spaces instead.
    words = [word.strip(".,!?।\"'()[]*♪- ").lower() for word in text.split()]
    words = [word for word in words if word]
    if not words or not any(character.isalnum() for character in text):
        return True
    if set(words) <= THINKING:
        return True
    if text.strip().startswith(("[", "(", "♪")) and text.strip().endswith(("]", ")", "♪")):
        return True
    if confidence < LOW_CONFIDENCE and " ".join(words) in INVENTED:
        return True
    # A stuck model repeats itself: "the the the the the the".
    return len(words) >= 8 and Counter(words).most_common(1)[0][1] / len(words) > 0.6
