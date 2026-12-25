"""Receive sound from the audio helper."""

import asyncio
import contextlib
import logging
import secrets
import struct
from collections.abc import Callable
from typing import Literal

import numpy as np

from meetsync.api.messages import Channel
from meetsync.speech.detector import Audio
from meetsync.voice.english import Sound

log = logging.getLogger(__name__)

HEADER = struct.Struct("<BQH")
VOICE_HEADER = struct.Struct("<BII")
Target = Literal["client", "user"]
TARGETS: dict[Target, int] = {"client": 0, "user": 1}
CHANNELS: dict[int, Channel] = {0: "microphone", 1: "meeting"}
TOKEN_TIMEOUT_SECONDS = 5
DRAIN_TIMEOUT_SECONDS = 2

OnAudio = Callable[[Channel, int, Audio], None]


class AudioServer:
    def __init__(
        self, token: str, on_audio: OnAudio, on_connect: Callable[[], None] = lambda: None
    ) -> None:
        self._token = token.encode()
        self._on_audio = on_audio
        self._on_connect = on_connect
        self._server: asyncio.Server | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._idle = asyncio.Event()
        self._idle.set()

    async def start(self) -> int:
        self._server = await asyncio.start_server(self._receive, "127.0.0.1", 0)
        return self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        if self._server:
            self._server.close()

    async def play(self, target: Target, sound: Sound) -> bool:
        """Send a voice to the helper. False if it is not connected."""
        writer = self._writer
        if writer is None or writer.is_closing():
            return False
        samples = (np.clip(sound.audio, -1, 1) * 32767).astype("<i2")
        writer.write(VOICE_HEADER.pack(TARGETS[target], sound.rate, len(samples)))
        writer.write(samples.tobytes())
        try:
            await writer.drain()
        except ConnectionError:
            return False
        return True

    async def drained(self) -> None:
        """Wait briefly for sound that is already on its way."""
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._idle.wait(), DRAIN_TIMEOUT_SECONDS)

    async def _receive(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            line = await asyncio.wait_for(reader.readline(), TOKEN_TIMEOUT_SECONDS)
            if not secrets.compare_digest(line.strip(), self._token):
                return
            self._idle.clear()
            self._writer = writer
            self._on_connect()
            while True:
                channel, start_ms, count = HEADER.unpack(await reader.readexactly(HEADER.size))
                data = await reader.readexactly(count * 2)
                audio = np.frombuffer(data, dtype="<i2").astype(np.float32) / np.float32(32768)
                self._on_audio(CHANNELS[channel], start_ms, audio)
        except (TimeoutError, asyncio.IncompleteReadError, ConnectionError, ValueError):
            pass
        except KeyError:
            log.error("Unknown audio channel")
        finally:
            if self._writer is writer:
                self._writer = None
                self._idle.set()
            writer.close()
