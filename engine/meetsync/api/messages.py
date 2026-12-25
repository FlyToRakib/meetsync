"""Every message shared with the desktop app.

TypeScript types are generated from this file. Run `pnpm contracts` after a change.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Accelerator = Literal["metal", "cuda", "cpu"]
Profile = Literal["light", "standard", "high"]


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


class EngineStatus(Message):
    version: str
    hardware: Hardware


class Hello(Message):
    """First WebSocket message from the app."""

    type: Literal["hello"]
    token: str
    last_seq: Annotated[int, Field(ge=0)] = 0


class EngineReady(Message):
    type: Literal["engine_ready"] = "engine_ready"
    status: EngineStatus


class ResyncRequired(Message):
    """Missed events are no longer available, so the app must reload its state."""

    type: Literal["resync_required"] = "resync_required"


EventBody = Annotated[EngineReady | ResyncRequired, Field(discriminator="type")]


class Event(Message):
    seq: Annotated[int, Field(ge=0)]
    body: EventBody


class Contracts(Message):
    """Root used only to generate one schema file."""

    status: EngineStatus
    hello: Hello
    event: Event
