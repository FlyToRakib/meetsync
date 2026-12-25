"""Download model files: resumable, checked, and never half-installed."""

import hashlib
import logging
import shutil
import tarfile
import threading
import time
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path

from meetsync.models.catalog import ModelFile, ModelPackage

log = logging.getLogger(__name__)

CHUNK = 1024 * 256
# A connection can stay open without sending anything, so waiting is limited.
STALL_SECONDS = 20
ATTEMPTS_WITHOUT_PROGRESS = 8
SPARE_BYTES = 2 * 1024**3
COMPLETE = ".complete"

Progress = Callable[[int, int], None]


class DownloadError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Cancelled(Exception):
    """The user stopped the download."""


class ModelLibrary:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._cancel = threading.Event()

    def path(self, package_id: str) -> Path:
        return self.folder / package_id

    def installed(self, package: ModelPackage) -> bool:
        """Complete, and for the exact version that this app expects."""
        marker = self.path(package.id) / COMPLETE
        if not marker.exists() or marker.read_text(encoding="utf-8") != fingerprint(package):
            return False
        if package.archive:
            return True
        return all(
            file_size(self.path(package.id) / file.name) == file.size for file in package.files
        )

    def cancel(self) -> None:
        self._cancel.set()

    def install(self, packages: list[ModelPackage], progress: Progress) -> None:
        self._cancel.clear()
        missing = [package for package in packages if not self.installed(package)]
        total = sum(package.size for package in missing)
        present = sum(
            min(file_size(self._partial(package, file)), file.size)
            for package in missing
            for file in package.files
        )
        self.folder.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.folder).free < total - present + SPARE_BYTES:
            raise DownloadError("disk_full")

        finished = 0
        for package in missing:
            for file in package.files:
                before = finished
                self._download(
                    file, self._partial(package, file), lambda n, b=before: progress(b + n, total)
                )
                finished += file.size
            self._activate(package)
        progress(total, total)

    def remove(self, package: ModelPackage) -> None:
        shutil.rmtree(self.path(package.id), ignore_errors=True)

    def _partial(self, package: ModelPackage, file: ModelFile) -> Path:
        return self.folder / ".partial" / package.id / file.name

    def _download(self, file: ModelFile, target: Path, progress: Callable[[int], None]) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        failures = 0
        while True:
            start = file_size(target)
            if start >= file.size:
                if start == file.size and sha256(target) == file.sha256:
                    progress(file.size)
                    return
                # Damaged: start this file again.
                target.unlink()
                failures += 1
            else:
                try:
                    self._fetch(file, target, start, progress)
                except OSError as error:
                    log.warning("Download interrupted: %s", type(error).__name__)
                    if error.errno == 28:
                        raise DownloadError("disk_full") from error
                failures = 0 if file_size(target) > start else failures + 1
            if failures >= ATTEMPTS_WITHOUT_PROGRESS:
                raise DownloadError("download_failed")
            if failures and self._cancel.wait(min(2**failures, 30)):
                raise Cancelled

    def _fetch(
        self, file: ModelFile, target: Path, start: int, progress: Callable[[int], None]
    ) -> None:
        request = urllib.request.Request(file.url, headers={"range": f"bytes={start}-"})  # noqa: S310
        with urllib.request.urlopen(request, timeout=STALL_SECONDS) as response:  # noqa: S310
            # A server that ignores the range sends the file from the beginning.
            resumed = response.status == 206
            received = start if resumed else 0
            shown = 0.0
            with target.open("ab" if resumed else "wb") as out:
                while chunk := response.read1(CHUNK):
                    if self._cancel.is_set():
                        raise Cancelled
                    out.write(chunk)
                    received += len(chunk)
                    if time.monotonic() - shown > 0.25:
                        shown = time.monotonic()
                        progress(received)

    def _activate(self, package: ModelPackage) -> None:
        partial = self.folder / ".partial" / package.id
        if package.archive:
            unpacked = self.folder / ".partial" / f"{package.id}.unpacked"
            shutil.rmtree(unpacked, ignore_errors=True)
            unpacked.mkdir(parents=True)
            for file in package.files:
                if package.archive.kind == "zip":
                    with zipfile.ZipFile(partial / file.name) as archive:
                        archive.extractall(unpacked)  # noqa: S202 - checked by SHA-256
                else:
                    with tarfile.open(partial / file.name) as archive:
                        archive.extractall(unpacked, filter="data")
            shutil.rmtree(partial)
            partial = unpacked
        (partial / COMPLETE).write_text(fingerprint(package), encoding="utf-8")
        target = self.path(package.id)
        shutil.rmtree(target, ignore_errors=True)
        partial.replace(target)


def fingerprint(package: ModelPackage) -> str:
    return hashlib.sha256("".join(file.sha256 for file in package.files).encode()).hexdigest()


def file_size(path: Path) -> int:
    return path.stat().st_size if path.exists() else 0


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()
