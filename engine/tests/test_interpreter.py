from typing import Any

from meetsync.language.interpreter import Interpreter, problem
from meetsync.language.text_model import TextModelError


class Answers:
    def __init__(self, *answers: str | Exception) -> None:
        self.answers = list(answers)
        self.instructions: list[str] = []

    def answer(
        self,
        instructions: str,
        text: str,
        schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
        timeout: float = 600,
    ) -> str:
        self.instructions.append(instructions)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def test_corrects_english() -> None:
    model = Answers('"The project will cost $1,000."')
    found = Interpreter(model, ["WooCommerce"]).interpret(
        "The project it will costs one thousand dollar", "en", "en", ["Other person: How much?"]
    )
    assert (found.text, found.safe) == ("The project will cost $1,000.", True)
    assert "WooCommerce" in model.instructions[0]
    assert "How much?" in model.instructions[0]


def test_a_changed_number_never_reaches_the_client() -> None:
    model = Answers("It costs $100.", "It costs $10,000.")
    found = Interpreter(model, []).interpret("It cost 1000 dollar", "en", "en", [])
    # The user's own words are used instead.
    assert (found.text, found.safe) == ("It cost 1000 dollar", True)
    assert "numbers" in model.instructions[1]


def test_an_unsure_translation_needs_the_user() -> None:
    model = Answers("It costs $100.", TextModelError())
    found = Interpreter(model, []).interpret("এক হাজার ডলার লাগবে", "bn", "en", [])
    assert found.safe is False


def test_finds_problems() -> None:
    assert problem("I can not do it", "en", "I can do it.", "en")
    assert problem("আমি পারব", "bn", "আমি পারব", "en")
    assert problem("Hi", "en", "Hello! " * 20, "en")
    assert problem("I can't", "en", "I cannot.", "en") is None
