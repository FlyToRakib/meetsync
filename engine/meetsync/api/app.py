"""Local API. Every request needs the token created for this launch."""

import asyncio
import secrets
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from meetsync import __version__
from meetsync.api.events import EventBus, Subscription
from meetsync.api.messages import EngineReady, EngineStatus, Hardware, Hello

HELLO_TIMEOUT_SECONDS = 5
CLOSE_UNAUTHORIZED = 4401
CLOSE_TOO_SLOW = 4408


def token_matches(given: str, expected: str) -> bool:
    return secrets.compare_digest(given.encode(), expected.encode())


def create_app(token: str, allowed_origins: frozenset[str], hardware: Hardware) -> FastAPI:
    bus = EventBus()
    status = EngineStatus(version=__version__, hardware=hardware)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        bus.publish(EngineReady(status=status))
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.bus = bus

    async def require_token(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        given = request.headers.get("authorization", "").removeprefix("Bearer ")
        if not token_matches(given, token):
            return JSONResponse({"code": "unauthorized"}, status_code=401)
        return await call_next(request)

    app.middleware("http")(require_token)

    async def get_status() -> EngineStatus:
        return status

    app.get("/v1/status")(get_status)

    async def events(socket: WebSocket) -> None:
        if socket.headers.get("origin") not in allowed_origins:
            await socket.close(CLOSE_UNAUTHORIZED)
            return
        await socket.accept()
        try:
            text = await asyncio.wait_for(socket.receive_text(), HELLO_TIMEOUT_SECONDS)
            hello = Hello.model_validate_json(text)
        except (TimeoutError, ValidationError):
            await socket.close(CLOSE_UNAUTHORIZED)
            return
        except WebSocketDisconnect:
            return
        if not token_matches(hello.token, token):
            await socket.close(CLOSE_UNAUTHORIZED)
            return

        subscription = bus.subscribe()
        try:
            await stream(socket, bus, subscription, hello.last_seq)
        except WebSocketDisconnect:
            pass
        finally:
            bus.unsubscribe(subscription)

    app.websocket("/v1/events")(events)
    return app


async def stream(
    socket: WebSocket, bus: EventBus, subscription: Subscription, last_seq: int
) -> None:
    sent = last_seq
    for event in bus.since(last_seq):
        await socket.send_text(event.model_dump_json())
        sent = event.seq

    # Reading is the only way to notice that the client has left.
    disconnected = asyncio.create_task(wait_for_disconnect(socket))
    overflowed = asyncio.create_task(subscription.overflowed.wait())
    try:
        while True:
            item = asyncio.create_task(subscription.queue.get())
            done, _ = await asyncio.wait(
                {item, disconnected, overflowed}, return_when=asyncio.FIRST_COMPLETED
            )
            if item not in done:
                item.cancel()
            if disconnected in done:
                return
            if overflowed in done:
                await socket.close(CLOSE_TOO_SLOW)
                return
            event = item.result()
            if event.seq > sent:
                await socket.send_text(event.model_dump_json())
                sent = event.seq
    finally:
        disconnected.cancel()
        overflowed.cancel()


async def wait_for_disconnect(socket: WebSocket) -> None:
    while (await socket.receive())["type"] != "websocket.disconnect":
        pass
