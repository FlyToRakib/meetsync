"""Everything the engine does, independent of how the app asks for it."""

import asyncio
import logging
import secrets
import sys
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import Engine

from meetsync import __version__
from meetsync.api.events import EventBus
from meetsync.api.messages import (
    Channel,
    DownloadProgress,
    EngineReady,
    EngineStatus,
    Feature,
    FeatureStatus,
    Hardware,
    Meeting,
    MeetingChanged,
    MeetingDetail,
    Notes,
    NotesLanguage,
    NotesProgress,
    NotesState,
    RunningSession,
    Segment,
    SegmentAdded,
    Session,
    SessionBehind,
    Speech,
    StartSession,
    StatusChanged,
)
from meetsync.language.text_model import LlamaServer, TextModel
from meetsync.models import catalog
from meetsync.models.catalog import ModelPackage
from meetsync.models.cuda import add_cuda_libraries
from meetsync.models.downloads import Cancelled, DownloadError, ModelLibrary
from meetsync.notes.writer import NotEnoughSpeech, Step, write_notes
from meetsync.session.audio_server import AudioServer
from meetsync.session.live import LiveMeeting
from meetsync.speech.detector import Audio, Detector, SileroDetector
from meetsync.speech.recognizer import Recognizer, TwoLanguages
from meetsync.storage.store import Store

log = logging.getLogger(__name__)

FEATURES: tuple[Feature, ...] = ("notes",)


class ServiceError(Exception):
    """Something the app must explain to the user."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class RunningTextModel(TextModel, Protocol):
    def stop(self) -> None: ...


class Models(Protocol):
    def recognizer(self) -> Recognizer: ...
    def text_model(self) -> RunningTextModel: ...
    def detector(self) -> Detector: ...


class InstalledModels:
    """Create the models from their installed files."""

    def __init__(self, library: ModelLibrary, hardware: Hardware) -> None:
        self._library = library
        self._hardware = hardware

    def recognizer(self) -> Recognizer:
        # Imported here because these libraries are slow to load and only needed in a meeting.
        from meetsync.speech.faster_whisper import FasterWhisper
        from meetsync.speech.whisper_cpp import WhisperCpp

        bangla = self._library.path("recognition-bn")
        if self._hardware.accelerator == "cuda":
            add_cuda_libraries()
            english = FasterWhisper(self._library.path("recognition-en-cuda"), "cuda")
            return TwoLanguages(english, FasterWhisper(bangla, "cuda"))
        english = WhisperCpp(self._library.path("recognition-en") / "model.bin")
        device = "mps" if self._hardware.accelerator == "metal" else "cpu"
        return TwoLanguages(english, FasterWhisper(bangla, device))

    def text_model(self) -> LlamaServer:
        name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
        program = next(self._library.path("llama").rglob(name), None)
        if program is None:
            raise ServiceError("models_missing")
        return LlamaServer(program, self._library.path("writer") / "model.gguf")

    def detector(self) -> Detector:
        return SileroDetector()


class Service:
    """Use from the event loop. Slow work runs in threads."""

    def __init__(
        self,
        database: Engine,
        library: ModelLibrary,
        hardware: Hardware,
        models: Models | None = None,
        packages: list[ModelPackage] | None = None,
    ) -> None:
        self.store = Store(database)
        self.bus = EventBus()
        self._library = library
        self._hardware = hardware
        self._models = models or InstalledModels(library, hardware)
        self._packages = catalog.load() if packages is None else packages
        self._live: LiveMeeting | None = None
        self._starting = False
        self._notes_after = True
        self._audio_token = secrets.token_hex(32)
        self._audio = AudioServer(self._audio_token, self._on_audio, self._on_audio_connected)
        self._audio_port = 0
        self._download: asyncio.Task[None] | None = None
        self._notes_wanted = asyncio.Event()
        self._notes_task: asyncio.Task[None] | None = None
        self._text_model: RunningTextModel | None = None

    async def start(self) -> None:
        self._audio_port = await self._audio.start()
        for meeting in self.store.unfinished_meetings():
            # The app or computer stopped during this meeting. Its text was already saved.
            self.store.end_meeting(meeting.id)
            self.store.set_notes_state(meeting.id, "waiting")
        self._notes_task = asyncio.create_task(self._write_waiting_notes())
        self._notes_wanted.set()
        self.bus.publish(EngineReady())

    async def stop(self) -> None:
        if self._live:
            await self.stop_session()
        self._library.cancel()
        if self._notes_task:
            self._notes_task.cancel()
        if self._text_model:
            await asyncio.to_thread(self._text_model.stop)
        await self._audio.stop()

    # Status and downloads

    def _needed(self, feature: Feature) -> list[ModelPackage]:
        return catalog.needed(self._packages, [feature], self._hardware)

    def status(self) -> EngineStatus:
        features: list[FeatureStatus] = []
        for feature in FEATURES:
            packages = self._needed(feature)
            missing = [package for package in packages if not self._library.installed(package)]
            features.append(
                FeatureStatus(
                    feature=feature,
                    installed=bool(packages) and not missing,
                    download_size=sum(package.size for package in missing),
                    available=bool(packages),
                )
            )
        return EngineStatus(version=__version__, hardware=self._hardware, features=features)

    def install(self, feature: Feature) -> None:
        if self._download and not self._download.done():
            raise ServiceError("download_running")
        self._download = asyncio.create_task(self._install(feature))

    def cancel_install(self) -> None:
        self._library.cancel()

    async def _install(self, feature: Feature) -> None:
        loop = asyncio.get_running_loop()
        last = DownloadProgress(feature=feature, done=0, total=0, state="running")

        def show(done: int, total: int) -> None:
            nonlocal last
            last = last.model_copy(update={"done": done, "total": total})
            loop.call_soon_threadsafe(self.bus.publish, last)

        state, code = "finished", None
        try:
            await asyncio.to_thread(self._library.install, self._needed(feature), show)
        except Cancelled:
            state = "cancelled"
        except DownloadError as error:
            state, code = "failed", error.code
        except Exception:
            log.exception("Installation failed")
            state, code = "failed", "download_failed"
        self.bus.publish(last.model_copy(update={"state": state, "code": code}))
        self.bus.publish(StatusChanged())
        self._notes_wanted.set()

    # Live meetings

    async def start_session(self, options: StartSession) -> Session:
        if self._live or self._starting:
            raise ServiceError("session_running")
        if not self.status().features[0].installed:
            raise ServiceError("models_missing")
        self._starting = True
        try:
            # Live work comes first: the notes model gives its memory back.
            await self._pause_notes()
            try:
                recognizer = await asyncio.to_thread(self._models.recognizer)
            except Exception as error:
                log.exception("Speech recognition did not start")
                raise ServiceError("recognition_failed") from error
            if options.resume is None:
                meeting, offset_ms = self.store.create_meeting(options.notes_language), 0
            else:
                meeting = self.store.reopen_meeting(options.resume)
                elapsed = datetime.now(UTC) - datetime.fromisoformat(meeting.started_at)
                offset_ms = int(elapsed.total_seconds() * 1000)

            def show(segment: Segment) -> None:
                self.bus.publish(SegmentAdded(meeting_id=meeting.id, segment=segment))

            def show_behind(behind: bool) -> None:
                self.bus.publish(SessionBehind(behind=behind))

            self._live = LiveMeeting(
                meeting,
                self.store,
                recognizer,
                self._models.detector,
                show,
                show_behind,
                offset_ms=offset_ms,
            )
            self._notes_after = options.notes
        finally:
            self._starting = False
        return Session(meeting=meeting, audio_port=self._audio_port, audio_token=self._audio_token)

    def pause_session(self, paused: bool) -> None:
        if not self._live:
            raise ServiceError("no_session")
        self._live.pause(paused)

    async def stop_session(self) -> Meeting:
        live = self._live
        if not live:
            raise ServiceError("no_session")
        await self._audio.drained()
        await live.finish()
        self._live = None
        if self._notes_after:
            self._set_notes_state(live.meeting.id, "waiting")
            self._notes_wanted.set()
        return self._changed(live.meeting.id)

    def running(self) -> RunningSession | None:
        if not self._live:
            return None
        return RunningSession(meeting=self._live.meeting, paused=self._live.paused)

    def _on_audio_connected(self) -> None:
        if self._live:
            self._live.audio_connected()

    def _on_audio(self, channel: Channel, start_ms: int, audio: Audio) -> None:
        if self._live:
            self._live.add_audio(
                "meeting" if channel == "meeting" else "microphone", start_ms, audio
            )

    # Meetings and notes

    def _changed(self, meeting_id: int) -> Meeting:
        meeting = self.store.meeting(meeting_id)
        self.bus.publish(MeetingChanged(meeting=meeting))
        return meeting

    def _set_notes_state(self, meeting_id: int, state: NotesState) -> None:
        self.store.set_notes_state(meeting_id, state)
        self._changed(meeting_id)

    def detail(self, meeting_id: int) -> MeetingDetail:
        notes = self.store.notes(meeting_id)

        def read(language: Speech) -> Notes | None:
            return Notes(**notes[language]) if language in notes else None

        return MeetingDetail(
            meeting=self.store.meeting(meeting_id),
            segments=self.store.segments(meeting_id),
            bangla_notes=read("bn"),
            english_notes=read("en"),
        )

    def rename(self, meeting_id: int, title: str) -> Meeting:
        self.store.rename_meeting(meeting_id, title)
        return self._changed(meeting_id)

    def delete(self, meeting_id: int) -> None:
        if self._live and self._live.meeting.id == meeting_id:
            raise ServiceError("session_running")
        # Notes being written for this meeting notice that it is gone and stop.
        self.store.delete_meeting(meeting_id)

    def request_notes(self, meeting_id: int, language: NotesLanguage) -> Meeting:
        meeting = self.store.meeting(meeting_id)
        if meeting.notes_state in ("waiting", "working") or meeting.ended_at is None:
            raise ServiceError("notes_running")
        self.store.set_notes_language(meeting_id, language)
        self._set_notes_state(meeting_id, "waiting")
        self._notes_wanted.set()
        return self.store.meeting(meeting_id)

    def edit_notes(self, meeting_id: int, language: Speech, notes: Notes) -> None:
        if language not in self.store.notes(meeting_id):
            raise KeyError(meeting_id)
        self.store.save_notes(meeting_id, language, notes.model_dump())
        self._changed(meeting_id)

    async def _pause_notes(self) -> None:
        if self._text_model:
            # The job fails, stays "waiting" and continues from its last saved step.
            await asyncio.to_thread(self._text_model.stop)

    async def _write_waiting_notes(self) -> None:
        while True:
            await self._notes_wanted.wait()
            self._notes_wanted.clear()
            for meeting in self.store.meetings_waiting_for_notes():
                if self._live or self._starting or not self.status().features[0].installed:
                    break
                await self._write_notes(meeting)

    async def _write_notes(self, meeting: Meeting) -> None:
        loop = asyncio.get_running_loop()

        def show(step: Step, done: int, total: int) -> None:
            progress = NotesProgress(meeting_id=meeting.id, step=step, done=done, total=total)
            loop.call_soon_threadsafe(self.bus.publish, progress)

        self._set_notes_state(meeting.id, "working")
        languages: list[Speech] = (
            ["bn", "en"] if meeting.notes_language == "both" else [meeting.notes_language]
        )
        state: NotesState = "ready"
        try:
            show("starting", 0, 1)
            self._text_model = self._models.text_model()
            await asyncio.to_thread(
                write_notes, self._text_model, self.store, meeting.id, languages, show
            )
        except NotEnoughSpeech:
            state = "too_short"
        except Exception:
            if self._live or self._starting:
                state = "waiting"
            else:
                log.exception("Notes could not be written")
                state = "failed"
        finally:
            if self._text_model:
                await asyncio.to_thread(self._text_model.stop)
            self._text_model = None
        try:
            self._set_notes_state(meeting.id, state)
        except KeyError:
            log.info("The meeting was deleted while its notes were written")
