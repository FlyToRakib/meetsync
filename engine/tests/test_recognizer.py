import pytest

from meetsync.speech.recognizer import is_invented


@pytest.mark.parametrize(
    ("text", "confidence"),
    [
        ("", 0.9),
        ("...", 0.9),
        ("[Music]", 0.9),
        ("Thanks for watching!", 0.3),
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
