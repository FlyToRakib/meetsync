"""Notice when the microphone heard the meeting through the loudspeakers."""

import unicodedata
from difflib import SequenceMatcher

from meetsync.storage.store import Segment

NEARBY_MS = 3_000
SIMILAR = 0.75


def simplify(text: str) -> str:
    return "".join(
        character
        for character in unicodedata.normalize("NFC", text.lower())
        if unicodedata.category(character)[0] in "LMN"
    )


def is_echo(text: str, start_ms: int, end_ms: int, meeting: list[Segment]) -> bool:
    """Whether the meeting said nearly the same words at the same time."""
    mine = simplify(text)
    # Short replies such as "yes" are often really said by both people.
    if len(mine) < 12:
        return False
    nearby = "".join(
        simplify(segment.text)
        for segment in meeting
        if segment.start_ms - NEARBY_MS < end_ms and segment.end_ms + NEARBY_MS > start_ms
    )
    if not nearby:
        return False
    matcher = SequenceMatcher(None, mine, nearby, autojunk=False)
    matched = sum(block.size for block in matcher.get_matching_blocks() if block.size >= 4)
    return matched / len(mine) >= SIMILAR
