import pytest

from meetsync.voice.bangla import in_bangla_letters
from meetsync.voice.english import LONGEST, readable, split_sounds
from meetsync.voice.numbers import BANGLA, say_bangla
from meetsync.voice.pronounce import to_ipa


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("It costs $1,200.", "It costs one thousand two hundred dollars."),
        ("$1.5 million", "one point five million dollars"),
        ("$19.99", "nineteen dollars and ninety nine cents"),
        ("by July 15", "by July fifteenth"),
        ("at 4:30 PM", "at four thirty PM"),
        ("in 2026", "in twenty twenty six"),
        ("a 20% discount", "a twenty percent discount"),
        ("the 22nd", "the twenty second"),
        ("2,000 users", "two thousand users"),
        ("example.com", "example dot com"),
    ],
)
def test_reads_english_numbers(text: str, expected: str) -> None:
    assert readable(text) == expected


def test_reads_bangla_numbers() -> None:
    assert len(BANGLA) == 100
    assert say_bangla("$1,250") == "এক হাজার দুইশো পঞ্চাশ ডলার"
    assert say_bangla("$5 ডলার") == "পাঁচ ডলার"
    assert say_bangla("৪টায়") == "চারটায়"
    assert say_bangla("২.৫ লাখ") == "দুই দশমিক পাঁচ লাখ"


def test_pronounces_new_words() -> None:
    assert to_ipa(["R", "AH0", "K", "IY1", "B"]) == "ɹəkˈib"
    assert in_bangla_letters("stɹˈIp") == "স্টরাইপ"


def test_cuts_long_sentences_at_a_pause() -> None:
    parts = split_sounds(("a" * 300 + ", ") * 3)
    assert all(len(part) <= LONGEST for part in parts)
    assert parts[0].endswith(",")
