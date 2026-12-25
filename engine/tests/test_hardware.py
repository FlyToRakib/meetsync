import pytest

from meetsync.api.messages import Accelerator, Profile
from meetsync.models.hardware import choose_profile, detect, parse_nvidia


@pytest.mark.parametrize(
    ("accelerator", "memory", "gpu", "expected"),
    [
        ("metal", 16, None, "standard"),
        ("metal", 24, None, "high"),
        ("cuda", 32, 10, "standard"),
        ("cuda", 32, 12, "standard"),
        ("cuda", 32, 24, "high"),
        ("cuda", 32, 4, "light"),
        ("cpu", 64, None, "light"),
    ],
)
def test_profile(
    accelerator: Accelerator, memory: float, gpu: float | None, expected: Profile
) -> None:
    assert choose_profile(accelerator, memory, gpu) == expected


def test_uses_the_largest_nvidia_card() -> None:
    gpu = parse_nvidia("NVIDIA T400, 2048, 580.10\nNVIDIA GeForce RTX 3080, 10240, 580.10")
    assert gpu is not None
    assert gpu.name == "NVIDIA GeForce RTX 3080"
    assert gpu.memory_gb == 10


@pytest.mark.parametrize("output", ["", "No devices were found", "GPU, [N/A], 580.10"])
def test_unusable_nvidia_output(output: str) -> None:
    assert parse_nvidia(output) is None


def test_detects_this_computer() -> None:
    assert detect().memory_gb > 0
