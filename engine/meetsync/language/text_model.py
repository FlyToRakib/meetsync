"""Run the local language model."""

import json
import logging
import os
import secrets
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

log = logging.getLogger(__name__)

START_TIMEOUT_SECONDS = 180


class TextModelError(Exception):
    """The language model could not start or answer."""


class TextModelStopped(Exception):
    """The model was stopped on purpose, so the work must not be marked as failed."""


class TextModel(Protocol):
    def answer(
        self,
        instructions: str,
        text: str,
        schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
        timeout: float = 600,
    ) -> str: ...


class LlamaServer:
    """llama.cpp's server, started when needed and stopped to free its memory."""

    def __init__(
        self, program: Path, model: Path, context: int = 16_384, extra: Sequence[str] = ()
    ) -> None:
        self._command = [
            str(program), "--model", str(model), "--ctx-size", str(context),
            "--host", "127.0.0.1", "--n-gpu-layers", "999", "--parallel", "1", "--threads", "4",
            "--jinja", "--reasoning-budget", "0", "--no-webui", *extra,
        ]  # fmt: skip
        self._process: subprocess.Popen[bytes] | None = None
        self._lock = threading.Lock()
        self._stopped = False
        self._url = ""
        self._key = ""

    def start(self) -> None:
        with self._lock:
            if self._stopped:
                raise TextModelStopped
            if self._process and self._process.poll() is None:
                return
            with socket.create_server(("127.0.0.1", 0)) as free:
                port = free.getsockname()[1]
            self._url, self._key = f"http://127.0.0.1:{port}", secrets.token_hex(32)
            self._process = subprocess.Popen(  # noqa: S603 - our own program
                [*self._command, "--port", str(port)],
                env={**os.environ, "LLAMA_API_KEY": self._key},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            deadline = time.monotonic() + START_TIMEOUT_SECONDS
            while time.monotonic() < deadline:
                if self._stopped:
                    self._process.kill()
                    raise TextModelStopped
                if self._process.poll() is not None:
                    raise TextModelError(f"stopped with code {self._process.returncode}")
                try:
                    self._request("/health", None, 2)
                    return
                except (OSError, urllib.error.URLError):
                    time.sleep(0.2)
            self._process.kill()
            raise TextModelError("did not start in time")

    def stop(self) -> None:
        """Final: a new job creates a new server."""
        # Set before taking the lock, which `start` holds while the model loads.
        self._stopped = True
        with self._lock:
            if self._process and self._process.poll() is None:
                self._process.terminate()
                try:
                    self._process.wait(10)
                except subprocess.TimeoutExpired:
                    self._process.kill()
            self._process = None

    def answer(
        self,
        instructions: str,
        text: str,
        schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
        timeout: float = 600,
    ) -> str:
        self.start()
        body: dict[str, Any] = {
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": text},
            ],
            "temperature": 0,
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if schema:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": True, "schema": schema},
            }
        try:
            choice = self._request("/v1/chat/completions", body, timeout)["choices"][0]
        except (OSError, urllib.error.URLError, KeyError, ValueError) as error:
            if self._stopped:
                raise TextModelStopped from error
            raise TextModelError(str(error)) from error
        if choice["finish_reason"] == "length":
            raise TextModelError("the answer was too long")
        return choice["message"]["content"].strip()

    def _request(self, path: str, body: dict[str, Any] | None, timeout: float) -> Any:
        request = urllib.request.Request(  # noqa: S310 - always our own local address
            self._url + path,
            data=json.dumps(body).encode() if body else None,
            headers={"content-type": "application/json", "authorization": f"Bearer {self._key}"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return json.load(response)
