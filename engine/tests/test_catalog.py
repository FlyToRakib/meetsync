import pytest
from helpers import HARDWARE

from meetsync.api.messages import Accelerator
from meetsync.models import catalog


@pytest.mark.parametrize(
    ("system", "accelerator"), [("darwin", "metal"), ("win32", "cuda"), ("win32", "cpu")]
)
def test_every_supported_computer_has_what_notes_need(
    monkeypatch: pytest.MonkeyPatch, system: str, accelerator: Accelerator
) -> None:
    monkeypatch.setattr("sys.platform", system)
    hardware = HARDWARE.model_copy(update={"accelerator": accelerator})
    packages = catalog.needed(catalog.load(), ["notes"], hardware)
    names = [package.id for package in packages]
    assert len(names) == len(set(names))
    english = "recognition-en-cuda" if accelerator == "cuda" else "recognition-en"
    assert {english, "recognition-bn", "writer", "llama"} <= set(names)


def test_files_are_pinned() -> None:
    for package in catalog.load():
        for file in package.files:
            assert file.url.startswith("https://")
            assert "/main/" not in file.url
            assert len(file.sha256) == 64
