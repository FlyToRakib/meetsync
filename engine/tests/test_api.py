from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from meetsync.api.app import create_app
from meetsync.api.messages import Event, Hardware

TOKEN = "t" * 32
ORIGIN = {"origin": "app://meetsync"}
HARDWARE = Hardware(
    system="macOS",
    chip="Apple M4",
    memory_gb=16,
    accelerator="metal",
    gpu_name="Apple M4",
    gpu_memory_gb=None,
    driver_version=None,
    profile="standard",
)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(TOKEN, frozenset(ORIGIN.values()), HARDWARE)) as client:
        yield client


def test_status_needs_the_token(client: TestClient) -> None:
    assert client.get("/v1/status").status_code == 401
    assert client.get("/v1/status", headers={"authorization": "Bearer no"}).status_code == 401
    response = client.get("/v1/status", headers={"authorization": f"Bearer {TOKEN}"})
    assert response.json()["hardware"]["chip"] == "Apple M4"


def test_sends_ready_event(client: TestClient) -> None:
    with client.websocket_connect("/v1/events", headers=ORIGIN) as socket:
        socket.send_json({"type": "hello", "token": TOKEN})
        event = Event.model_validate_json(socket.receive_text())
    assert event.seq == 1
    assert event.body.type == "engine_ready"


@pytest.mark.parametrize(
    "hello", ['{"type":"hello","token":"wrong"}', "not json", '{"type":"other"}']
)
def test_rejects_a_bad_hello(client: TestClient, hello: str) -> None:
    with client.websocket_connect("/v1/events", headers=ORIGIN) as socket:
        socket.send_text(hello)
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_text()
    assert closed.value.code == 4401


def test_rejects_other_websites(client: TestClient) -> None:
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/v1/events", headers={"origin": "https://example.com"}),
    ):
        pass
