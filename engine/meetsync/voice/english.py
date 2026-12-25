"""The English voice: Kokoro."""

import json
import re
from importlib import import_module
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from meetsync.speech.detector import Audio
from meetsync.voice.numbers import say_english
from meetsync.voice.pronounce import Pronouncer

RATE = 24_000
# Leaves the processor cool and free for the meeting app.
THREADS = 4
# The model accepts 510 sounds at once.
LONGEST = 480
SYMBOLS = {"&": " and ", "@": " at ", "+": " plus ", "/": " ", "-": " ", "–": ", ", "’": "'"}


class Sound(NamedTuple):
    rate: int
    audio: Audio


def readable(text: str) -> str:
    """Only letters and marks that change how a sentence sounds."""
    text = re.sub(r"(?<=\w)\.(?=[A-Za-z]{2,})", " dot ", text)
    text = say_english(text)
    for symbol, words in SYMBOLS.items():
        text = text.replace(symbol, words)
    return " ".join(text.split())


def split_sounds(sounds: str) -> list[str]:
    """Cut a very long sentence at a pause."""
    parts: list[str] = []
    while len(sounds) > LONGEST:
        cut = max(sounds.rfind(mark, 0, LONGEST) for mark in ".!?,;:")
        cut = cut + 1 if cut > 0 else max(sounds.rfind(" ", 0, LONGEST), 1)
        parts.append(sounds[:cut])
        sounds = sounds[cut:].strip()
    return [*parts, sounds] if sounds else parts


def open_voice(path: Path) -> Any:
    runtime: Any = import_module("onnxruntime")
    options = runtime.SessionOptions()
    options.intra_op_num_threads = THREADS
    # Waiting threads would otherwise keep the processor busy.
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return runtime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


class EnglishVoice:
    def __init__(self, folder: Path, network: Path, name: str) -> None:
        self._session = open_voice(folder / "model.onnx")
        tokenizer = json.loads((folder / "tokenizer.json").read_text(encoding="utf-8"))
        self._ids: dict[str, int] = tokenizer["model"]["vocab"]
        self._style = np.fromfile(folder / f"{name}.bin", dtype=np.float32).reshape(-1, 1, 256)
        self._pronouncer = Pronouncer(folder / "lexicon.txt", network)

    def say(self, text: str) -> Sound:
        sounds = self._pronouncer.sentence(readable(text))
        pieces = [self._speak(part) for part in split_sounds(sounds)]
        audio = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
        return Sound(RATE, audio)

    def _speak(self, sounds: str) -> Audio:
        ids = [self._ids[sound] for sound in sounds if sound in self._ids]
        if not ids:
            return np.zeros(0, dtype=np.float32)
        style = self._style[min(len(ids), len(self._style) - 1)]
        inputs = {
            "input_ids": np.array([[0, *ids, 0]], dtype=np.int64),
            "style": style,
            "speed": np.array([1.0], dtype=np.float32),
        }
        return np.asarray(self._session.run(None, inputs)[0], dtype=np.float32).reshape(-1)
