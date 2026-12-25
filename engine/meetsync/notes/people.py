"""What to call the people in a meeting."""

import re

from meetsync.api.messages import Person, Segment

NUMBERED = re.compile(r"client (\d+)", re.IGNORECASE)


def client_name(number: int | None, speakers: list[Person], client: str = "Client") -> str:
    """The given name, or "Client 2" when several people spoke."""
    given = next((speaker.name for speaker in speakers if speaker.number == number), "")
    if given:
        return given
    return f"{client} {number}" if number is not None and len(speakers) > 1 else client


def speaker_name(segment: Segment, speakers: list[Person], you: str, client: str) -> str:
    if segment.channel == "microphone":
        return you
    return client_name(segment.speaker, speakers, client)


def owner_name(owner: str, speakers: list[Person], you: str, client: str) -> str:
    """Show the current name of someone whom the notes call "Client 2"."""
    numbered = NUMBERED.fullmatch(owner)
    if numbered:
        return client_name(int(numbered.group(1)), speakers, client)
    return {"You": you, "Client": client}.get(owner, owner)
