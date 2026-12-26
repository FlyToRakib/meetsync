"""Everything the engine does, independent of how the app asks for it."""

import asyncio
import logging
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path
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
    Person,
    RunningSession,
    Segment,
    SegmentAdded,
    SegmentTranslated,
    Session,
    SessionBehind,
    Speech,
    StartSession,
    StatusChanged,
    VoiceMode,
    VoiceName,
    VoiceState,
)
from meetsync.language.interpreter import Interpreter
from meetsync.language.text_model import LlamaServer, TextModel
from meetsync.models import catalog
from meetsync.models.catalog import ModelPackage
from meetsync.models.cuda import add_cuda_libraries
from meetsync.models.downloads import Cancelled, DownloadError, ModelLibrary
from meetsync.notes.writer import NotEnoughSpeech, Step, write_notes
from meetsync.session.audio_server import AudioServer
from meetsync.session.live import LiveMeeting
from meetsync.session.voices import Voice, VoiceOptions, Voices
from meetsync.speech.detector import Audio, Detector, SileroDetector
from meetsync.speech.recognizer import Recognizer, TwoLanguages
from meetsync.speech.speakers import CamPlus, Speakers, VoicePrinter
from meetsync.storage.store import Store
from meetsync.voice.bangla import BanglaVoice
from meetsync.voice.english import EnglishVoice
from meetsync.voice.pronounce import Pronouncer

log = logging.getLogger(__name__)

FEATURES: tuple[Feature, ...] = ("notes", "better_english", "translation")
LIVE_CONTEXT = 4096
NOTES_CONTEXT = 16_384


class ServiceError(Exception):
    """Something the app must explain to the user."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class RunningTextModel(TextModel, Protocol):
    def start(self) -> None: ...
    def stop(self) -> None: ...


class Models(Protocol):
    def recognizer(self) -> Recognizer: ...
    def text_model(self, context: int) -> RunningTextModel: ...
    def detector(self) -> Detector: ...
    def voice_printer(self) -> VoicePrinter: ...
    def english_voice(self, name: VoiceName) -> Voice: ...
    def bangla_voice(self) -> Voice: ...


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

    def text_model(self, context: int) -> LlamaServer:
        name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
        program = next(self._library.path("llama").rglob(name), None)
        if program is None:
            raise ServiceError("models_missing")
        return LlamaServer(program, self._library.path("writer") / "model.gguf", context)

    def detector(self) -> Detector:
        return SileroDetector()

    def voice_printer(self) -> VoicePrinter:
        return CamPlus(self._library.path("speakers") / "model.onnx")

    def _pronunciation(self) -> Path:
        return self._library.path("pronunciation") / "g2p_en" / "checkpoint20.npz"

    def english_voice(self, name: VoiceName) -> EnglishVoice:
        return EnglishVoice(self._library.path("voice-en"), self._pronunciation(), name)

    def bangla_voice(self) -> BanglaVoice:
        words = self._library.path("voice-en") / "lexicon.txt"
        pronouncer = Pronouncer(words, self._pronunciation())
        return BanglaVoice(self._library.path("voice-bn"), pronouncer)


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
        self._voices: Voices | None = None
        self._live_text_model: RunningTextModel | None = None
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
        for model in (self._text_model, self._live_text_model):
            if model:
                await asyncio.to_thread(model.stop)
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
                    # Live voices would be too slow on a processor alone.
                    available=bool(packages)
                    and (feature == "notes" or self._hardware.accelerator != "cpu"),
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
        if self._live and options.resume == self._live.meeting.id:
            # Only the audio helper was restarted.
            return self._session(self._live.meeting)
        if self._live or self._starting:
            raise ServiceError("session_running")
        wanted: set[Feature] = {"notes"}
        if options.speak:
            wanted.add("better_english")
        if options.listen != "off":
            wanted.add("translation")
        ready = {item.feature for item in self.status().features if item.installed}
        if not wanted <= ready:
            raise ServiceError("models_missing")
        self._starting = True
        try:
            # Live work comes first: the notes model gives its memory back.
            await self._pause_notes()
            try:
                recognizer = await asyncio.to_thread(self._models.recognizer)
                printer = await asyncio.to_thread(self._models.voice_printer)
            except Exception as error:
                log.exception("Speech recognition did not start")
                raise ServiceError("recognition_failed") from error
            interpreter = english = bangla = None
            if options.speak or options.listen != "off":
                try:
                    interpreter, english, bangla = await asyncio.to_thread(
                        self._load_voices, options
                    )
                except Exception as error:
                    log.exception("Live voice did not start")
                    await self._stop_live_text_model()
                    raise ServiceError("voice_failed") from error
            if options.resume is None:
                meeting, offset_ms = self.store.create_meeting(options.notes_language), 0
            else:
                meeting = self.store.reopen_meeting(options.resume)
                elapsed = datetime.now(UTC) - datetime.fromisoformat(meeting.started_at)
                offset_ms = int(elapsed.total_seconds() * 1000)

            # After a restart the earlier voices are gone, so new numbers are used.
            known = self.store.speakers(meeting.id)
            speakers = Speakers(printer, known[-1].number + 1 if known else 1)

            def show(segment: Segment) -> None:
                self.bus.publish(SegmentAdded(meeting_id=meeting.id, segment=segment))
                if self._voices:
                    self._voices.add(segment)

            def show_translation(segment_id: int, text: str) -> None:
                self.bus.publish(
                    SegmentTranslated(meeting_id=meeting.id, segment_id=segment_id, text=text)
                )

            def show_behind(behind: bool) -> None:
                self.bus.publish(SessionBehind(behind=behind))

            if interpreter:
                self._voices = Voices(
                    meeting.id,
                    self.store,
                    VoiceOptions(options.speak, options.review, options.listen),
                    interpreter,
                    english,
                    bangla,
                    self._audio.play,
                    self._show_voice_state,
                    show_translation,
                    lambda text, seconds: self._live and self._live.heard_voice(text, seconds),
                )
            self._live = LiveMeeting(
                meeting,
                self.store,
                recognizer,
                self._models.detector,
                show,
                show_behind,
                offset_ms=offset_ms,
                speakers=speakers,
            )
            self._notes_after = options.notes
        finally:
            self._starting = False
        return self._session(meeting)

    def _session(self, meeting: Meeting) -> Session:
        return Session(meeting=meeting, audio_port=self._audio_port, audio_token=self._audio_token)

    def _show_voice_state(self, state: VoiceState) -> None:
        self.bus.publish(state)

    def _load_voices(self, options: StartSession) -> tuple[Interpreter, Voice | None, Voice | None]:
        self._live_text_model = self._models.text_model(LIVE_CONTEXT)
        self._live_text_model.start()
        interpreter = Interpreter(self._live_text_model, self.store.dictionary())
        english = self._models.english_voice(options.voice) if options.speak else None
        bangla = self._models.bangla_voice() if options.listen == "voice" else None
        for voice in (english, bangla):
            if voice:
                # The first sentence is the slowest, so say one that nobody hears.
                voice.say("1")
        # The same for the language model: it then remembers its instructions.
        if options.speak:
            interpreter.interpret("Hello.", "en", "en", [])
            interpreter.interpret("হ্যালো।", "bn", "en", [])
        if options.listen != "off":
            interpreter.interpret("Hello.", "en", "bn", [])
        return interpreter, english, bangla

    async def _stop_live_text_model(self) -> None:
        if self._live_text_model:
            await asyncio.to_thread(self._live_text_model.stop)
            self._live_text_model = None

    def set_mode(self, mode: VoiceMode) -> None:
        if not self._voices:
            raise ServiceError("no_session")
        self._voices.mode = mode

    async def decide(self, segment_id: int, text: str | None) -> None:
        if not self._voices:
            raise ServiceError("no_session")
        await self._voices.decide(segment_id, text)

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
        if self._voices:
            await self._voices.finish()
            self._voices = None
        await self._stop_live_text_model()
        self._live = None
        if self._notes_after:
            self._set_notes_state(live.meeting.id, "waiting")
            self._notes_wanted.set()
        return self._changed(live.meeting.id)

    def running(self) -> RunningSession | None:
        if not self._live:
            return None
        voices = self._voices
        return RunningSession(
            meeting=self._live.meeting,
            paused=self._live.paused,
            speak=voices.options.speak if voices else False,
            listen=voices.options.listen if voices else "off",
            mode=voices.mode if voices else "real",
        )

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
            speakers=self.store.speakers(meeting_id),
            bangla_notes=read("bn"),
            english_notes=read("en"),
        )

    def rename(self, meeting_id: int, title: str) -> Meeting:
        self.store.rename_meeting(meeting_id, title)
        return self._changed(meeting_id)

    def name_speaker(self, meeting_id: int, speaker: Person) -> Meeting:
        self.store.meeting(meeting_id)
        self.store.name_speaker(meeting_id, speaker.number, speaker.name.strip())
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
            self._text_model = self._models.text_model(NOTES_CONTEXT)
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
