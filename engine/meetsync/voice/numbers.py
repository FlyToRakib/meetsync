"""Write numbers as words, so that a voice can say them."""

import re

ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
TENS = ["zero", "ten", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
IRREGULAR = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth",
             "nine": "ninth", "twelve": "twelfth"}  # fmt: skip
MONEY = {"$": ("dollar", "dollars"), "€": ("euro", "euros"), "£": ("pound", "pounds"),
         "৳": ("taka", "taka")}  # fmt: skip

BANGLA = [
    "শূন্য",
    "এক",
    "দুই",
    "তিন",
    "চার",
    "পাঁচ",
    "ছয়",
    "সাত",
    "আট",
    "নয়",
    "দশ",
    "এগারো",
    "বারো",
    "তেরো",
    "চৌদ্দ",
    "পনেরো",
    "ষোলো",
    "সতেরো",
    "আঠারো",
    "উনিশ",
    "বিশ",
    "একুশ",
    "বাইশ",
    "তেইশ",
    "চব্বিশ",
    "পঁচিশ",
    "ছাব্বিশ",
    "সাতাশ",
    "আটাশ",
    "ঊনত্রিশ",
    "ত্রিশ",
    "একত্রিশ",
    "বত্রিশ",
    "তেত্রিশ",
    "চৌত্রিশ",
    "পঁয়ত্রিশ",
    "ছত্রিশ",
    "সাঁইত্রিশ",
    "আটত্রিশ",
    "ঊনচল্লিশ",
    "চল্লিশ",
    "একচল্লিশ",
    "বিয়াল্লিশ",
    "তেতাল্লিশ",
    "চুয়াল্লিশ",
    "পঁয়তাল্লিশ",
    "ছেচল্লিশ",
    "সাতচল্লিশ",
    "আটচল্লিশ",
    "ঊনপঞ্চাশ",
    "পঞ্চাশ",
    "একান্ন",
    "বাহান্ন",
    "তিপ্পান্ন",
    "চুয়ান্ন",
    "পঞ্চান্ন",
    "ছাপ্পান্ন",
    "সাতান্ন",
    "আটান্ন",
    "ঊনষাট",
    "ষাট",
    "একষট্টি",
    "বাষট্টি",
    "তেষট্টি",
    "চৌষট্টি",
    "পঁয়ষট্টি",
    "ছেষট্টি",
    "সাতষট্টি",
    "আটষট্টি",
    "ঊনসত্তর",
    "সত্তর",
    "একাত্তর",
    "বাহাত্তর",
    "তিয়াত্তর",
    "চুয়াত্তর",
    "পঁচাত্তর",
    "ছিয়াত্তর",
    "সাতাত্তর",
    "আটাত্তর",
    "ঊনআশি",
    "আশি",
    "একাশি",
    "বিরাশি",
    "তিরাশি",
    "চুরাশি",
    "পঁচাশি",
    "ছিয়াশি",
    "সাতাশি",
    "আটাশি",
    "ঊননব্বই",
    "নব্বই",
    "একানব্বই",
    "বিরানব্বই",
    "তিরানব্বই",
    "চুরানব্বই",
    "পঁচানব্বই",
    "ছিয়ানব্বই",
    "সাতানব্বই",
    "আটানব্বই",
    "নিরানব্বই",
]
BANGLA_MONEY = {"$": "ডলার", "€": "ইউরো", "£": "পাউন্ড", "৳": "টাকা"}
BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def english(number: int) -> str:
    if number < 20:
        return ONES[number]
    if number < 100:
        rest = number % 10
        return TENS[number // 10] + (f" {ONES[rest]}" if rest else "")
    for size, name in (
        (10**9, "billion"),
        (10**6, "million"),
        (1000, "thousand"),
        (100, "hundred"),
    ):
        if number >= size:
            rest = number % size
            joint = " and " if rest and rest < 100 else " "
            return f"{english(number // size)} {name}" + (joint + english(rest) if rest else "")
    raise AssertionError


def english_ordinal(number: int) -> str:
    first, _, last = english(number).rpartition(" ")
    if last in IRREGULAR:
        last = IRREGULAR[last]
    else:
        last = last[:-1] + "ieth" if last.endswith("y") else last + "th"
    return f"{first} {last}".strip()


def english_year(year: int) -> str:
    if 2000 <= year < 2010:
        return english(year)
    first, second = divmod(year, 100)
    if second == 0:
        return f"{english(first)} hundred"
    return f"{english(first)} {'oh ' if second < 10 else ''}{english(second)}"


def bangla(number: int) -> str:
    if number < 100:
        return BANGLA[number]
    for size, name in ((10**7, "কোটি"), (10**5, "লাখ"), (1000, "হাজার")):
        if number >= size:
            rest = number % size
            return f"{bangla(number // size)} {name}" + (f" {bangla(rest)}" if rest else "")
    rest = number % 100
    return f"{BANGLA[number // 100]}শো" + (f" {BANGLA[rest]}" if rest else "")


def _decimal(text: str, bangla_words: bool) -> str:
    whole, _, part = text.replace(",", "").partition(".")
    say = bangla if bangla_words else english
    # Phone numbers and other long codes are read digit by digit.
    if len(whole) > 12 or (len(whole) > 1 and whole.startswith("0")):
        spoken = " ".join(say(int(digit)) for digit in whole)
    else:
        spoken = say(int(whole))
    if part:
        point = "দশমিক" if bangla_words else "point"
        spoken += f" {point} " + " ".join(say(int(digit)) for digit in part)
    return spoken


NUMBER = r"\d+(?:,\d+)*(?:\.\d+)?"
SCALE = r"(?:\s*(hundred|thousand|million|billion|k|m)\b)?"


def say_english(text: str) -> str:
    def money(match: re.Match[str]) -> str:
        one, many = MONEY[match[1]]
        amount, scale = match[2], (match[3] or "").lower()
        scale = {"k": "thousand", "m": "million"}.get(scale, scale)
        whole, _, cents = amount.replace(",", "").partition(".")
        if len(cents) == 2 and not scale:
            spoken = f"{english(int(whole))} {one if whole == '1' else many}"
            return spoken + (f" and {english(int(cents))} cents" if int(cents) else "")
        spoken = " ".join(filter(None, [_decimal(amount, False), scale]))
        return f"{spoken} {one if spoken == 'one' else many}"

    def clock(match: re.Match[str]) -> str:
        hour, minute = int(match[1]), int(match[2])
        if minute == 0:
            return english(hour) if match[3] else f"{english(hour)} o'clock"
        return f"{english(hour)} {'oh ' if minute < 10 else ''}{english(minute)}"

    text = re.sub(rf"([$€£৳])\s?({NUMBER}){SCALE}", money, text, flags=re.IGNORECASE)
    text = re.sub(r"\b(\d{1,2}):(\d{2})\b(?=(\s*[ap]\.?m\b)?)", clock, text, flags=re.IGNORECASE)
    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", lambda match: english_ordinal(int(match[1])), text)
    months = "January|February|March|April|May|June|July|August|September|October|November|December"
    text = re.sub(
        rf"\b({months}) (\d{{1,2}})\b(?!:)",
        lambda match: f"{match[1]} {english_ordinal(int(match[2]))}",
        text,
    )
    # A year, unless it counts something.
    text = re.sub(
        r"(?<![\d,.])(19\d\d|20\d\d)(?![\d,%]|\.\d| (?:dollars|euros|pounds|taka|users)\b)",
        lambda match: english_year(int(match[1])),
        text,
    )
    text = re.sub(rf"({NUMBER})\s?%", lambda match: _decimal(match[1], False) + " percent", text)
    return re.sub(NUMBER, lambda match: f" {_decimal(match[0], False)} ", text)


def say_bangla(text: str) -> str:
    text = text.translate(BANGLA_DIGITS)
    text = re.sub(
        rf"([$€£৳])\s?({NUMBER})(?: (?:{'|'.join(BANGLA_MONEY.values())}))?",
        lambda match: f"{_decimal(match[2], True)} {BANGLA_MONEY[match[1]]}",
        text,
    )
    text = re.sub(
        r"\b(\d{1,2}):(\d{2})\b",
        lambda match: (
            bangla(int(match[1])) + ("টা" if match[2] == "00" else f"টা {bangla(int(match[2]))}")
        ),
        text,
    )
    text = re.sub(rf"({NUMBER})\s?%", lambda match: _decimal(match[1], True) + " শতাংশ", text)
    # Endings such as "৪টায়" stay attached to the number.
    return re.sub(NUMBER, lambda match: _decimal(match[0], True), text)
