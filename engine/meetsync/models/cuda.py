"""Let Windows find the NVIDIA libraries that are installed with the engine."""

import os
import sys
from pathlib import Path


def add_cuda_libraries() -> None:
    if sys.platform != "win32":
        return
    folders = [
        str(folder)
        for root in sys.path
        for folder in Path(root, "nvidia").glob("*/bin")
        if folder.is_dir()
    ]
    os.environ["PATH"] = os.pathsep.join([*folders, os.environ["PATH"]])
