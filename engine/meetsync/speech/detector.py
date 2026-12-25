"""Silero voice detection: how likely is it that this sound is speech?"""

from importlib import import_module
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

RATE = 16_000
WINDOW = 512
CONTEXT = 64
# The library has no type information.
onnxruntime: Any = import_module("onnxruntime")

MODEL = Path(__file__).with_name("silero_vad.onnx")

Audio = NDArray[np.float32]


class Detector(Protocol):
    def probability(self, window: Audio) -> float: ...

    def reset(self) -> None: ...


class SileroDetector:
    """Keeps memory between windows, so each channel needs its own detector."""

    def __init__(self) -> None:
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        self._session = onnxruntime.InferenceSession(
            str(MODEL), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self.reset()

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros(CONTEXT, dtype=np.float32)

    def probability(self, window: Audio) -> float:
        sound = np.concatenate([self._context, window])[np.newaxis, :]
        output, self._state = self._session.run(
            None, {"input": sound, "state": self._state, "sr": np.array(RATE, dtype=np.int64)}
        )
        self._context = window[-CONTEXT:]
        return float(output[0][0])
