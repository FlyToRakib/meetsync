"""Turn a sentence of sound into text."""

from collections import Counter
from dataclasses import dataclass
from typing import Literal, Protocol

from meetsync.speech.detector import Audio

Language = Literal["bn", "en"]


@dataclass(frozen=True)
class Recognized:
    text: str
    language: Language
    confidence: float


class Recognizer(Protocol):
    def recognize(self, audio: Audio, language: Language | None) -> Recognized | None:
        """Return the text, or None if there was no real speech.

        Without a language, Bangla or English is detected.
        """
        ...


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


def is_invented(text: str, confidence: float) -> bool:
    """Whether the text is probably noise rather than something that was said."""
    # Marks inside Bangla words are not word characters, so split on spaces instead.
    words = [word.strip(".,!?।\"'()[]*♪- ").lower() for word in text.split()]
    words = [word for word in words if word]
    if not words or not any(character.isalnum() for character in text):
        return True
    if text.strip().startswith(("[", "(", "♪")) and text.strip().endswith(("]", ")", "♪")):
        return True
    if confidence < LOW_CONFIDENCE and " ".join(words) in INVENTED:
        return True
    # A stuck model repeats itself: "the the the the the the".
    return len(words) >= 8 and Counter(words).most_common(1)[0][1] / len(words) > 0.6
