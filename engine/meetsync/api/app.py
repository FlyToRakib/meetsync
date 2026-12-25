"""Local API. Every request needs the token created for this launch."""

import asyncio
import secrets
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import ValidationError

from meetsync.api.events import EventBus, Subscription
from meetsync.api.messages import (
    ActionDone,
    ActionItem,
    EngineStatus,
    Feature,
    Hello,
    Meeting,
    MeetingDetail,
    Notes,
    Pause,
    Person,
    Rename,
    RequestNotes,
    RunningSession,
    SearchResult,
    Send,
    Session,
    SetMode,
    Speech,
    StartSession,
    Term,
)
from meetsync.notes.export import to_markdown
from meetsync.service import Service, ServiceError

HELLO_TIMEOUT_SECONDS = 5
CLOSE_UNAUTHORIZED = 4401
CLOSE_TOO_SLOW = 4408


def token_matches(given: str, expected: str) -> bool:
    return secrets.compare_digest(given.encode(), expected.encode())


def create_app(token: str, allowed_origins: frozenset[str], service: Service) -> FastAPI:
    bus = service.bus

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        await service.start()
        yield
        await service.stop()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    async def require_token(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        given = request.headers.get("authorization", "").removeprefix("Bearer ")
        if not token_matches(given, token):
            return JSONResponse({"code": "unauthorized"}, status_code=401)
        return await call_next(request)

    app.middleware("http")(require_token)

    # Added last, so that it also answers the browser's permission check, which has no token.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(allowed_origins),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["authorization", "content-type"],
    )

    async def explain(_: Request, error: Exception) -> Response:
        code = error.code if isinstance(error, ServiceError) else "failed"
        return JSONResponse({"code": code}, status_code=409)

    async def not_found(_: Request, __: Exception) -> Response:
        return JSONResponse({"code": "not_found"}, status_code=404)

    app.add_exception_handler(ServiceError, explain)
    app.add_exception_handler(KeyError, not_found)
    app.include_router(create_routes(service))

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


def create_routes(service: Service) -> APIRouter:
    routes = APIRouter(prefix="/v1")
    store = service.store

    @routes.get("/status")
    async def status() -> EngineStatus:
        return service.status()

    @routes.post("/features/{feature}/install", status_code=202)
    async def install(feature: Feature) -> None:
        service.install(feature)

    @routes.post("/install/cancel", status_code=202)
    async def cancel_install() -> None:
        service.cancel_install()

    @routes.get("/session")
    async def running() -> RunningSession | None:
        return service.running()

    @routes.post("/session")
    async def start(options: StartSession) -> Session:
        return await service.start_session(options)

    @routes.post("/session/pause")
    async def pause(options: Pause) -> None:
        service.pause_session(options.paused)

    @routes.post("/session/mode")
    async def set_mode(options: SetMode) -> None:
        service.set_mode(options.mode)

    @routes.post("/session/sentences/{segment_id}")
    async def decide(segment_id: int, decision: Send) -> None:
        await service.decide(segment_id, decision.text)

    @routes.post("/session/stop")
    async def stop() -> Meeting:
        return await service.stop_session()

    @routes.get("/meetings")
    async def meetings() -> list[Meeting]:
        return store.meetings()

    @routes.get("/meetings/{meeting_id}")
    async def detail(meeting_id: int) -> MeetingDetail:
        return service.detail(meeting_id)

    @routes.patch("/meetings/{meeting_id}")
    async def rename(meeting_id: int, change: Rename) -> Meeting:
        return service.rename(meeting_id, change.title)

    @routes.put("/meetings/{meeting_id}/speakers")
    async def name_speaker(meeting_id: int, speaker: Person) -> Meeting:
        return service.name_speaker(meeting_id, speaker)

    @routes.delete("/meetings/{meeting_id}")
    async def delete(meeting_id: int) -> None:
        service.delete(meeting_id)

    @routes.post("/meetings/{meeting_id}/notes")
    async def request_notes(meeting_id: int, request: RequestNotes) -> Meeting:
        return service.request_notes(meeting_id, request.language)

    @routes.put("/meetings/{meeting_id}/notes/{language}")
    async def edit_notes(meeting_id: int, language: Speech, notes: Notes) -> None:
        service.edit_notes(meeting_id, language, notes)

    @routes.get("/meetings/{meeting_id}/export")
    async def export(meeting_id: int, language: Speech) -> PlainTextResponse:
        return PlainTextResponse(to_markdown(service.detail(meeting_id), language))

    @routes.get("/search")
    async def search(words: str) -> list[SearchResult]:
        return store.search(words)

    @routes.get("/actions")
    async def actions() -> list[ActionItem]:
        return store.action_items()

    @routes.patch("/actions/{item_id}")
    async def set_done(item_id: int, change: ActionDone) -> None:
        store.set_action_done(item_id, change.done)

    @routes.get("/dictionary")
    async def dictionary() -> list[str]:
        return store.dictionary()

    @routes.post("/dictionary")
    async def add_term(term: Term) -> None:
        store.add_term(term.term.strip())

    @routes.post("/dictionary/delete")
    async def delete_term(term: Term) -> None:
        store.delete_term(term.term)

    # FastAPI keeps the functions; this tells the type checker that they are used.
    _ = (
        (status, install, cancel_install, running, start, set_mode, decide, pause, stop),
        (meetings, detail, rename, delete, request_notes, edit_notes, export),
        (search, actions, set_done, dictionary, add_term, delete_term),
    )
    return routes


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
