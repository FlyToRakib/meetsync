import numpy as np
import pytest

from meetsync.speech.detector import Audio
from meetsync.speech.recognizer import Language, Spoken, TwoLanguages, is_invented


class Named:
    def __init__(self, name: str, probabilities: dict[str, float]) -> None:
        self.name = name
        self.probabilities = probabilities

    def transcribe(self, audio: Audio, language: Language) -> Spoken:
        return Spoken(self.name, 0.9)

    def language_probabilities(self, audio: Audio) -> dict[str, float]:
        return self.probabilities


@pytest.mark.parametrize(
    ("probabilities", "expected"),
    [({"en": 0.99, "bn": 0.01}, "en"), ({"en": 0.4, "bn": 0.3, "hi": 0.2}, "bn"), ({}, "en")],
)
def test_chooses_the_model_for_the_language(
    probabilities: dict[str, float], expected: Language
) -> None:
    models = TwoLanguages(Named("english", probabilities), Named("bangla", {}))
    found = models.recognize(np.zeros(16_000, dtype=np.float32), None)
    assert found
    assert found.language == expected
    assert found.text == {"en": "english", "bn": "bangla"}[expected]
    forced = models.recognize(np.zeros(16_000, dtype=np.float32), "bn")
    assert forced
    assert forced.text == "bangla"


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
