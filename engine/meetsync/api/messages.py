"""Every message shared with the desktop app.

TypeScript types are generated from this file. Run `pnpm contracts` after a change.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Accelerator = Literal["metal", "cuda", "cpu"]
Profile = Literal["light", "standard", "high"]
Feature = Literal["notes", "better_english", "translation"]
NotesState = Literal["none", "waiting", "working", "ready", "too_short", "failed"]
NotesLanguage = Literal["bn", "en", "both"]
Listen = Literal["off", "captions", "voice"]
VoiceMode = Literal["real", "ai", "muted"]
VoiceName = Literal["female", "male"]
Channel = Literal["microphone", "meeting"]
Speech = Literal["bn", "en"]
NoteKind = Literal["key_point", "decision", "action", "question", "risk", "next_step"]


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Hardware(Message):
    """What this computer has. `profile` is a suggestion until models are tested on it."""

    system: str
    chip: str
    memory_gb: float
    accelerator: Accelerator
    gpu_name: str | None
    gpu_memory_gb: float | None
    driver_version: str | None
    profile: Profile


class FeatureStatus(Message):
    feature: Feature
    installed: bool
    # Bytes still to download, including files shared with other features.
    download_size: int
    available: bool


class EngineStatus(Message):
    version: str
    hardware: Hardware
    features: list[FeatureStatus]


class Segment(Message):
    """One sentence that was said."""

    id: int
    channel: Channel
    start_ms: int
    end_ms: int
    language: Speech
    text: str
    # What the client heard, or the translation that the user read.
    other_text: str | None
    confidence: float
    # Which of the other people spoke. None for the user, or when it could not be heard.
    speaker: int | None = None


class Person(Message):
    """One of the other people in a meeting. The name is empty until the user gives one."""

    number: int
    name: Annotated[str, Field(max_length=100)]


class Meeting(Message):
    id: int
    title: str
    started_at: str
    ended_at: str | None
    notes_language: NotesLanguage
    notes_state: NotesState


class NoteItem(Message):
    kind: NoteKind
    text: str
    owner: str | None
    deadline: str | None
    evidence: list[int]
    # The text has a number that the transcript does not contain.
    check: bool


class Notes(Message):
    title: str
    summary: str
    items: list[NoteItem]
    # Some parts of the meeting could not be summarized.
    incomplete: bool
    check_summary: bool = False


class MeetingDetail(Message):
    meeting: Meeting
    segments: list[Segment]
    speakers: list[Person]
    bangla_notes: Notes | None
    english_notes: Notes | None


class ActionItem(Message):
    id: int
    meeting_id: int
    meeting_title: str
    bangla: str | None
    english: str | None
    owner: str | None
    deadline: str | None
    done: bool


class SearchResult(Message):
    meeting: Meeting
    segment: Segment


class StartSession(Message):
    notes: bool = True
    notes_language: NotesLanguage = "bn"
    # The client hears corrected English, whether the user speaks English or Bangla.
    speak: bool = False
    # The user approves each sentence before the client hears it.
    review: bool = False
    voice: VoiceName = "female"
    # What the client says, in Bangla.
    listen: Listen = "off"
    # Continue this meeting after the engine restarted.
    resume: int | None = None


class SetMode(Message):
    mode: VoiceMode


class Send(Message):
    """The user's decision about a sentence. Without text it is discarded."""

    text: Annotated[str, Field(max_length=2000)] | None


class Pause(Message):
    paused: bool


class Rename(Message):
    title: Annotated[str, Field(max_length=200)]


class RequestNotes(Message):
    language: NotesLanguage


class ActionDone(Message):
    done: bool


class Term(Message):
    term: Annotated[str, Field(min_length=1, max_length=100)]


class Session(Message):
    """What the audio helper needs to send its sound to the engine."""

    meeting: Meeting
    audio_port: int
    audio_token: str


class RunningSession(Message):
    meeting: Meeting
    paused: bool
    speak: bool
    listen: Listen
    mode: VoiceMode


class Failure(Message):
    code: str


class Hello(Message):
    """First WebSocket message from the app."""

    type: Literal["hello"]
    token: str
    last_seq: Annotated[int, Field(ge=0)] = 0


class EngineReady(Message):
    type: Literal["engine_ready"] = "engine_ready"


class ResyncRequired(Message):
    """Missed events are no longer available, so the app must reload its state."""

    type: Literal["resync_required"] = "resync_required"


class StatusChanged(Message):
    type: Literal["status_changed"] = "status_changed"


class DownloadProgress(Message):
    type: Literal["download_progress"] = "download_progress"
    feature: Feature
    done: int
    total: int
    state: Literal["running", "finished", "cancelled", "failed"]
    code: str | None = None


class SegmentAdded(Message):
    type: Literal["segment_added"] = "segment_added"
    meeting_id: int
    segment: Segment


class VoiceState(Message):
    """What happened to one of the user's sentences on its way to the client."""

    type: Literal["voice_state"] = "voice_state"
    meeting_id: int
    segment_id: int
    state: Literal["correcting", "review", "sent", "not_sent", "failed"]
    # The English sentence, once it is known.
    text: str | None = None
    # A number or the meaning may have changed.
    check: bool = False


class SegmentTranslated(Message):
    type: Literal["segment_translated"] = "segment_translated"
    meeting_id: int
    segment_id: int
    text: str


class MeetingChanged(Message):
    type: Literal["meeting_changed"] = "meeting_changed"
    meeting: Meeting


class SessionBehind(Message):
    """Recognition is slower than the conversation. Nothing is lost."""

    type: Literal["session_behind"] = "session_behind"
    behind: bool


class NotesProgress(Message):
    type: Literal["notes_progress"] = "notes_progress"
    meeting_id: int
    step: Literal["starting", "reading", "checking", "writing"]
    done: int
    total: int


EventBody = Annotated[
    EngineReady
    | ResyncRequired
    | StatusChanged
    | DownloadProgress
    | SegmentAdded
    | VoiceState
    | SegmentTranslated
    | MeetingChanged
    | SessionBehind
    | NotesProgress,
    Field(discriminator="type"),
]


class Event(Message):
    seq: Annotated[int, Field(ge=0)]
    body: EventBody


class Contracts(Message):
    """Root used only to generate one schema file."""

    status: EngineStatus
    hello: Hello
    event: Event
    detail: MeetingDetail
    action: ActionItem
    search: SearchResult
    start: StartSession
    session: Session
    running: RunningSession
    failure: Failure
    term: Term
    rename: Rename
    person: Person
    request_notes: RequestNotes
    pause: Pause
    set_mode: SetMode
    send: Send
    action_done: ActionDone
