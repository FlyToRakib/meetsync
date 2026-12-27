import numpy as np
import pytest

from meetsync.speech.detector import Audio
from meetsync.speech.recognizer import Language, Spoken, TwoLanguages, is_invented
from meetsync.speech.whisper_cpp import repeats, window


class Named:
    def __init__(self, name: str, probabilities: dict[str, float], confidence: float = 0.9) -> None:
        self.name = name
        self.probabilities = probabilities
        self.confidence = confidence

    def transcribe(self, audio: Audio, language: Language) -> Spoken:
        return Spoken(self.name, self.confidence)

    def language_probabilities(self, audio: Audio) -> dict[str, float]:
        return self.probabilities


@pytest.mark.parametrize(
    ("probabilities", "bangla_confidence", "expected"),
    [
        # Certain from the sound: the words are not asked.
        ({"en": 0.99, "bn": 0.01}, 0.99, "en"),
        ({"en": 0.2, "bn": 0.3, "hi": 0.2}, 0.6, "bn"),
        # A short Bangla phrase that looks like nothing in particular.
        ({"en": 0.4, "zh": 0.5}, 0.95, "bn"),
        ({"en": 0.73, "bn": 0.02}, 0.96, "bn"),
        # "How are you" with a Bangla accent was written as "হাবারেও মনো".
        ({"en": 0.4, "bn": 0.03, "hi": 0.04}, 0.8, "en"),
        ({"en": 0.6, "es": 0.1}, 0.74, "en"),
        ({}, 0, "en"),
    ],
)
def test_chooses_the_language(
    probabilities: dict[str, float], bangla_confidence: float, expected: Language
) -> None:
    models = TwoLanguages(Named("english", probabilities), Named("bangla", {}, bangla_confidence))
    found = models.recognize(np.zeros(16_000, dtype=np.float32), None)
    assert found
    assert found.language == expected
    assert found.text == {"en": "english", "bn": "bangla"}[expected]


def test_keeps_the_language_it_was_told() -> None:
    models = TwoLanguages(Named("english", {"en": 0.99}), Named("bangla", {}, 0.6))
    found = models.recognize(np.zeros(16_000, dtype=np.float32), "bn")
    assert found
    assert (found.language, found.text) == ("bn", "bangla")


@pytest.mark.parametrize(
    ("text", "confidence"),
    [
        ("", 0.9),
        ("...", 0.9),
        ("[Music]", 0.9),
        ("Thanks for watching!", 0.3),
        ("Uh... um.", 0.9),
        ("the the the the the the the the", 0.9),
    ],
)
def test_rejects_invented_text(text: str, confidence: float) -> None:
    assert is_invented(text, confidence)


@pytest.mark.parametrize(
    ("text", "confidence"),
    [("Yes.", 0.4), ("ঠিক আছে।", 0.4), ("Thanks for watching!", 0.9), ("No, no, no.", 0.8)],
)
def test_keeps_real_speech(text: str, confidence: float) -> None:
    assert not is_invented(text, confidence)


def test_the_window_fits_the_sentence_and_repeats_are_noticed() -> None:
    assert window(np.zeros(16_000, dtype=np.float32)) == 512
    assert window(np.zeros(16_000 * 12, dtype=np.float32)) == 664
    assert window(np.zeros(16_000 * 60, dtype=np.float32)) == 1500
    assert repeats("Client no like the color. Client no like the color.")
    assert repeats("I finished the page, I finished the page, I finished")
    assert not repeats("No, no, no. The page is ready and the pages are good.")
