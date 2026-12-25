"""Tell the other people in a meeting apart by their voices."""

from importlib import import_module
from pathlib import Path
from typing import Any, Protocol, cast

import numpy as np
from numpy.typing import NDArray

from meetsync.speech.detector import RATE, Audio

Print = NDArray[np.float32]

# A shorter sentence says too little about a voice.
LEAST_SECONDS = 1.5
MOST_SECONDS = 8
# Measured on 15 people: the same voice scores 0.54 or more in 95% of 2.5-second pairs, and
# different voices score 0.37 or less in 99%.
SAME_VOICE = 0.4
MOST_SPEAKERS = 8


class VoicePrinter(Protocol):
    def print(self, audio: Audio) -> Print: ...


class CamPlus:
    """Turns a voice into numbers that are similar for the same person."""

    def __init__(self, path: Path) -> None:
        runtime: Any = import_module("onnxruntime")
        options = runtime.SessionOptions()
        options.intra_op_num_threads = 2
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self._session: Any = runtime.InferenceSession(
            str(path), options, providers=["CPUExecutionProvider"]
        )

    def print(self, audio: Audio) -> Print:
        name = self._session.get_inputs()[0].name
        result = cast(Print, self._session.run(None, {name: features(audio)[None]})[0][0])
        return result / np.linalg.norm(result)


def features(audio: Audio) -> NDArray[np.float32]:
    """The loudness of 80 pitches every 10 ms, as the model was trained with."""
    library: Any = import_module("kaldi_native_fbank")
    options = library.FbankOptions()
    options.frame_opts.samp_freq = RATE
    options.frame_opts.dither = 0
    options.frame_opts.window_type = "hamming"
    options.mel_opts.num_bins = 80
    fbank = library.OnlineFbank(options)
    fbank.accept_waveform(RATE, (audio * 32768).tolist())
    fbank.input_finished()
    frames = np.stack([fbank.get_frame(index) for index in range(fbank.num_frames_ready)])
    return (frames - frames.mean(axis=0)).astype(np.float32)


class Speakers:
    """Numbers the voices of one meeting: 1, 2, 3. Voices are only kept in memory."""

    def __init__(self, printer: VoicePrinter, first: int = 1) -> None:
        self._printer = printer
        self._first = first
        self._voices: list[Print] = []

    def number(self, audio: Audio) -> int | None:
        """Who is speaking, or None if there is too little to tell."""
        if len(audio) < LEAST_SECONDS * RATE:
            return None
        found = self._printer.print(audio[: MOST_SECONDS * RATE])
        likeness = [float(found @ voice / np.linalg.norm(voice)) for voice in self._voices]
        best = int(np.argmax(likeness)) if likeness else -1
        if likeness and (likeness[best] >= SAME_VOICE or len(self._voices) == MOST_SPEAKERS):
            self._voices[best] = self._voices[best] + found
        else:
            self._voices.append(found)
            best = len(self._voices) - 1
        return self._first + best
