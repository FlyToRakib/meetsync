import pytest

from meetsync.language.values import missing_numbers, negative, numbers

NONE: set[int] = set()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("It costs $1,500.", {1500}),
        ("৫ লাখ টাকা", {500_000}),
        ("এটা করা উচিত নয়।", NONE),
        ("নয় দিন লাগবে", {9}),
        ("পাঁচ লাখ টাকা", {500_000}),
        ("এক হাজার ডলার", {1000}),
        ("one thousand five hundred", {1500}),
        ("a thousand dollars", {1000}),
        ("twenty five people", {25}),
        ("two lakh fifty thousand", {250_000}),
        ("২ কোটি", {20_000_000}),
        ("পাঁচশো টাকা", {500}),
        ("এক হাজার পাঁচশত ডলার", {1500}),
        ("১২ hundred", {1200}),
        ("নয়শো নব্বই টাকা", {990}),
        ("তিনটি পেজ", {3}),
        ("5, 6 and 7", {5, 6, 7}),
        ("500, no, 600", {500, 600}),
        ("July 15 at 3:30", {15, 3, 30}),
        ("No numbers here.", NONE),
        ("কোনো সংখ্যা নেই", NONE),
    ],
)
def test_finds_numbers(text: str, expected: set[int]) -> None:
    assert numbers(text) == expected


def test_compares_across_languages() -> None:
    assert not missing_numbers("The budget is $500,000.", "বাজেট পাঁচ লাখ ডলার।")
    assert missing_numbers("The budget is $50,000.", "বাজেট পাঁচ লাখ ডলার।") == {50_000}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("We will not start before Friday.", True),
        ("I don't know", True),
        ("Another note about nothingness", False),
        ("আমরা শুক্রবারের আগে কাজ শুরু করব না।", True),
        ("কাজ শেষ হয়নি", True),
        ("উনি টাকা দেননি বা পাঠাননি, করেনি", True),
        ("সমস্যা নেই", True),
        ("তিনি আপনি কোম্পানি জানি", False),
        ("নতুন ডিজাইন পাঠাবো", False),
    ],
)
def test_finds_not(text: str, expected: bool) -> None:
    assert negative(text) is expected
