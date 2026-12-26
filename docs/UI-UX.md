# MeetSync UI and UX

The user is in a live client meeting and has little attention to spare. The interface must answer three questions at a glance:

1. What does my client hear right now?
2. Is it working?
3. How do I get back to my real voice?

## 1. Principles

- **Start in two clicks.** Remember the last setup.
- **Show state in words, not only color.** "Client hears: corrected English" is clearer than a green dot.
- **Keep technical detail out of the way.** Model names and memory appear only in Settings, under Advanced.
- **Do not interrupt a call.** Use dialogs only when the user must decide. Everything else is a quiet message.
- **Every error says what happened and offers the fix.**

## 2. Navigation

| Item | Contents |
|---|---|
| Home | Start a session, recent meetings, open action items |
| Meetings | Library, search, notes and transcripts |
| Action items | Tasks from all meetings |
| Dictionary | Names and terms to preserve |
| Settings | General, Audio, Languages and voices, Notes, Models, Privacy, Advanced |

This replaces the earlier ten-item menu. Languages, voices, devices, models and performance are settings, not daily destinations.

## 3. First launch

A short guide opens once, in the language of the computer. It can be skipped, and opened again from Settings.

| Step | Screen | Rule |
|---|---|---|
| 1 | Welcome | What MeetSync does, that everything stays on the computer, and the app language |
| 2 | Download | One main download with its size and progress. It continues in the background |
| 3 | Microphone | The bar moves when the user speaks |
| 4 | First meeting | When to press Start, what to allow, and when to press End meeting |

Better English and Live translation offer their smaller extra files, and the virtual microphone, only when the user chooses them on Home. While Start can't be used, the reason is written below it.

## 4. Home

```text
┌────────────┬───────────────────────────────────────────────────┐
│ MeetSync   │  Start a session                                  │
│            │                                                   │
│ Home       │  When I speak    [ Better English          ▾ ]    │
│ Meetings   │  When I listen   [ Captions only           ▾ ]    │
│ Actions  3 │  Meeting notes   [ On · Bangla             ▾ ]    │
│ Dictionary │                                                   │
│            │  Microphone  MacBook Pro Microphone  ▮▮▮▯▯        │
│            │  Headphones  AirPods Pro              Ready       │
│            │                                                   │
│            │                      [ Start session ]            │
│ Settings   │  ───────────────────────────────────────────────  │
│            │  Recent meetings                                  │
│ ● Ready    │  Website project · Today · 42 min · Notes ready   │
└────────────┴───────────────────────────────────────────────────┘
```

If something is missing, the Start button stays visible and the exact problem appears above it with a fix button.

## 5. Live session

```text
┌────────────────────────────────────────────────────────────────┐
│ ● Live 12:41      CLIENT HEARS: Corrected English        Notes on│
├────────────────────────────────────────────────────────────────┤
│ Client  10:30                                                  │
│ How much will the complete project cost?                       │
│ সম্পূর্ণ প্রজেক্টটির খরচ কত হবে?                                  │
│                                                                │
│ You  10:31                                               Sent ✓│
│ The complete project will cost $1,000.                         │
│ You said: The complete project it will costs $1,000            │
├────────────────────────────────────────────────────────────────┤
│ [ Mute ]  [ Use my real voice ]  [ ★ Mark ]  [ Pause ]  [ End ]│
└────────────────────────────────────────────────────────────────┘
```

- **Use my real voice** is always visible, in the same place, and also has a hotkey.
- Each of the user's sentences shows a state: Listening, Correcting, Speaking, Sent or Not sent.
- Automatic scrolling stops when the user scrolls up, and a "Jump to latest" button appears.
- Ending a session needs one confirmation. Closing the window does not end it.

### Review first

```text
Ready to send
┌──────────────────────────────────────────────┐
│ I sent you the file yesterday. You can check it.│
└──────────────────────────────────────────────┘
[ Send  ↵ ]   [ Edit ]   [ Discard  Esc ]
```

### Mini window

A small, movable, always-on-top window for use over Meet or Zoom. It shows the "Client hears" state, the last two captions, Mute and Use my real voice. It is visible if the user shares the whole screen, so the app says this before it is first opened.

## 6. Notes

| Left | Center | Right |
|---|---|---|
| Meetings, search, filters | Notes, Bangla / English switch, edit, export | Transcript |

- Selecting a decision, price or task scrolls the transcript to the supporting words.
- Uncertain values carry a "Please check" label.
- The transcript is readable immediately while notes are being written, with a progress step such as "Finding decisions (3 of 6)".
- Edits save automatically and can be undone. Regenerating creates a new version.
- The Corrections tab lists what the user said beside the corrected English, for learning.

## 7. States

Every screen is designed for all of these: empty, loading, ready, partial, error and offline.

| Situation | Message | Action |
|---|---|---|
| No meetings yet | "Your meeting notes will appear here." | Start a session |
| Microphone blocked | "MeetSync can't hear you. Microphone access is off." | Open settings |
| Headphones removed | "Headphones disconnected. Translated voice is paused." | Choose a device |
| Engine restarting | "Reconnecting. Your client can't hear you right now." | Use my real voice |
| Low memory | "Voice is off to keep your notes running. Captions still work." | Learn why |
| Notes failed | "The notes couldn't be finished. Your transcript is safe." | Try again |

Write in plain words, without codes or blame. Technical details are behind "Show details" with a copy button.

## 8. Shortcuts

All can be changed. The app checks for conflicts when registering them.

| Action | Mac | Windows |
|---|---|---|
| Use my real voice | ⌃⌥V | Ctrl+Alt+V |
| Mute or unmute | ⌃⌥M | Ctrl+Alt+M |
| Push to talk, if enabled | Hold ⌃⌥Space | Hold Ctrl+Alt+Space |
| Mark this moment | ⌃⌥B | Ctrl+Alt+B |
| Show the mini window | ⌃⌥O | Ctrl+Alt+O |

## 9. Visual design

- Components: shadcn/ui and Tailwind, with Lucide icons.
- Themes: Light, Dark and System, all from the same design tokens.
- Fonts: Inter for English and Noto Sans Bengali for Bangla, both included in the app. Bangla text uses a line height of at least 1.6 so that vowel signs and conjuncts are not cut off.
- Spacing on a 4 px grid. Minimum body text 14 px; captions 16 px and adjustable to 28 px.
- One accent color. Red only for live, destructive and error states.
- Motion under 200 ms, and off when the system asks for reduced motion.
- Minimum window 960 × 640. The sidebar collapses to icons below 1100 px.
- Follow each system's conventions for window buttons, menus, tray and shortcuts.

## 10. Accessibility and language

- Meet WCAG 2.2 AA: contrast, visible focus, full keyboard use and labelled controls.
- Announce finished captions and state changes to screen readers, not every partial word.
- Never use color as the only signal.
- The interface is available in English and Bangla from version 1.0. All text comes from language files, and layouts are tested with both.

## 11. Definition of a finished screen

- All states in section 7 are designed and built.
- It works by keyboard and passes the automated accessibility check.
- It is checked in Light and Dark, English and Bangla, on Mac and Windows.
- A first-time user can complete the main task without help. Test with at least three people before 1.0.
