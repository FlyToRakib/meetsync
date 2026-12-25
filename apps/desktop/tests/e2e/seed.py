"""Put one finished meeting into a new database, for the interface tests."""

import sys
from pathlib import Path

from meetsync.api.messages import NoteItem, Notes
from meetsync.storage.database import open_database
from meetsync.storage.store import NewActionItem, Store

store = Store(open_database(Path(sys.argv[1]) / "meetsync.sqlite"))
meeting = store.create_meeting("both")
store.rename_meeting(meeting.id, "Website project")
question = store.add_segment(
    meeting.id, "meeting", 0, 3000, "en", "How much will the website cost?", 0.9, "খরচ কত হবে?", 1
)
store.add_segment(
    meeting.id, "meeting", 8000, 9000, "en", "Please send the offer.", 0.9, None, 2
)
answer = store.add_segment(
    meeting.id, "microphone", 4000, 7000, "bn", "এক হাজার ডলার লাগবে।", 0.9, "It will cost $1,000."
)
for language, text in (("en", "The website costs $1,000."), ("bn", "ওয়েবসাইটের খরচ $1000।")):
    notes = Notes(
        title="Website project",
        summary=text,
        items=[
            NoteItem(
                kind="decision",
                text=text,
                owner=None,
                deadline=None,
                evidence=[answer.id],
                check=True,
            )
        ],
        incomplete=False,
    )
    store.save_notes(meeting.id, language, notes.model_dump())
store.replace_action_items(
    meeting.id,
    [NewActionItem(text={"en": "Send the offer"}, owner="You", deadline="Friday", evidence=[1])],
)
store.end_meeting(meeting.id)
store.set_notes_state(meeting.id, "ready")
