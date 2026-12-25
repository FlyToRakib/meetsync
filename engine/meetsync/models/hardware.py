"""Find the computer's hardware and suggest a profile."""

import platform
import shutil
import subprocess
from dataclasses import dataclass

import psutil

from meetsync.api.messages import Accelerator, Hardware, Profile

COMMAND_TIMEOUT_SECONDS = 5
# Cards report slightly less than their advertised size.
LIGHT_BELOW_GB = 7.5
HIGH_FROM_NVIDIA_GB = 15.5
HIGH_FROM_APPLE_GB = 23.5


@dataclass(frozen=True)
class NvidiaGpu:
    name: str
    memory_gb: float
    driver: str


def run(command: list[str]) -> str | None:
    """Return the command's output, or None if it is missing or fails."""
    path = shutil.which(command[0])
    if path is None:
        return None
    try:
        result = subprocess.run(  # noqa: S603 - fixed commands only
            [path, *command[1:]],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip()


def parse_nvidia(output: str) -> NvidiaGpu | None:
    """Return the card with the most memory from nvidia-smi's CSV output."""
    cards: list[NvidiaGpu] = []
    for line in output.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 3:
            continue
        try:
            cards.append(NvidiaGpu(parts[0], round(float(parts[1]) / 1024, 1), parts[2]))
        except ValueError:
            continue
    return max(cards, key=lambda card: card.memory_gb, default=None)


def choose_profile(
    accelerator: Accelerator, memory_gb: float, gpu_memory_gb: float | None
) -> Profile:
    if accelerator == "cpu":
        return "light"
    if accelerator == "metal":
        available, high = memory_gb, HIGH_FROM_APPLE_GB
    else:
        available, high = gpu_memory_gb or 0, HIGH_FROM_NVIDIA_GB
    if available < LIGHT_BELOW_GB:
        return "light"
    return "high" if available >= high else "standard"


def detect() -> Hardware:
    system = platform.system()
    memory_gb = round(psutil.virtual_memory().total / 1024**3, 1)
    chip = platform.processor() or platform.machine()
    gpu: NvidiaGpu | None = None
    accelerator: Accelerator = "cpu"
    name: str | None = None

    if system == "Darwin":
        chip = run(["sysctl", "-n", "machdep.cpu.brand_string"]) or chip
        if platform.machine() == "arm64":
            accelerator, name = "metal", chip
    else:
        query = "--query-gpu=name,memory.total,driver_version"
        output = run(["nvidia-smi", query, "--format=csv,noheader,nounits"])
        gpu = parse_nvidia(output) if output else None
        if gpu:
            accelerator, name = "cuda", gpu.name

    gpu_memory = gpu.memory_gb if gpu else None
    return Hardware(
        system={"Darwin": "macOS"}.get(system, system),
        chip=chip,
        memory_gb=memory_gb,
        accelerator=accelerator,
        gpu_name=name,
        gpu_memory_gb=gpu_memory,
        driver_version=gpu.driver if gpu else None,
        profile=choose_profile(accelerator, memory_gb, gpu_memory),
    )
