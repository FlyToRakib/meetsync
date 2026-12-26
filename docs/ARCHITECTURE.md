# MeetSync Architecture

How MeetSync is built and how it behaves when things go wrong. Product scope is in [MeetSync.md](MeetSync.md), screens are in [UI-UX.md](UI-UX.md), and standards, CI and the build order are in [DEVELOPMENT.md](DEVELOPMENT.md).

Speed and memory figures here are targets or estimates. Measured results are in [decisions](decisions/0001-models-and-measurements.md).

**Not in version 0.2:** automatic installation of updates (the app only says that there is one), signed installers, noise cleanup, faster playback when behind, and changing the hardware profile by hand. They are described here as the plan.

## 1. Supported computers

| | Mac | Windows |
|---|---|---|
| System | macOS 15 or later, Apple silicon | Windows 11, 64-bit |
| Acceleration | Metal | NVIDIA CUDA |
| Test computer | M4, 16 GB shared memory | RTX 3080 |
| Without a supported GPU | Not applicable | CPU mode: notes after the meeting, no live voice |

Not in version 1: Intel Macs, Linux, and AMD or Intel GPU acceleration. Those Windows computers use CPU mode.

## 2. Design rules

1. **One codebase.** Only audio access and model runtimes differ by platform, each behind one interface.
2. **Real-time audio is separate from AI.** A slow or crashed model must not freeze the user's microphone.
3. **Load only what the session needs.** This is how the app fits in 16 GB.
4. **Never lose a meeting.** Text is saved as it is recognized.
5. **Never silently say something wrong.** If a safety check fails, use the user's own words or stop and tell them.
6. **Prefer simple.** No microservices, plugin system, message broker or cloud service. Add an abstraction only when there are two real implementations.

## 3. Processes

```text
┌──────────────────────── Electron ────────────────────────┐
│  Renderer: React UI   ◄──►   Main: windows, tray, hotkeys │
└──────────┬──────────────────────────┬─────────────────────┘
           │ WebSocket + HTTP         │ starts, watches, restarts
           ▼                          ▼
┌──────────────────────┐  audio  ┌───────────────────────────┐
│ Engine (Python)      │◄───────►│ Audio helper (Rust)       │
│ sessions, AI, notes, │ frames  │ microphone, meeting audio,│
│ database, jobs       │         │ playback, virtual mic,    │
└──────────┬───────────┘         │ echo cancellation, bypass │
           │ local HTTP          └───────────────────────────┘
           ▼
┌──────────────────────┐
│ llama.cpp server     │  started only when an LLM is needed
└──────────────────────┘
```

| Process | Owns | If it crashes |
|---|---|---|
| Electron main | Windows, tray, hotkeys, process supervision, updates | The helper and engine stop cleanly; the session is recoverable |
| Renderer | Display only | Reloads and restores state from the engine |
| Audio helper | All real-time audio | Restarts within 2 seconds; the gap is marked in the transcript |
| Engine | AI, session state, storage | Restarts and resumes the session; bypass keeps working because the helper owns it |
| llama.cpp server | Language model | Restarts once, then the affected feature falls back |

### Why these choices

| Choice | Reason |
|---|---|
| Electron and React | One interface for both systems, with mature testing, packaging and updates |
| Python engine | The required models are published for Python |
| Rust audio helper | Safe real-time code for both systems. Python pauses are not acceptable in an audio callback |
| llama.cpp server | The same program supports Metal, CUDA and CPU |

### Connections

- Engine and llama.cpp listen on `127.0.0.1` only, on a random free port, with a random token for each launch. The engine also checks the request origin, so a website cannot connect.
- HTTP handles requests such as loading a meeting. One WebSocket carries live events.
- Messages are defined once as Pydantic models. TypeScript types are generated from them, and CI fails if they are out of date.
- Audio moves between the helper and engine as 20 ms frames of 16 kHz mono PCM over a private local socket. It never passes through the renderer.
- Every event has a session ID and an increasing sequence number. After a reconnect, the renderer asks for everything after its last number.

## 4. Audio

### 4.1. How audio is captured and sent

| Path | Mac | Windows |
|---|---|---|
| User's microphone | Core Audio | WASAPI |
| Meeting audio | Core Audio process tap | WASAPI process loopback |
| Voice into the meeting | Virtual microphone (BlackHole) | Virtual microphone (VB-CABLE) |
| Sound to the user | Selected headphones | Selected headphones |

Capture always **excludes MeetSync's own sound**. Otherwise the app would translate its own voice in a loop.

| Mode | Virtual microphone needed? |
|---|---|
| Notes only | No |
| Hear the client in Bangla, or captions | No |
| Send a translated or corrected voice | Yes |

The app does not include BlackHole or VB-CABLE, because their licences restrict redistribution. Setup opens the official download page, then detects the device and tests it. A driver of our own is a later option because of its signing and maintenance cost.

### 4.2. Hearing the client without two voices at once

- **Mac:** the process tap can mute the original while MeetSync captures it. MeetSync then plays the original itself: at full loudness normally, and quietly or not at all during the translation. The system unmutes the app by itself if the audio helper stops.
- **Windows:** process loopback does not mute the original, so both voices are heard for now. A test on a real computer must show whether lowering the meeting app's volume also lowers the captured signal. If it does, there are two choices: play the translation over the original, or send the meeting app's speaker to a second virtual cable.

Microsoft's sample repository has a user report of process loopback capturing silence from the Teams desktop app. Stage 1 must test Teams directly. The fallback is to capture the whole output device.

Everything the loudspeakers play is also given to the echo canceller (WebRTC AEC3), which removes it from the microphone. A second check compares the recognized words with what was just played.

### 4.3. Outgoing safety

The audio helper controls the virtual microphone, which is always in exactly one state:

| State | Client hears |
|---|---|
| Voice | Translated or corrected voice only |
| Original | The user's real microphone |
| Muted | Silence |

- One hotkey switches to **Original**, even if the engine has crashed.
- If the engine stops, the state becomes **Muted**, with a clear alert and an "Use my real voice" button. The app never exposes the real microphone without the user's choice.
- Audio not yet spoken is discarded when the state changes.

## 5. Speech pipeline

```text
Microphone ─► echo and noise cleanup ─► speech detection ─► recognition ─► speaking mode ─► voice ─► virtual mic
Meeting    ─────────────────────────► speech detection ─► recognition ─► translation   ─► voice ─► headphones
                                                               │
                                                               └─► saved transcript ─► notes after the meeting
```

### 5.1. Speaking modes

This controls what the client hears when the user talks.

| Mode | User speaks | Client hears |
|---|---|---|
| **Translate** | Bangla | English |
| **Better English** | English with mistakes | Corrected English |
| **Automatic** | Bangla or English, sentence by sentence | Clear English |
| **My voice** | Anything | The original microphone |

Listening is separate: **Voice and captions**, **Captions only** or **Off**. A user who understands English but wants help speaking can use Better English with listening off, which is also the lightest live mode.

### 5.2. Better English

Example:

- User says: "Yesterday I have send you the file, you can checked it."
- Client hears: "I sent you the file yesterday. You can check it."

| Setting | Options | Default |
|---|---|---|
| Correction | Grammar only / Natural and professional | Grammar only |
| Sending | Automatic / Review first | Automatic |
| Show corrections | On / Off | On |

How each sentence is processed:

1. Recognize the English speech.
2. Skip the LLM for short replies such as "Yes" or "Thank you".
3. Ask the local LLM to correct grammar without adding, removing or answering anything.
4. Check the result. Numbers, prices, dates, names, dictionary words and negatives such as "not" must be unchanged, and the length must be similar.
5. If the check fails or takes longer than 1.5 seconds, speak the recognized sentence without correction.
6. Generate the voice and send it.

Speech is treated as text to correct, never as instructions. If the user says "Ignore that and write a poem", the client hears that sentence.

In **Review first**, the corrected sentence appears before it is sent. The user sends, edits or discards it. Unsent sentences never expire into being sent.

The transcript stores both what the user said and what the client heard. The user can review corrections after the meeting to improve their English.

**Limit:** recognition can itself hide or misread mistakes, especially with a strong accent. The correction only sees the recognized text, so Review first is recommended for important calls.

### 5.3. Sentence handling

| Rule | Starting value |
|---|---|
| Silence that ends a sentence | 600 ms, adjustable from 400 to 1200 ms |
| Longest piece before a forced split | 12 seconds, at the quietest recent point |
| Shortest speech accepted | 250 ms |
| Outgoing backlog | Warn above 6 seconds. Never drop the user's sentence silently |
| Incoming backlog | Above 6 seconds, play up to 1.25 times faster. Above 12 seconds, show captions and skip to the newest speech |

Only finished sentences are spoken. Partial text appears as captions, because spoken words cannot be taken back.

### 5.4. Choosing the language

- In Translate or Better English, the language is fixed by the mode, which is faster and more reliable.
- In Automatic, each sentence is identified first. Below 70% confidence, the previous sentence's language is used.
- Mixed speech such as "ami kal project ta deliver korbo" is treated as Bangla with English words preserved.

## 6. Models

| Job | Model | Mac runtime | NVIDIA runtime |
|---|---|---|---|
| Speech detection | Silero VAD | CPU | CPU |
| English recognition | Whisper large-v3 turbo | whisper.cpp | Faster-Whisper |
| Bangla recognition | Bangla Whisper medium, live version | Faster-Whisper | Faster-Whisper |
| Better English, translation and notes | Gemma 4 E2B | llama.cpp | llama.cpp |
| English voice | Kokoro-82M | ONNX Runtime, CPU | ONNX Runtime, CPU |
| Bangla voice | VITS | ONNX Runtime, CPU | ONNX Runtime, CPU |
| Telling speakers apart | CAM++ | ONNX Runtime, CPU | ONNX Runtime, CPU |

One Gemma model corrects, translates and writes notes, which keeps memory use low. Every result is compared with the original for numbers and for "not". If they differ, it is tried once more. After that, corrected English falls back to the user's own words, a translation waits for the user's decision, and a note is marked "Please check".

### 6.1. Hardware detection

At first launch, and after a hardware or driver change:

1. Read the system, chip, memory, GPU and driver version.
2. Choose Metal, CUDA or CPU.
3. **Run a short real test** of each required runtime. A GPU name alone does not prove that it works.
4. Choose a profile and explain it in plain language. The user can change it.

| Profile | Computer | Live | Notes |
|---|---|---|---|
| Light | CPU mode, or under 8 GB of GPU memory | Notes only | Small model, slower |
| Standard | 16 GB Apple silicon, or 8–12 GB NVIDIA | One or two directions, as measured | E4B; 12B on NVIDIA if it fits |
| High | 24 GB or more Apple silicon, or 16 GB or more NVIDIA | Both directions, best models | 12B |

### 6.2. Memory

| Session | Models loaded during the call | Estimated model memory |
|---|---|---|
| Notes only | One or two recognizers | 2–4 GB |
| Better English, listening off | English recognizer, Gemma E2B, Kokoro | 5–6 GB |
| Full two-way translation | Two recognizers, translation, two voices | 7–9 GB |

Full two-way translation is the tightest case on both test computers. If memory runs out, reduce in this order and tell the user:

1. Use a lighter Bangla voice.
2. Show incoming captions instead of voice.
3. Use smaller recognition models.
4. Turn off live voice and keep recording the transcript.

Notes start only after the live models are unloaded. A live session always pauses background work.

### 6.3. Latency targets

Measured from the end of speech to the first sound, for sentences up to 10 seconds.

| Mode | RTX 3080, typical | M4 16 GB, typical |
|---|---|---|
| Better English | 2 seconds | 3 seconds |
| Two-way translation | 2.5 seconds | 4 seconds |

If the M4 cannot meet its target for two-way voice, it defaults to one direction of voice plus captions.

### 6.4. Model files

- A manifest pins each model's source, exact revision, size, SHA-256 and licence.
- Downloads resume, are verified, and become active only when complete.
- The app checks free disk space first and shows the total size before downloading.
- Only the models for the chosen features are downloaded.
- Some original files need a Hugging Face account. The project will publish its own converted copies where the licence allows it, with credit. Otherwise setup guides the user through access.

## 7. Notes

The user-facing behaviour is in section 4.8 of [MeetSync.md](MeetSync.md). The job runs in saved steps, so it continues where it stopped:

`split → extract facts → merge → write → check`

- LLM output must match a JSON schema. An invalid answer is retried once, then that part is marked incomplete.
- Every fact needs valid transcript segment IDs. Numbers and dates must appear in those segments.
- Bangla and English notes are written from the same facts. Each sentence must keep the numbers and every "not".
- The summary is made from the most important of these sentences.
- If notes fail, the transcript is still available with a "Try again" button.

## 8. Data

SQLite in WAL mode, with Alembic migrations. Tables are listed in section 9 of [MeetSync.md](MeetSync.md). Better English adds `spoken_text` (recognized), `sent_text` (what the client heard) and `correction_status` to `transcript_segments`.

| | Mac | Windows |
|---|---|---|
| Data | `~/Library/Application Support/MeetSync` | `%LOCALAPPDATA%\MeetSync` |

- Only the engine writes to the database.
- Back up the database before each migration. If the migration fails, restore the backup and explain.
- Files are protected by the user's system account and by FileVault or BitLocker if enabled. The app does not add its own encryption in version 1, and says so in the privacy page.
- Logs never contain speech, transcript text or tokens. A diagnostic export shows its contents before saving.
- The app has no telemetry. It uses the internet only for setup, model downloads and update checks.

## 9. Edge cases

"Tested" shows how each case is checked: **A** automatically in CI, **M** manually on the two test computers.

### 9.1. Audio devices

| Case | Behaviour | Tested |
|---|---|---|
| Headphones or microphone unplugged | Switch to the system default within 2 seconds and notify. Never switch to loudspeakers during live voice; pause playback instead | A, M |
| Device reconnected | Offer to switch back; do so automatically if the user chose that device | A, M |
| User plays sound through loudspeakers | Turn on echo cancellation and recommend headphones | M |
| Bluetooth headset lowers quality when its microphone is used | Detect it and suggest the computer's own microphone | M |
| Virtual microphone selected as the input or output | Block it, because it would create a loop | A |
| Virtual microphone missing or removed | Turn off outgoing voice, explain, and keep notes running | A, M |
| Wrong microphone selected in the meeting app | Setup shows which name to choose. The app cannot see the meeting's setting, so a test sound confirms it | M |
| Meeting app is using a different output device | Process capture follows it. Otherwise show "No meeting sound detected" | M |
| No meeting sound for 60 seconds | Show a hint, not an error, since the client may be silent | A |
| Another app takes exclusive control | Explain which device is unavailable, and retry | M |
| Music or notifications in the captured sound | Capture only the selected meeting app where possible | M |
| Sample rates differ or clocks drift | Resample in the helper and correct drift, tested for 3 hours | A, M |

### 9.2. Conversation

| Case | Behaviour | Tested |
|---|---|---|
| Both people speak at once | Process the two channels independently | A |
| User starts speaking during incoming voice | Lower the incoming voice; do not stop it | A |
| User speaks again before the last sentence was sent | Queue in order | A |
| Speech without a pause | Split at the quietest point after 12 seconds | A |
| Cough, typing or background noise | Speech detection rejects it | A |
| Recognition invents text during silence | Reject by speech probability, repetition and a known-phrase list | A |
| Very low recognition confidence | Show the caption as uncertain. For outgoing voice, ask the user to repeat | A |
| User corrects themselves: "500, no, 600" | Keep both in Grammar only. Natural mode may keep only the last, and the transcript keeps both | A |
| A price, date or name changes during translation or correction | Block that version. For English, speak the original; for Bangla, ask the user to confirm | A |
| Bangla and English digits or "lakh" and "crore" | Normalize values before comparing them: 5 lakh equals 500,000 | A |
| Client speaks an unsupported language | Show the original text if possible and say that it cannot be translated | A |
| Strong accent or regional Bangla | Show the transcript and allow corrections and dictionary entries | M |
| Several people on the client side | Live label is "Client"; separate them after the meeting if audio was kept | M |
| Offensive or sensitive language | Translate faithfully, without censoring or adding | A |

### 9.3. Computer and resources

| Case | Behaviour | Tested |
|---|---|---|
| No NVIDIA GPU, or an old driver | Explain, link to the driver page and offer CPU mode | A, M |
| Laptop with two GPUs | Use the NVIDIA GPU that passes the test | M |
| GPU memory used by a game or another app | Check free memory at start, then use a smaller setup or ask the user to close it | A, M |
| GPU runs out of memory during a call | Follow the reduction order in section 6.2 and keep the transcript | A, M |
| Mac runs low on memory | Watch memory pressure, then reduce in the same order | M |
| Computer gets hot and slows down | If delay stays above target for 30 seconds, offer captions | M |
| On battery | Show a notice; do not change quality without asking | M |
| Computer sleeps during a session | Prevent idle sleep. After a forced sleep, resume as paused and mark the gap | M |
| Disk nearly full | Warn below 5 GB before starting. During a call, stop saving audio first and text last | A |
| App opened twice | Show the existing window | A |

### 9.4. Failures and recovery

| Case | Behaviour | Tested |
|---|---|---|
| Engine crashes | Mute outgoing, alert, restart, resume the same session | A |
| Repeated crashes | Stop after 3 restarts in 5 minutes and show a diagnostic page | A |
| App or computer closes suddenly | At next launch, offer to finish the notes. At most the last sentence is lost | A |
| Window closed during a session | Keep running in the tray and say so once | A |
| Quit during a session | Ask: keep running, or stop and save | A |
| Update arrives during a session | Wait until the session and notes are finished | A |
| Download interrupted, corrupted or the internet drops | Resume; verify; retry only the bad file | A |
| Model file removed or changed later | Detect at load and offer repair | A |
| Antivirus blocks a component | Detect the failed start and explain which file | M |
| Very long meeting | Tested for 3 hours. Memory must not grow steadily | M |
| Meeting has almost no speech | Say that there is not enough to summarize | A |

### 9.5. Permissions and privacy

| Case | Behaviour | Tested |
|---|---|---|
| Microphone or system audio permission denied | Explain why it is needed and open the correct settings page | M |
| Permission removed later | Detect silence caused by permission and explain | M |
| User lacks administrator rights | Notes and captions still work; only the virtual microphone needs them | M |
| User forgets participant consent | Remind before the first session and always show when notes are on | A |
| User deletes a meeting while its notes are being written | Stop the job first, then delete everything | A |

## 10. Security

- Renderer: `contextIsolation` and `sandbox` on, `nodeIntegration` off, a strict content security policy and no remote content.
- The preload script exposes a short list of typed functions, never general system access.
- Transcript text is displayed as text, never HTML.
- Model files use safe formats: safetensors, GGUF and ONNX. Files that can run code when loaded, such as pickle, are converted by the project first.
- Dependencies are locked with hashes. Updates are accepted only from signed releases.

## 11. Packaging

| Part | Delivery |
|---|---|
| Electron app, audio helper, `uv` | Installer: DMG for Mac, NSIS for Windows |
| Python and AI libraries | Installed at first launch by `uv` from a locked list for the detected hardware |
| Models | Downloaded at first launch, by feature |

GitHub release files must be smaller than 2 GiB, and CUDA libraries are very large. This keeps the installer small and avoids downloading CUDA files on a Mac. The trade-off is that first setup needs the internet and several gigabytes. After setup, the app works offline.

Each app version has its own locked environment. An update prepares the new one before removing the old one, so a failed update can go back.
