"""Write a meeting as a Markdown document."""

from datetime import datetime

from meetsync.api.messages import MeetingDetail, NoteKind, Segment, Speech
from meetsync.notes.people import owner_name, speaker_name

HEADINGS: dict[Speech, dict[NoteKind | str, str]] = {
    "en": {
        "summary": "Summary",
        "decision": "Decisions",
        "action": "Action items",
        "next_step": "Next steps",
        "question": "Open questions",
        "risk": "Risks and concerns",
        "key_point": "Key points",
        "transcript": "Transcript",
        "check": "please check",
        "meeting": "Meeting",
        "microphone_speaker": "You",
        "meeting_speaker": "Client",
    },
    "bn": {
        "summary": "সারাংশ",
        "decision": "সিদ্ধান্ত",
        "action": "করণীয় কাজ",
        "next_step": "পরবর্তী ধাপ",
        "question": "অমীমাংসিত প্রশ্ন",
        "risk": "ঝুঁকি ও উদ্বেগ",
        "key_point": "মূল বিষয়",
        "transcript": "কথোপকথন",
        "check": "যাচাই করুন",
        "meeting": "মিটিং",
        "microphone_speaker": "আপনি",
        "meeting_speaker": "ক্লায়েন্ট",
    },
}
ORDER: tuple[NoteKind, ...] = (
    "decision",
    "action",
    "next_step",
    "question",
    "risk",
    "key_point",
)


def clock(ms: int) -> str:
    seconds = ms // 1000
    hours, minutes = seconds // 3600, seconds // 60 % 60
    return f"{hours}:{minutes:02}:{seconds % 60:02}" if hours else f"{minutes}:{seconds % 60:02}"


def to_markdown(detail: MeetingDetail, language: Speech) -> str:
    words = HEADINGS[language]
    you, client = words["microphone_speaker"], words["meeting_speaker"]
    notes = detail.bangla_notes if language == "bn" else detail.english_notes
    started = datetime.fromisoformat(detail.meeting.started_at).astimezone()
    title = (notes.title if notes else "") or detail.meeting.title or words["meeting"]
    lines = [f"# {title}", "", f"{started:%Y-%m-%d %H:%M}", ""]
    if notes:
        lines += [f"## {words['summary']}", "", notes.summary, ""]
        for kind in ORDER:
            items = [item for item in notes.items if item.kind == kind]
            if not items:
                continue
            lines += [f"## {words[kind]}", ""]
            for item in items:
                owner = item.owner and owner_name(item.owner, detail.speakers, you, client)
                extra = [part for part in (owner, item.deadline) if part]
                if item.check:
                    extra.append(words["check"])
                box = "[ ] " if kind == "action" else ""
                lines.append(f"- {box}{item.text}" + (f" ({', '.join(extra)})" if extra else ""))
            lines.append("")
    lines += [f"## {words['transcript']}", ""]

    def say(segment: Segment) -> str:
        speaker = speaker_name(segment, detail.speakers, you, client)
        line = f"**{speaker}** {clock(segment.start_ms)}: {segment.text}"
        return f"{line} ({segment.other_text})  " if segment.other_text else f"{line}  "

    lines += [say(segment) for segment in detail.segments]
    return "\n".join(lines).rstrip() + "\n"
