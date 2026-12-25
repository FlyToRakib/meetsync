"""The Bangla voice."""

import re
import unicodedata
from importlib import import_module
from pathlib import Path
from typing import Any

import numpy as np

from meetsync.speech.detector import Audio
from meetsync.voice.english import Sound
from meetsync.voice.numbers import say_bangla
from meetsync.voice.pronounce import Pronouncer

RATE = 22_050
# Variation of tone, speed, variation of length.
SCALES = [0.667, 1.0, 0.8]
JOINED_LETTERS = {
    "\u09a1\u09bc": "\u09dc",
    "\u09a2\u09bc": "\u09dd",
    "\u09af\u09bc": "\u09df",
}
JOINER = "\u09cd"
# English sounds in Bangla letters, so that names inside a Bangla sentence can be read.
CONSONANTS = {
    "b": "ব", "ʧ": "চ", "d": "ড", "ð": "দ", "f": "ফ", "ɡ": "গ", "h": "হ", "ʤ": "জ", "k": "ক",
    "l": "ল", "m": "ম", "n": "ন", "ŋ": "ং", "p": "প", "ɹ": "র", "s": "স", "ʃ": "শ", "t": "ট",
    "θ": "থ", "v": "ভ", "w": "ওয়", "j": "ইয়", "z": "জ", "ʒ": "জ", "ɾ": "ট", "T": "ট",
}  # fmt: skip
VOWELS = {
    "ɑ": ("আ", "া"), "æ": ("অ্যা", "্যা"), "ʌ": ("আ", "া"), "ɔ": ("অ", ""), "W": ("আউ", "াউ"),
    "I": ("আই", "াই"), "ɛ": ("এ", "ে"), "ɜ": ("আ", "া"), "A": ("এই", "েই"), "ɪ": ("ই", "ি"),
    "i": ("ই", "ি"), "O": ("ও", "ো"), "Y": ("অয়", "য়"), "ʊ": ("উ", "ু"), "u": ("উ", "ু"),
    "ə": ("আ", "া"), "ɐ": ("আ", "া"), "ᵊ": ("", ""), "ᵻ": ("ই", "ি"),
}  # fmt: skip


def in_bangla_letters(sounds: str) -> str:
    text = ""
    after_consonant = False
    for sound in sounds:
        if sound in CONSONANTS:
            # "st" is one joined letter.
            if after_consonant and text.endswith(CONSONANTS["s"]):
                text += JOINER
            text += CONSONANTS[sound]
            after_consonant = sound != "ŋ"
        elif sound in VOWELS:
            text += VOWELS[sound][1 if after_consonant else 0]
            after_consonant = False
    return text


class BanglaVoice:
    def __init__(self, folder: Path, pronouncer: Pronouncer) -> None:
        runtime: Any = import_module("onnxruntime")
        self._session: Any = runtime.InferenceSession(
            str(folder / "model.onnx"), providers=["CPUExecutionProvider"]
        )
        self._pronouncer = pronouncer
        self._ids: dict[str, int] = {}
        for line in (folder / "tokens.txt").read_text(encoding="utf-8").splitlines():
            symbol, _, number = line.rpartition(" ")
            self._ids[symbol] = int(number)

    def readable(self, text: str) -> str:
        text = say_bangla(unicodedata.normalize("NFC", text))
        text = re.sub(
            r"[A-Za-z][A-Za-z']*",
            lambda match: in_bangla_letters(self._pronouncer.word(match[0])),
            text,
        )
        # The model was trained with one code for each of these letters.
        for two, one in JOINED_LETTERS.items():
            text = text.replace(two, one)
        text = " ".join(text.split())
        return text if text.endswith(("।", "?", "!")) else f"{text}।"

    def say(self, text: str) -> Sound:
        ids = [self._ids[letter] for letter in self.readable(text) if letter in self._ids]
        blank = self._ids["<BLNK>"]
        spaced = [blank]
        for number in ids:
            spaced += [number, blank]
        inputs = {
            "input": np.array([spaced], dtype=np.int64),
            "input_lengths": np.array([len(spaced)], dtype=np.int64),
            "scales": np.array(SCALES, dtype=np.float32),
        }
        audio: Audio = np.asarray(self._session.run(None, inputs)[0], dtype=np.float32).reshape(-1)
        return Sound(RATE, audio)
