"""Small stand-ins, so that tests need no models."""

import json
from pathlib import Path
from typing import Any

import numpy as np

from meetsync.api.messages import Hardware
from meetsync.models.catalog import ModelFile, ModelPackage
from meetsync.models.downloads import COMPLETE, ModelLibrary, fingerprint
from meetsync.speech.detector import Audio
from meetsync.speech.recognizer import Language, Recognized
from meetsync.storage.database import open_database
from meetsync.voice.english import Sound

HARDWARE = Hardware(
    system="macOS",
    chip="Apple M4",
    memory_gb=16,
    accelerator="metal",
    gpu_name="Apple M4",
    gpu_memory_gb=None,
    driver_version=None,
    profile="standard",
)
PACKAGE = ModelPackage(
    id="everything",
    title="Everything",
    licence="MIT",
    source="https://example.com",
    features=["notes", "better_english", "translation"],
    accelerators=["metal"],
    systems=["darwin", "win32", "linux"],
    files=[ModelFile(name="model.bin", url="http://127.0.0.1:9/", size=5, sha256="0" * 64)],
)


class LoudIsSpeech:
    def probability(self, window: Audio) -> float:
        return 1.0 if np.abs(window).max() > 0.1 else 0.0

    def reset(self) -> None:
        pass


class SameSentence:
    def recognize(
        self, audio: Audio, language: Language | None, last: Language | None = None
    ) -> Recognized | None:
        return Recognized("The website will cost a thousand dollars.", "en", 0.9)


class SmallWriter:
    """Answers each step of the notes with one fact."""

    def answer(
        self,
        instructions: str,
        text: str,
        schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
        timeout: float = 600,
    ) -> str:
        if schema is None:
            return "It will cost 1000 dollars."
        if instructions.startswith("You take notes"):
            fact = {
                "kind": "action",
                "text": "Send the offer.",
                "owner": "You",
                "deadline": None,
                "lines": [1],
            }
            return json.dumps({"facts": [fact]})
        return json.dumps({"title": "Website", "facts": ["Send the offer."], "important": [1]})

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass


class Beep:
    def say(self, text: str) -> Sound:
        return Sound(24_000, np.full(240, 0.5, dtype=np.float32))


class ByPitch:
    """Two voices: loud and quiet."""

    def print(self, audio: Audio) -> Any:
        loud = float(np.abs(audio).max()) > 0.6
        return np.array([loud, not loud], dtype=np.float32)


class FakeModels:
    def recognizer(self) -> SameSentence:
        return SameSentence()

    def text_model(self, context: int) -> SmallWriter:
        return SmallWriter()

    def detector(self) -> LoudIsSpeech:
        return LoudIsSpeech()

    def voice_printer(self) -> "ByPitch":
        return ByPitch()

    def english_voice(self, name: str) -> Beep:
        return Beep()

    def bangla_voice(self) -> Beep:
        return Beep()


def installed_library(folder: Path) -> ModelLibrary:
    target = folder / "models" / PACKAGE.id
    target.mkdir(parents=True, exist_ok=True)
    (target / "model.bin").write_bytes(b"12345")
    (target / COMPLETE).write_text(fingerprint(PACKAGE))
    return ModelLibrary(folder / "models")


def database(folder: Path) -> Any:
    return open_database(folder / "meetsync.sqlite")
