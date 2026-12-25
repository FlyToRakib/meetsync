"""Better English and translation, checked before anyone hears them."""

import re
from dataclasses import dataclass
from typing import Literal

from meetsync.api.messages import Speech
from meetsync.language.text_model import TextModel, TextModelError
from meetsync.language.values import numbers

TIMEOUT_SECONDS = 20
MAX_TOKENS = 300

CORRECT = """You help a person whose English is not perfect in a live business call. Say \
their message in correct, natural, polite spoken English.
- Keep exactly the same meaning, and the same person (I stays I, you stays you).
- Keep every number, price, date, name, yes, no and "not". Keep uncertainty such as "maybe".
- Fix grammar, wrong words and obvious speech recognition mistakes only.
- If the message is already correct, repeat it unchanged.
- Never answer the message, never add anything, never explain.
Reply with the message only."""

TO_ENGLISH = """You interpret for a person in a live business call. Translate their Bangla \
message into correct, natural, polite spoken English.
- Keep exactly the same meaning, and the same person (I stays I, you stays you).
- Keep every number, price, date, name, yes, no and "not". Write numbers with digits.
- Never answer the message, never add anything, never explain.
Reply with the English message only."""

TO_BANGLA = """You interpret for a person in a live business call. Translate the English \
message into natural, everyday spoken Bangla, using "আপনি".
- Keep exactly the same meaning. Keep every number, price, date, yes, no and "not".
- Keep people's names, company names and product names in English letters.
- Never answer the message, never add anything, never explain.
Reply with the Bangla message only."""

NEGATIVE = re.compile(
    r"\b(?:not|no|never|none|nothing|cannot|without)\b|n't\b|n’t\b", re.IGNORECASE
)
BANGLA_LETTER = re.compile(r"[\u0980-\u09ff]")


@dataclass(frozen=True)
class Interpreted:
    text: str
    # False when a number or the meaning may have changed. The user must decide.
    safe: bool


def problem(source: str, language: Speech, result: str, target: Speech) -> str | None:
    """What may be wrong with the result, or None."""
    if not result.strip():
        return "It was empty."
    if target == "en" and BANGLA_LETTER.search(result):
        return "It must be only English."
    if target == "bn" and not BANGLA_LETTER.search(result):
        return "It must be Bangla."
    if numbers(source) - {1} != numbers(result) - {1}:
        return "The numbers must be exactly the same as in the message."
    if language == target == "en" and bool(NEGATIVE.search(source)) != bool(
        NEGATIVE.search(result)
    ):
        return 'Keep "yes", "no" and "not" as they were.'
    if len(result) > 2.5 * len(source) + 40:
        return "It must not add anything."
    return None


class Interpreter:
    def __init__(self, model: TextModel, terms: list[str]) -> None:
        self._model = model
        self._terms = terms

    def interpret(
        self, text: str, language: Speech, target: Literal["bn", "en"], recent: list[str]
    ) -> Interpreted:
        instructions = TO_BANGLA if target == "bn" else CORRECT if language == "en" else TO_ENGLISH
        if self._terms:
            instructions += f"\nCorrect spelling of names and terms: {', '.join(self._terms)}."
        if recent:
            said = "\n".join(recent)
            instructions += f"\n\nWhat was said just before, only to help you understand:\n{said}"
        wrong: str | None = None
        result = ""
        for _ in range(2):
            hint = f"\n\nYour last attempt was wrong. {wrong}" if wrong else ""
            try:
                result = self._model.answer(
                    instructions + hint, text, None, MAX_TOKENS, TIMEOUT_SECONDS
                ).strip('"“” \n')
            except TextModelError:
                continue
            wrong = problem(text, language, result, target)
            if wrong is None:
                return Interpreted(result, True)
        # Correct meaning matters more than correct grammar: fall back to the user's own words.
        if language == target:
            return Interpreted(text, True)
        return Interpreted(result, False)
