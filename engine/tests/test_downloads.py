import hashlib
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

from meetsync.models import downloads
from meetsync.models.catalog import ModelFile, ModelPackage
from meetsync.models.downloads import DownloadError, ModelLibrary

CONTENT = bytes(range(256)) * 4000


class Unreliable(BaseHTTPRequestHandler):
    """Closes each connection early, and can send wrong bytes first."""

    limit: ClassVar[int] = 400_000
    damaged: ClassVar[int] = 0
    requests: ClassVar[list[int]] = []

    def do_GET(self) -> None:
        start = int((self.headers["range"] or "bytes=0-")[6:-1])
        Unreliable.requests.append(start)
        body = CONTENT[start:]
        if Unreliable.damaged:
            Unreliable.damaged -= 1
            body = bytes(len(body))
        self.send_response(206)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body[: self.limit])

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


@pytest.fixture
def package(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModelPackage]:
    Unreliable.limit, Unreliable.damaged, Unreliable.requests = 400_000, 0, []
    monkeypatch.setattr(downloads, "ATTEMPTS_WITHOUT_PROGRESS", 2)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Unreliable)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield ModelPackage(
        id="test",
        title="Test",
        licence="MIT",
        source="https://example.com",
        features=["notes"],
        accelerators=["cpu"],
        systems=["linux"],
        files=[
            ModelFile(
                name="folder/model.bin",
                url=f"http://127.0.0.1:{server.server_port}/model.bin",
                size=len(CONTENT),
                sha256=hashlib.sha256(CONTENT).hexdigest(),
            )
        ],
    )
    server.shutdown()
    server.server_close()


def test_resumes_after_lost_connections(tmp_path: Path, package: ModelPackage) -> None:
    library = ModelLibrary(tmp_path)
    seen: list[int] = []
    library.install([package], lambda done, total: seen.append(done))
    assert library.installed(package)
    assert (library.path("test") / "folder" / "model.bin").read_bytes() == CONTENT
    assert Unreliable.requests == [0, 400_000, 800_000]
    assert seen[-1] == len(CONTENT)
    library.install([package], lambda done, total: None)
    assert len(Unreliable.requests) == 3


def test_downloads_a_damaged_file_again(tmp_path: Path, package: ModelPackage) -> None:
    Unreliable.limit, Unreliable.damaged = len(CONTENT), 1
    library = ModelLibrary(tmp_path)
    library.install([package], lambda done, total: None)
    assert (library.path("test") / "folder" / "model.bin").read_bytes() == CONTENT


def test_nothing_is_installed_without_a_connection(tmp_path: Path, package: ModelPackage) -> None:
    Unreliable.limit = 0
    library = ModelLibrary(tmp_path)
    with pytest.raises(DownloadError, match="download_failed"):
        library.install([package], lambda done, total: None)
    assert not library.installed(package)


def test_notices_a_changed_file(tmp_path: Path, package: ModelPackage) -> None:
    library = ModelLibrary(tmp_path)
    library.install([package], lambda done, total: None)
    (library.path("test") / "folder" / "model.bin").write_bytes(b"short")
    assert not library.installed(package)


def test_checks_free_space_first(tmp_path: Path, package: ModelPackage) -> None:
    package.files[0].size = 10**18
    with pytest.raises(DownloadError, match="disk_full"):
        ModelLibrary(tmp_path).install([package], lambda done, total: None)
    assert Unreliable.requests == []
