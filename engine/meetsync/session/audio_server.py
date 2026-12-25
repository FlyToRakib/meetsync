"""Receive sound from the audio helper."""

import asyncio
import logging
import secrets
import struct
from collections.abc import Callable

import numpy as np

from meetsync.speech.detector import Audio
from meetsync.storage.store import Channel

log = logging.getLogger(__name__)

HEADER = struct.Struct("<BQH")
CHANNELS: dict[int, Channel] = {0: "microphone", 1: "meeting"}
TOKEN_TIMEOUT_SECONDS = 5

OnAudio = Callable[[Channel, int, Audio], None]


class AudioServer:
    def __init__(self, token: str, on_audio: OnAudio) -> None:
        self._token = token.encode()
        self._on_audio = on_audio
        self._server: asyncio.Server | None = None

    async def start(self) -> int:
        self._server = await asyncio.start_server(self._receive, "127.0.0.1", 0)
        return self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        if self._server:
            self._server.close()

    async def _receive(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            line = await asyncio.wait_for(reader.readline(), TOKEN_TIMEOUT_SECONDS)
            if not secrets.compare_digest(line.strip(), self._token):
                return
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
            writer.close()
