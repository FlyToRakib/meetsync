import socket
import struct
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from helpers import HARDWARE, PACKAGE, FakeModels, database, installed_library

from meetsync.api.app import create_app
from meetsync.models.downloads import ModelLibrary
from meetsync.service import Service
from meetsync.storage.store import Store

HEADERS = {"authorization": "Bearer " + "t" * 32}


def open_client(folder: Path, library: ModelLibrary | None = None) -> TestClient:
    service = Service(
        database(folder), library or installed_library(folder), HARDWARE, FakeModels(), [PACKAGE]
    )
    app = create_app("t" * 32, frozenset({"app://meetsync"}), service)
    return TestClient(app, headers=HEADERS)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with open_client(tmp_path) as client:
        yield client


def wait_until(check: Callable[[], Any]) -> Any:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if value := check():
            return value
        time.sleep(0.02)
    raise AssertionError("did not happen in time")


def speak(session: dict[str, Any], seconds: int = 2) -> socket.socket:
    """Send speech and silence the way the audio helper does."""
    helper = socket.create_connection(("127.0.0.1", session["audio_port"]))
    helper.sendall(session["audio_token"].encode() + b"\n")
    for frame in range(seconds * 50 + 100):
        level = 16_000 if frame < seconds * 50 else 0
        samples = np.full(320, level, dtype="<i2").tobytes()
        helper.sendall(struct.pack("<BQH", 1, frame * 20, 320) + samples)
    return helper


def test_records_a_meeting_and_writes_notes(client: TestClient) -> None:
    session = client.post("/v1/session", json={"notes": True, "notes_language": "en"}).json()
    meeting_id = session["meeting"]["id"]
    assert client.post("/v1/session", json={}).json() == {"code": "session_running"}
    with speak(session):
        wait_until(lambda: client.get(f"/v1/meetings/{meeting_id}").json()["segments"])
    assert client.get("/v1/session").json()["meeting"]["id"] == meeting_id
    assert client.delete(f"/v1/meetings/{meeting_id}").json() == {"code": "session_running"}
    client.post("/v1/session/stop")
    assert client.get("/v1/session").json() is None

    def finished() -> Any:
        detail = client.get(f"/v1/meetings/{meeting_id}").json()
        return detail if detail["meeting"]["notes_state"] == "ready" else None

    detail = wait_until(finished)
    assert detail["english_notes"]["items"][0]["evidence"] == [detail["segments"][0]["id"]]
    assert client.get("/v1/actions").json()[0]["english"] == "Send the offer."
    assert client.get("/v1/search", params={"words": "website"}).json()[0]["meeting"]["id"] == 1
    text = client.get(f"/v1/meetings/{meeting_id}/export", params={"language": "en"}).text
    assert "- [ ] Send the offer." in text
    assert "**Client**" in text


def test_a_restarted_helper_continues_the_clock(client: TestClient) -> None:
    session = client.post("/v1/session", json={"notes": False}).json()
    speak(session).close()
    time.sleep(0.3)
    with speak(session):
        segments = wait_until(
            lambda: len(found := client.get("/v1/meetings/1").json()["segments"]) == 2 and found
        )
    assert segments[1]["start_ms"] > segments[0]["start_ms"]


def test_recovers_a_cut_off_meeting(tmp_path: Path) -> None:
    store = Store(database(tmp_path))
    meeting = store.create_meeting("en")
    words = "The complete website will cost $1,000 in all."
    store.add_segment(meeting.id, "meeting", 0, 900, "en", words, 0.9)
    with open_client(tmp_path) as client:
        wait_until(lambda: store.meeting(meeting.id).notes_state == "ready")
        resumed = client.post("/v1/session", json={"resume": meeting.id}).json()
        assert resumed["meeting"]["id"] == meeting.id
        assert resumed["meeting"]["ended_at"] is None


def test_explains_what_is_missing(tmp_path: Path) -> None:
    with open_client(tmp_path, ModelLibrary(tmp_path / "empty")) as client:
        feature = client.get("/v1/status").json()["features"][0]
        assert feature == {
            "feature": "notes",
            "installed": False,
            "download_size": 5,
            "available": True,
        }
        response = client.post("/v1/session", json={})
        assert (response.status_code, response.json()) == (409, {"code": "models_missing"})
        assert client.get("/v1/meetings/99").json() == {"code": "not_found"}


def test_dictionary_and_edits(client: TestClient) -> None:
    client.post("/v1/dictionary", json={"term": " WooCommerce "})
    assert client.get("/v1/dictionary").json() == ["WooCommerce"]
    client.post("/v1/dictionary/delete", json={"term": "WooCommerce"})
    assert client.get("/v1/dictionary").json() == []
    edited: dict[str, Any] = {"title": "", "summary": "", "items": [], "incomplete": False}
    assert client.put("/v1/meetings/1/notes/en", json=edited).status_code == 404


def test_only_the_app_may_call_from_a_page(client: TestClient) -> None:
    ask = {"access-control-request-method": "POST", "origin": "app://meetsync"}
    allowed = client.options("/v1/session", headers=ask)
    assert allowed.headers["access-control-allow-origin"] == "app://meetsync"
    refused = client.options("/v1/session", headers={**ask, "origin": "https://example.com"})
    assert "access-control-allow-origin" not in refused.headers
