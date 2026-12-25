"""Find how English words sound: a word list first, then a small network for new names."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

# The network's own symbols, in its own order.
LETTERS = ["<pad>", "<unk>", "</s>", *"abcdefghijklmnopqrstuvwxyz"]
SOUNDS = [
    "<pad>",
    "<unk>",
    "<s>",
    "</s>",
    "AA0",
    "AA1",
    "AA2",
    "AE0",
    "AE1",
    "AE2",
    "AH0",
    "AH1",
    "AH2",
    "AO0",
    "AO1",
    "AO2",
    "AW0",
    "AW1",
    "AW2",
    "AY0",
    "AY1",
    "AY2",
    "B",
    "CH",
    "D",
    "DH",
    "EH0",
    "EH1",
    "EH2",
    "ER0",
    "ER1",
    "ER2",
    "EY0",
    "EY1",
    "EY2",
    "F",
    "G",
    "HH",
    "IH0",
    "IH1",
    "IH2",
    "IY0",
    "IY1",
    "IY2",
    "JH",
    "K",
    "L",
    "M",
    "N",
    "NG",
    "OW0",
    "OW1",
    "OW2",
    "OY0",
    "OY1",
    "OY2",
    "P",
    "R",
    "S",
    "SH",
    "T",
    "TH",
    "UH0",
    "UH1",
    "UH2",
    "UW",
    "UW0",
    "UW1",
    "UW2",
    "V",
    "W",
    "Y",
    "Z",
    "ZH",
]
END = SOUNDS.index("</s>")
LONGEST_WORD = 20
VOICED = {
    "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "W", "AY": "I", "B": "b", "CH": "ʧ",
    "D": "d", "DH": "ð", "EH": "ɛ", "ER": "ɜɹ", "EY": "A", "F": "f", "G": "ɡ", "HH": "h",
    "IH": "ɪ", "IY": "i", "JH": "ʤ", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ", "OW": "O",
    "OY": "Y", "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ", "T": "t", "TH": "θ", "UH": "ʊ", "UW": "u",
    "V": "v", "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ",
}  # fmt: skip
STRESS = {"0": "", "1": "ˈ", "2": "ˌ"}
VOWELS = "ɑæʌɔWIɛɜAɪiOYʊuəɐ"


class NewWords:
    """The network from g2p_en by Kyubyong Park and Jongseok Park (Apache-2.0)."""

    def __init__(self, path: Path) -> None:
        with np.load(path) as saved:
            self._weights: dict[str, Any] = {name: saved[name] for name in saved.files}

    def _step(self, side: str, value: Any, state: Any) -> Any:
        w = self._weights
        new = value @ w[f"{side}_w_ih"].T + w[f"{side}_b_ih"]
        old = state @ w[f"{side}_w_hh"].T + w[f"{side}_b_hh"]
        size = len(state)
        gates = 1 / (1 + np.exp(-(new[: 2 * size] + old[: 2 * size])))
        reset, update = gates[:size], gates[size:]
        return (1 - update) * np.tanh(new[2 * size :] + reset * old[2 * size :]) + update * state

    def sounds(self, word: str) -> list[str]:
        state: Any = np.zeros(self._weights["enc_w_hh"].shape[1], dtype=np.float32)
        for letter in [*word, "</s>"]:
            index = LETTERS.index(letter) if letter in LETTERS else 1
            state = self._step("enc", self._weights["enc_emb"][index], state)
        found: list[str] = []
        last = SOUNDS.index("<s>")
        for _ in range(LONGEST_WORD):
            state = self._step("dec", self._weights["dec_emb"][last], state)
            last = int((state @ self._weights["fc_w"].T + self._weights["fc_b"]).argmax())
            if last == END:
                break
            found.append(SOUNDS[last])
        return found


def to_ipa(sounds: list[str]) -> str:
    text = ""
    for sound in sounds:
        name, stress = sound.rstrip("012"), sound[-1] if sound[-1].isdigit() else ""
        voiced = VOICED.get(name, "")
        if stress == "0":
            voiced = {"ʌ": "ə", "ɜɹ": "əɹ"}.get(voiced, voiced)
        text += STRESS.get(stress, "") + voiced
    return text


class Pronouncer:
    def __init__(self, words: Path, network: Path) -> None:
        self._known: dict[str, str] = {}
        with words.open(encoding="utf-8") as lines:
            for line in lines:
                word, _, sounds = line.rstrip("\n").partition(" ")
                self._known.setdefault(word, sounds.replace(" ", ""))
        self._new = NewWords(network)

    @lru_cache(maxsize=4096)  # noqa: B019 - one pronouncer lives as long as the engine
    def word(self, word: str) -> str:
        lower = word.lower()
        # Short capitals are read as letters: "API".
        if word.isupper() and 1 < len(word) <= 5 and lower not in ("ok", "nasa"):
            return "".join(self._known[letter] for letter in lower if letter in self._known)
        if found := self._known.get(lower):
            return found
        if lower.endswith("'s") and len(lower) > 2:
            return self.word(word[:-2]) + "z"
        # "WooCommerce" is two words joined together.
        joined = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z']+", word)
        if len(joined) > 1:
            return "".join(self.word(part) for part in joined)
        return to_ipa(self._new.sounds(re.sub(r"[^a-z]", "", lower)))

    def sentence(self, text: str) -> str:
        parts = re.findall(r"[A-Za-z][A-Za-z']*|[.,!?;:—]", text)
        spoken = [part if not part[0].isalpha() else self.word(part) for part in parts]
        result = ""
        for index, (part, sound) in enumerate(zip(parts, spoken, strict=True)):
            following = spoken[index + 1].lstrip("ˈˌ")[:1] if index + 1 < len(spoken) else ""
            before_vowel = bool(following) and following in VOWELS
            weak = {
                "the": "ði" if before_vowel else "ðə",
                "a": "ɐ",
                "an": "ɐn",
                "to": "tʊ" if before_vowel else "tə",
            }.get(part.lower())
            gap = " " if result and part[0].isalpha() else ""
            result += gap + (weak or sound)
        return result
