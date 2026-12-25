"""Receive sound from the audio helper."""

import asyncio
import contextlib
import logging
import secrets
import struct
from collections.abc import Callable

import numpy as np

from meetsync.api.messages import Channel
from meetsync.speech.detector import Audio

log = logging.getLogger(__name__)

HEADER = struct.Struct("<BQH")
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
        self._idle = asyncio.Event()
        self._idle.set()

    async def start(self) -> int:
        self._server = await asyncio.start_server(self._receive, "127.0.0.1", 0)
        return self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        if self._server:
            self._server.close()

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
            self._idle.set()
            writer.close()
