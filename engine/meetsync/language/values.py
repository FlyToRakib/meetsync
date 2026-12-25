"""Find numbers and "not" in Bangla and English so that they can be compared."""

import re
import unicodedata
from fractions import Fraction

BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
SCALES = {
    "hundred": 100, "thousand": 1000, "k": 1000, "lakh": 100_000, "lac": 100_000,
    "million": 1_000_000, "crore": 10_000_000, "billion": 1_000_000_000,
    "শ": 100, "শো": 100, "শত": 100, "হাজার": 1000, "লাখ": 100_000, "লক্ষ": 100_000,
    "মিলিয়ন": 1_000_000, "কোটি": 10_000_000,
}  # fmt: skip
WORDS = {
    word: value
    for value, words in {
        0: "zero শূন্য", 1: "one এক", 2: "two দুই দু", 3: "three তিন", 4: "four চার",
        5: "five পাঁচ", 6: "six ছয়", 7: "seven সাত", 8: "eight আট", 9: "nine নয়", 10: "ten দশ",
        11: "eleven এগারো", 12: "twelve বারো", 13: "thirteen তেরো", 14: "fourteen চৌদ্দ",
        15: "fifteen পনেরো পনের", 16: "sixteen ষোলো", 17: "seventeen সতেরো",
        18: "eighteen আঠারো", 19: "nineteen উনিশ", 20: "twenty বিশ কুড়ি", 25: "পঁচিশ",
        30: "thirty ত্রিশ", 35: "পঁয়ত্রিশ", 40: "forty চল্লিশ", 45: "পঁয়তাল্লিশ",
        50: "fifty পঞ্চাশ", 60: "sixty ষাট", 70: "seventy সত্তর", 75: "পঁচাত্তর",
        80: "eighty আশি", 90: "ninety নব্বই",    }.items()
    for word in words.split()
}  # fmt: skip
# This file and the searched text both use the NFC form.
# Bangla counting words are often written together with these endings.
ENDINGS = ("টাকা", "টির", "টার", "টি", "টা", "জন", "ের", "র", "ে", "তে")
PARTS = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+(?:[\u0980-\u09ff]+)*", re.UNICODE)

ENGLISH_NEGATIVE = re.compile(
    r"\b(?:not|no|never|none|nothing|nobody|cannot|without)\b|n['\u2019]t\b", re.IGNORECASE
)
BANGLA_NEGATIVE = {
    unicodedata.normalize("NFC", word)
    for word in ("না", "নয়", "নেই", "নাই", "নি", "নাহ", "নও", "নন", "নহে", "ছাড়া", "বিনা")
}
# "হয়নি" and "করেনি" are negative, but these words only look like it.
BANGLA_VERB_NOT = re.compile(unicodedata.normalize("NFC", "(?:য়|ে|ি|ই)নি$"))
NOT_NEGATIVE = {"তিনি", "চিনি", "কিনি", "মিনি", "জিনি"}
NOT_NINE = re.compile(unicodedata.normalize("NFC", r"(?<!\S)নয়(?=\s*(?:[।.,;!?]|$))"))
BANGLA_WORD = re.compile(r"[\u0980-\u09ff]+")


def _number(part: str) -> Fraction | None:
    if part[0].isdigit():
        return Fraction(part.replace(",", "").rstrip(".")) if part.count(".") <= 1 else None
    for ending in ("", *ENDINGS):
        word = part.removesuffix(ending)
        if part.endswith(ending) and word in WORDS:
            if word == "এক" and ending:
                return None  # "একটি" means "a"
            return Fraction(WORDS[word])
        # Hundreds are one word: "পাঁচশো".
        for hundred in ("শত", "শো", "শ"):
            if word.endswith(hundred) and word.removesuffix(hundred) in WORDS:
                return Fraction(WORDS[word.removesuffix(hundred)] * 100)
    return None


def _scale(part: str) -> int | None:
    if part in SCALES:
        return SCALES[part]
    for ending in ENDINGS:
        if part.endswith(ending) and part.removesuffix(ending) in SCALES:
            return SCALES[part.removesuffix(ending)]
    return None


def numbers(text: str) -> set[Fraction]:
    """Every number, whether written in digits or words: "৫ লাখ" is 500,000."""
    normal = unicodedata.normalize("NFC", text).translate(BANGLA_DIGITS).lower()
    found: set[Fraction] = set()
    total, current = Fraction(0), Fraction(0)
    active = False
    end = 0

    def finish() -> None:
        nonlocal total, current, active
        if active:
            found.add(total + current)
        total, current, active = Fraction(0), Fraction(0), False

    # "a thousand" has a number, "a website" does not.
    normal = re.sub(r"\ban? (?=(?:hundred|thousand|million|billion|lakh|crore)\b)", "one ", normal)
    # At the end of a sentence "নয়" means "not", elsewhere it is usually nine.
    normal = NOT_NINE.sub("", normal)
    previous_digits = False
    for match in PARTS.finditer(normal):
        part = match.group()
        between = normal[end : match.start()].strip()
        end = match.end()
        if between not in ("", "-"):
            finish()
        value, scale = _number(part), _scale(part)
        if value is not None:
            digits = part[0].isdigit()
            # "two thousand five" continues a number; "5 6" and "five six" are separate.
            continues = (
                active
                and not digits
                and not previous_digits
                and (
                    current == 0
                    or (current >= 20 and value < 10)
                    or (current >= 100 and value < 100)
                )
            )
            if active and not continues and not (digits and current == 0):
                finish()
            current += value
            active, previous_digits = True, digits
        elif scale is not None and active:
            if scale == 100:
                current *= 100
            else:
                total += current * scale
                current = Fraction(0)
            previous_digits = False
        elif part != "and" or not active:
            finish()
    finish()
    return found


def negative(text: str) -> bool:
    """Whether the text says "not" in either language."""
    if ENGLISH_NEGATIVE.search(text):
        return True
    return any(
        word in BANGLA_NEGATIVE or (word not in NOT_NEGATIVE and BANGLA_VERB_NOT.search(word))
        for word in BANGLA_WORD.findall(unicodedata.normalize("NFC", text))
    )


def missing_numbers(text: str, *sources: str) -> set[Fraction]:
    """Numbers in `text` that none of the sources contain."""
    known = set[Fraction]().union(*(numbers(source) for source in sources))
    return numbers(text) - known
