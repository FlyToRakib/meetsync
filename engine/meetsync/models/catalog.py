"""Which files each feature needs, pinned to exact versions."""

import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from meetsync.api.messages import Feature, Hardware

CATALOG = Path(__file__).with_name("catalog.json")


class ModelFile(BaseModel):
    # Path inside the model's folder.
    name: str
    url: str
    size: int
    sha256: str


class Archive(BaseModel):
    """A program that is unpacked after it is checked."""

    kind: Literal["tar.gz", "zip"]


class ModelPackage(BaseModel):
    id: str
    title: str
    licence: str
    source: str
    features: list[Feature]
    accelerators: list[Literal["metal", "cuda", "cpu"]]
    systems: list[Literal["darwin", "win32", "linux"]]
    files: list[ModelFile]
    archive: Archive | None = None

    @property
    def size(self) -> int:
        return sum(file.size for file in self.files)


def load() -> list[ModelPackage]:
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    return [ModelPackage(**package) for package in data]


def needed(
    packages: list[ModelPackage], features: list[Feature], hardware: Hardware
) -> list[ModelPackage]:
    return [
        package
        for package in packages
        if set(package.features) & set(features)
        and hardware.accelerator in package.accelerators
        and sys.platform in package.systems
    ]
