MeetSync


# **Local AI Voice Translator and Meeting Notes — Project Plan**

## **1. Project overview**

Develop a professional, fully local desktop application with two core features for online meetings, voice calls and conversations:

1. **Live voice translation:** real-time and bidirectional, so each person hears their own language.
2. **Automatic meeting notes:** the application listens to the conversation and produces a transcript, summary, key points, decisions and action items in Bangla, English or both.

Each feature works alone or together with the other. This document covers both. The later AI meeting agent is planned separately in [MeetSync-B2-Meeting-Agent.md](MeetSync-B2-Meeting-Agent.md).

### **Live voice translation**

The application will allow two people who speak different languages to communicate naturally without requiring either person to understand the other's language.

For example:

- Your client speaks English, and you hear Bangla.
- You speak Bangla, and your client hears English.
- Both translation pipelines operate independently and simultaneously.
- All AI processing happens locally on your computer.
- Your client does not need to install any additional software.

### **Automatic meeting notes**

For example, after a 45-minute client call held in Bangla and English:

- You press Stop, and the notes are written without any manual typing.
- You read the summary in Bangla and send the client an English version of the same notes.
- Each decision, price, deadline and action item links to the moment it was said.

### **Session modes**

| Mode                | Translation | Notes | Virtual audio devices |
| ------------------- | ----------- | ----- | --------------------- |
| Translate only      | Yes         | No    | Required              |
| Notes only          | No          | Yes   | Not required          |
| Translate and notes | Yes         | Yes   | Required              |

Notes only listens to the microphone and to the computer's normal sound output, so it needs no virtual cables. It also works for meetings where everyone already shares a language.

The application will work at the operating-system audio level, making it independent of individual communication platforms.

### **Core project principles**

| Principle           | Requirement                          |
| ------------------- | ------------------------------------ |
| Architecture        | Local-first desktop application      |
| AI processing       | Fully local                          |
| Translation         | Bidirectional, near real-time        |
| Meeting notes       | Automatic, in Bangla, English or both |
| AI models           | Free, locally executable models      |
| Paid API dependency | None                                 |
| Cloud backend       | Not required                         |
| Browser extension   | Not required                         |
| Primary platform    | Windows 11                           |
| Future platform     | macOS and Linux                      |
| Privacy             | No external AI data processing       |
| Primary languages   | Bangla and English                   |
| Future languages    | Expandable through additional models |

## **2. System architecture**

**Communication platforms**

Google Meet · Zoom · Teams · Discord · WhatsApp

Incoming audio

AI Virtual Speaker

Outgoing audio

AI Virtual Microphone

### **Local AI desktop application**

**Electron + React + TypeScript**

Dashboard and configuration

**Python AI Orchestrator**

Session management · Parallel processing · Audio queues

Incoming pipeline

Voice detection

Speech recognition

Language detection

Text translation

Voice synthesis

Outgoing pipeline

Voice detection

Speech recognition

Language detection

Text translation

Voice synthesis

**Native audio engine**

WASAPI · Audio routing · Noise suppression · Echo cancellation

CUDA GPU acceleration

SQLite + Local storage

**Physical headphones**

Hear Bangla

**Physical microphone**

Speak Bangla

### **Meeting notes pipeline**

Notes reuse the speech recognition already running for translation. They never add a second live recognition pass.

```plaintext
Microphone ──────► VAD ─► ASR ─┐
                               ├─► Transcript event stream ─► Live transcript
Meeting audio ───► VAD ─► ASR ─┘              │
                                              ├─► Translation ─► TTS ─► Audio output
                                              │
                                              └─► Session transcript (SQLite)
                                                          │
                                                  Meeting ends
                                                          │
                              Speaker labels ─► Local LLM ─► Fact checks ─► Notes
                                                                         (Bangla / English)
```

### **Designed for later features**

The transcript event stream is the extension point. Translation and notes are separate modules that subscribe to it, so new features such as the meeting agent can be added without changing audio capture or speech recognition.

- Every event carries a session ID, speaker, language, start and end time, text, confidence and a partial or final flag.
- Modules can be turned on or off per session. A failed notes module must never interrupt live translation.
- Slow work, such as summarizing, runs in a persistent background job queue that survives an application restart.
- All model use goes through adapters, so any model can be replaced.

"Scale" here means long meetings, a large meeting library and more features on one computer. A shared team or cloud version is not part of this plan, because it would change the local-only privacy principle.

## **3. AI model selection**

Since you will use this application for professional client meetings, I would make one improvement to our earlier model selection: **use IndicTrans2 as the primary translation model instead of NLLB-200.** IndicTrans2 supports Bangla and English and is available under the commercially permissive MIT license.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://openreview.net\&sz=32)

openreview\.net+1



| Purpose                               | Primary model                 | Alternative model        |
| ------------------------------------- | ----------------------------- | ------------------------ |
| English speech recognition            | Faster-Whisper Large V3 Turbo | Whisper Large V3         |
| Bangla speech recognition             | Whisper Turbo fine-tuned for Bangla, pending validation | BuzzASR Bengali |
| Language detection                    | Whisper language detection    | SpeechBrain              |
| Voice activity detection              | Silero VAD                    | WebRTC VAD               |
| English → Bangla translation          | IndicTrans2 Distilled 200M    | IndicTrans2 1.1B         |
| Bangla → English translation          | IndicTrans2 Distilled 200M    | IndicTrans2 1.1B         |
| Multilingual translation              | Expandable model adapters     | NLLB-200                 |
| English voice generation              | Kokoro-82M                    | Piper                    |
| Bangla voice generation               | BanglaBox, pending validation | IndicF5 / Indic Tiny TTS |
| Experimental direct voice translation | SeamlessM4T v2                | Modular pipeline         |
| Noise suppression                     | RNNoise                       | DeepFilterNet            |
| Echo cancellation                     | WebRTC Audio Processing       | SpeexDSP                 |
| Meeting summary and key points        | Gemma 4 12B, 4-bit, pending validation | Gemma 4 E4B / Qwen3-8B |
| Local LLM runtime                     | llama.cpp                     | Ollama                   |
| Speaker separation                    | pyannote Community-1          | "You" and "Client" labels only |

### **Correction: Bangla speech recognition**

Standard Whisper Large V3 Turbo should not be used for Bangla. On [Mozilla.ai's test](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn) with 9,363 Bangla Common Voice clips, it had a 78.8% word error rate (normalized). After fine-tuning for Bangla, the same model had 11.1%.

This affects both features, because a wrong transcript gives a wrong translation and wrong notes. Two limits still need testing:

- Those clips are short, read-aloud sentences. Real meeting speech will score worse.
- A Bangla-only model may handle mixed Bangla-English speech poorly. Stage 02 must test this with real meeting recordings.

The fine-tuned model must also be converted to CTranslate2 format to run in Faster-Whisper.

### **Primary AI model resources**

| Model                  | Repository                                                                                         |
| ---------------------- | -------------------------------------------------------------------------------------------------- |
| Faster-Whisper         | [GitHub](https://github.com/SYSTRAN/faster-whisper?utm_source=chatgpt.com)                         |
| Whisper                | [GitHub](https://github.com/openai/whisper?utm_source=chatgpt.com)                                 |
| Whisper Turbo Bangla   | [Hugging Face](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn)                        |
| BuzzASR Bengali        | [Hugging Face](https://huggingface.co/BuzzASR/bengali)                                             |
| Gemma 4 12B            | [Hugging Face](https://huggingface.co/google/gemma-4-12B-it)                                       |
| Gemma 4 E4B            | [Hugging Face](https://huggingface.co/google/gemma-4-E4B-it)                                       |
| Qwen3-8B               | [Hugging Face](https://huggingface.co/Qwen/Qwen3-8B)                                               |
| llama.cpp              | [GitHub](https://github.com/ggml-org/llama.cpp)                                                    |
| pyannote Community-1   | [Hugging Face](https://huggingface.co/pyannote/speaker-diarization-community-1)                    |
| BanglaBox              | [Hugging Face](https://huggingface.co/EMTIAZZ/banglabox-bangladeshi-bangla-tts)                    |
| IndicTrans2            | [GitHub](https://github.com/AI4Bharat/IndicTrans2?utm_source=chatgpt.com)                          |
| Kokoro-82M             | [Hugging Face](https://huggingface.co/hexgrad/Kokoro-82M?utm_source=chatgpt.com)                   |
| Silero VAD             | [GitHub](https://github.com/snakers4/silero-vad?utm_source=chatgpt.com)                            |
| IndicF5                | [Hugging Face](https://huggingface.co/ai4bharat/IndicF5?utm_source=chatgpt.com)                    |
| Indic Tiny TTS Bengali | [Hugging Face](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-bengali?utm_source=chatgpt.com) |
| RNNoise                | [GitHub](https://github.com/xiph/rnnoise?utm_source=chatgpt.com)                                   |
| NLLB-200               | [Hugging Face](https://huggingface.co/facebook/nllb-200-distilled-600M?utm_source=chatgpt.com)     |
| SeamlessM4T v2         | [Hugging Face](https://huggingface.co/facebook/seamless-m4t-v2-large?utm_source=chatgpt.com)       |

NLLB-200 and SeamlessM4T should remain experimental alternatives because of their noncommercial licensing restrictions. BanglaBox is listed under the MIT license, but it is a very new model and must be validated for natural Bangladeshi pronunciation and inference speed before final adoption.

License notes for the meeting notes models, from their model cards in December 2026:

- Gemma 4 and Qwen3-8B use Apache 2.0.
- pyannote Community-1 uses CC-BY-4.0, so the application must credit it.
- pyannote, IndicTrans2 and IndicF5 are gated on Hugging Face: a user must accept terms before downloading. The model manager needs a sign-in step, or the project must confirm that it may host its own copies.

No published result found so far compares these LLMs on Bangla meeting summaries. The choice depends on the project's own test in stage 02.

## **4. Complete functional requirements**

### **4.1. Real-time translation engine**

- Bidirectional speech-to-speech translation.
- Independent incoming and outgoing processing pipelines.
- Continuous listening mode.
- Push-to-talk mode.
- Automatic voice activity detection.
- Silence detection and removal.
- Phrase-level streaming transcription.
- Incremental translation.
- Low-latency voice synthesis.
- Audio interruption and cancellation.
- Conversation context management.
- Automatic recovery from inference errors.
- Configurable translation accuracy and speed.

### **4.2. Language management**

Both incoming and outgoing languages must be independently configurable.

### **Language configuration**

Interactive interface conceptMy spoken languageBanglaClient's spoken languageAutomatic detectionTranslation mode

Fast — prioritize low latency

Balanced — speed and accuracy

Quality — prioritize translation accuracy

Incoming translation

Automatic detection → Bangla

Outgoing translation

Bangla → Automatic detection

Additional languages require compatible installed translation and voice models. Automatic detection resolves the source language; a target language must also be resolved or selected.

The language engine should maintain a confidence score, avoid switching languages unnecessarily and support mixed Bangla-English speech.

### **4.3. Audio device management**

The application must provide:

- Physical microphone selection.
- Physical speaker or headphone selection.
- Virtual microphone configuration.
- Virtual speaker configuration.
- Automatic device detection.
- Device connection and disconnection handling.
- Microphone sensitivity controls.
- Input and output volume controls.
- Audio level visualization.
- Original audio monitoring.
- Translated audio monitoring.
- Original voice passthrough.
- Audio device testing.
- Emergency mute and bypass controls.

### **4.4. Voice generation management**

Users should be able to configure different voices for incoming and outgoing translation.

| Setting         | Options                              |
| --------------- | ------------------------------------ |
| Voice engine    | Automatic or manual                  |
| Voice selection | Installed voice profiles             |
| Voice gender    | Male / Female, where available       |
| Accent          | American, British, Bangladeshi, etc. |
| Speaking speed  | Adjustable                           |
| Output volume   | Adjustable                           |
| Voice quality   | Fast / Balanced / High               |
| Voice cloning   | Future implementation with consent   |

Kokoro-82M will remain our primary English voice generation engine.

### **4.5. Live conversation transcript**

The application should display the original and translated conversation in real time.

### **Live conversation**

Live

Client · English · 10:30:01

How much will the complete project cost?

**সম্পূর্ণ প্রজেক্টটির খরচ কত হবে?**

You · Bangla · 10:30:06

সম্পূর্ণ প্রজেক্টটির জন্য আমাদের বাজেট এক হাজার ডলার।

**Our budget for the complete project is one thousand dollars.**

Example of the live transcript interface.

Transcript features will include timestamps, original text, translated text, search, copy, optional local history and export to TXT, JSON, SRT and VTT.

### **4.6. Custom dictionary and business terminology**

This module is particularly important for professional meetings.

Users can configure product names, company names, technical terminology, industry-specific vocabulary, abbreviations and words that must never be translated.

For example:

| Original term | Translation behavior  |
| ------------- | --------------------- |
| Degird        | Preserve              |
| Cliedesk      | Preserve              |
| WordPress     | Preserve              |
| SaaS          | Preserve              |
| API           | Preserve              |
| $1,500        | Preserve exact amount |
| Next.js       | Preserve              |

Numbers, prices, dates and delivery commitments should receive additional validation to reduce costly translation mistakes.

### **4.7. Local model manager**

The application should have a dedicated model management system supporting:

- Download and installation.
- Model version management.
- Download progress and resume.
- SHA-256 checksum verification.
- Model license information.
- Installed model detection.
- GPU and CPU compatibility checks.
- Model size and disk usage.
- Model switching.
- Model benchmarking.
- Model deletion.
- Offline operation after initial download.

Models should be independently replaceable without requiring an application update.

### **4.8. Automatic meeting notes**

**Capture**

- Start notes manually, or automatically with every session if the user enables it.
- Capture both sides separately: the microphone is "You" and the meeting audio is "Client".
- When several people speak on the client side, separate them as Speaker 1, Speaker 2 and so on. The user can rename them, and the new name applies throughout the notes.
- Capture original speech, never the translated voice, so nothing appears twice.
- Pause and resume, and a hotkey to mark an important moment.
- Import an existing audio file and produce the same notes.

**What the notes contain**

| Section          | Content                                                        |
| ---------------- | -------------------------------------------------------------- |
| Overview         | Title, date, duration, participants and a 3–5 sentence summary |
| Key points       | Main points, grouped by topic                                  |
| Decisions        | What was agreed and who agreed                                 |
| Action items     | Task, owner and deadline                                       |
| Important values | Prices, dates, quantities and delivery commitments             |
| Open questions   | Questions raised but not answered                              |
| Risks            | Concerns, objections and blockers                              |
| Next steps       | Follow-up meeting and agreed next actions                      |
| Full transcript  | Timestamps, speakers, original text and any translation        |

Empty sections are hidden. A missing owner or deadline is shown as "Not specified" and is never guessed.

**Configuration**

| Setting          | Options                                                     | Default         |
| ---------------- | ----------------------------------------------------------- | --------------- |
| Notes language   | Bangla / English / Both / Same as the meeting               | Bangla          |
| Detail level     | Short / Standard / Detailed                                 | Standard        |
| Template         | General / Client call / Sales / Project update / Interview / Custom | General |
| Summary timing   | After the meeting / Also update during the meeting          | After the meeting |
| Keep audio       | Never / Until notes are ready / Keep                        | Never           |
| Keep transcripts | Until deleted / 30 days / 90 days                           | Until deleted   |

The notes language is independent of the spoken and translation languages. It can be changed after the meeting, and the notes are then regenerated.

**How notes are produced**

1. When the meeting ends, unload the translation and voice models to free GPU memory.
2. Label the client-side speakers if this is enabled. This needs audio, so "Keep audio" must be at least "Until notes are ready".
3. Split the transcript by topic into sections that fit the model's context.
4. Extract facts from each section as structured JSON, with the transcript segment IDs that support each fact.
5. Merge the sections, remove duplicates and let later statements override earlier ones. For example, a final price replaces the first offer.
6. Check the result against the transcript.
7. Write the notes in the selected language from the checked facts. Bangla and English versions use the same facts, so they cannot disagree on a price or date.

**Accuracy rules**

- Every key point, decision, action item and value links to its transcript segments. Clicking it opens that moment.
- An item without a supporting segment is removed.
- Every number, price and date must appear in the supporting segments. Otherwise it is marked "Please check".
- Low-confidence transcript text is highlighted.
- The custom dictionary applies, so names such as Degird and Cliedesk stay unchanged.
- The user can edit everything. Regenerating never overwrites edits without asking.

**Sharing**

Copy or export notes as Markdown, DOCX, PDF, TXT or JSON. PDF and DOCX must render Bangla conjuncts correctly. Sharing is always a manual action, and the application sends nothing by itself.

### **4.9. Meeting library**

- List all saved meetings with title, date, participants, duration and tags.
- Search notes and transcripts in Bangla and English across all meetings.
- Show open action items from all meetings in one list, with a done status.
- Group meetings by client or project.
- Delete one meeting or everything, including its transcript, notes and audio.

### **4.10. Recording consent and privacy**

- Show a clear indicator whenever notes are being taken.
- Before the first notes session, remind the user to tell participants and get their consent. Recording and transcription laws differ by country.
- Offer a short announcement in Bangla or English that the user can read out or paste into the chat.
- Turning on notes for a session saves that session's transcript. Sessions without notes follow the normal history setting, which is off by default.
- Transcripts, notes and any audio stay on the computer.

## **5. Desktop application UI structure**

**AI Voice Translator**

Dashboard

Live Session

Meeting Notes

Action Items

History

Languages

Voices

Dictionary

AI Models

Audio Devices

Performance

Settings

Local engine ready

## **Dashboard**

Your local AI interpretation workspace

My language

**Bangla**

Client language

**English**

Latency target

## **1–3s**

AI API cost

## **$0**

**Audio devices**

Physical microphone

Physical headphones

Virtual audio devices

Start translation session

**Meeting notes screen**

- Left: the meeting list with search and filters.
- Center: the notes, with a Bangla / English switch, an edit mode and export.
- Right: the transcript, which scrolls to the supporting moment when a note is clicked.

The dashboard's start button offers the three session modes: Translate, Notes, or both. During a session, a notes status shows recording, paused or off. After it, a progress bar shows the notes being written.

The interface should follow a modern SaaS-style desktop design with a full sidebar, light and dark themes, responsive layouts, system tray controls and configurable keyboard shortcuts.

## **6. Backend architecture**

The backend will be a custom Python AI orchestration engine running as a local background process managed by Electron.

| Backend module       | Responsibility                             |
| -------------------- | ------------------------------------------ |
| Session Manager      | Start, stop, pause and resume sessions     |
| Audio Capture Engine | Capture physical and virtual audio         |
| Audio Routing Engine | Route translated audio to selected devices |
| VAD Engine           | Detect active speech                       |
| ASR Engine           | Convert speech into text                   |
| Language Engine      | Detect and resolve languages               |
| Translation Engine   | Translate text                             |
| TTS Engine           | Generate translated speech                 |
| Context Manager      | Maintain recent conversation context       |
| Event Bus            | Deliver transcript events to every module  |
| Notes Engine         | Extract facts and write meeting notes      |
| Fact Checker         | Verify notes against the transcript        |
| Speaker Engine       | Separate and label client-side speakers    |
| LLM Engine           | Load and run the local language model      |
| Job Queue            | Run and resume background work             |
| Search Engine        | Search transcripts and notes               |
| Export Engine        | Create Markdown, DOCX, PDF, TXT and JSON   |
| Dictionary Engine    | Protect terminology and important values   |
| Queue Manager        | Manage simultaneous processing             |
| Model Manager        | Install and load local AI models           |
| Device Manager       | Manage audio hardware                      |
| Performance Manager  | Monitor latency and resource usage         |
| Storage Manager      | Manage local settings and history          |
| Diagnostics Manager  | Detect and report system errors            |

### **Communication between frontend and backend**

Use FastAPI with a local WebSocket connection for configuration, session events, transcripts and performance updates.

The high-frequency audio processing should remain inside the backend or native audio engine rather than continuously passing through the Electron renderer.

Use localhost-only binding and authenticated local communication to prevent unauthorized access.

## **7. Audio routing implementation**

### **Phase 1: Existing virtual audio devices**

Use [VB-CABLE](https://vb-audio.com/Cable/?utm_source=chatgpt.com) or another compatible virtual audio routing solution to establish two isolated audio paths.

| Device              | Purpose                      |
| ------------------- | ---------------------------- |
| Virtual Cable A     | Google Meet → Local AI       |
| Virtual Cable B     | Local AI → Google Meet       |
| Physical microphone | Capture your Bangla voice    |
| Physical headphones | Play translated Bangla voice |

Two independent cable pairs or an equivalent routing configuration are required. The availability and licensing of additional virtual cables must be checked.

### **Notes only: no virtual device**

Capture the physical microphone and the normal speaker output through WASAPI loopback. The user joins the meeting as usual, and nothing about the meeting's audio changes.

If the user listens through speakers instead of headphones, the microphone also picks up the client. Echo cancellation must remove this, or the client's words will appear twice in the transcript.

### **Phase 2: Native virtual audio driver**

Develop a dedicated Windows virtual audio driver based on Microsoft's [SysVAD sample](https://github.com/microsoft/Windows-driver-samples/tree/main/audio/sysvad?utm_source=chatgpt.com).

The installer will eventually provide branded audio endpoints automatically:

- AI Virtual Microphone
- AI Virtual Speaker

Native driver development will use C++, Windows Driver Kit and appropriate driver signing.

For future macOS support, use Core Audio with a compatible virtual audio implementation.

## **8. Performance optimization strategy**

The application must be designed for continuous real-time inference, not traditional file-based audio processing.

### **Target latency budget**

Engineering targets — not measured performance

Voice detection and buffering

600 ms

Speech recognition

400 ms

Text translation

150 ms

Voice synthesis

400 ms

Audio routing

50 ms

Illustrative processing budget

# **1.6 sec**

Initial latency target

# **1–3 sec**

Performance optimization techniques:

- Preload and warm up models before meetings.
- Keep frequently used models in memory.
- Use CUDA acceleration.
- Use FP16 and INT8 quantization where appropriate.
- Run incoming and outgoing pipelines concurrently.
- Use bounded audio queues and ring buffers.
- Implement intelligent phrase segmentation.
- Generate speech from committed translations incrementally.
- Avoid repeated model initialization.
- Use CPU-based lightweight VAD and noise suppression.
- Resample audio efficiently between model-specific sample rates.
- Prevent stale audio from accumulating during long conversations.
- Implement adaptive buffering based on available hardware.

### **GPU memory plan for meeting notes**

The RTX 3080 has 10 GB or 12 GB of memory, depending on the version. By estimate, Gemma 4 12B at 4-bit needs about 7–8 GB plus working memory, so it cannot be loaded together with the live translation models.

| Phase                    | Loaded on the GPU                        |
| ------------------------ | ---------------------------------------- |
| Live translation         | Speech recognition, translation, voice   |
| Notes only, live         | Speech recognition                       |
| After the meeting        | Speaker separation, then the LLM         |

- Notes during live translation only save transcript text, so they add almost no GPU load.
- "Also update during the meeting" is available in Notes only mode, using the smaller Gemma 4 E4B if the memory test passes.
- If a new session starts while notes are being written, the job pauses and resumes later. Live work always has priority.
- Computers with less GPU memory use the smaller model or a slower CPU run.
- Supporting both English and Bangla recognition may require two speech models in memory. Stage 02 must measure this.

Initial target: notes ready within 5 minutes after a 60-minute meeting on the RTX 3080. This is a goal, not a measured result.

Your RTX 3080 should be the primary development and benchmarking environment. Actual latency must be measured with both translation pipelines running simultaneously.

## **9. Local database architecture**

Use SQLite with versioned database migrations.

| Table                 | Purpose                          |
| --------------------- | -------------------------------- |
| `settings`            | Global application settings      |
| `audio_devices`       | Audio device preferences         |
| `language_profiles`   | Language configurations          |
| `voice_profiles`      | Selected voices and settings     |
| `models`              | Installed model registry         |
| `model_versions`      | Model version information        |
| `sessions`            | Translation session history      |
| `transcripts`         | Original and translated messages |
| `dictionary_entries`  | Custom terminology               |
| `performance_metrics` | Latency and resource metrics     |
| `diagnostic_logs`     | Local error logs                 |
| `transcript_segments` | Timed text with speaker, language and confidence |
| `speakers`            | Speaker labels and names per session |
| `meeting_notes`       | Notes per session, language and version |
| `note_items`          | Key points, decisions, values, questions and risks |
| `action_items`        | Task, owner, deadline and status |
| `note_evidence`       | Links from each item to transcript segments |
| `note_templates`      | Built-in and custom templates    |
| `projects`            | Clients and projects for grouping |
| `jobs`                | Background jobs and progress     |

`transcript_segments` stores each spoken segment once. `transcripts` holds the translated messages and refers to those segments.

Use SQLite FTS5 for search. Its default tokenizer splits Bangla words at vowel signs, so configure it to keep combining marks or use the trigram tokenizer, and test it with real Bangla words.

Save segments during the meeting, not at the end, so a crash loses only the last few seconds.

Conversation history should be disabled by default or explicitly enabled by the user. Turning on meeting notes counts as enabling it for that session only. Raw meeting audio should not be permanently stored by default.

## **10. Recommended project directory structure**

```plaintext
local-ai-translator/
├── apps/
│   └── desktop/
│       ├── electron/
│       ├── renderer/
│       ├── components/
│       ├── pages/
│       ├── hooks/
│       ├── stores/
│       └── services/
├── engine/
│   ├── api/
│   ├── core/
│   ├── audio/
│   │   ├── capture/
│   │   ├── playback/
│   │   ├── routing/
│   │   ├── noise/
│   │   └── echo/
│   ├── ai/
│   │   ├── vad/
│   │   ├── asr/
│   │   ├── translation/
│   │   ├── language/
│   │   ├── tts/
│   │   ├── diarization/
│   │   └── llm/
│   ├── pipelines/
│   │   ├── incoming/
│   │   └── outgoing/
│   ├── events/
│   ├── notes/
│   │   ├── extraction/
│   │   ├── verification/
│   │   ├── templates/
│   │   └── export/
│   ├── jobs/
│   ├── search/
│   ├── models/
│   ├── sessions/
│   ├── dictionary/
│   ├── storage/
│   ├── diagnostics/
│   └── tests/
├── native/
│   ├── windows/
│   │   ├── audio-engine/
│   │   └── virtual-driver/
│   └── macos/
├── packages/
│   ├── shared-types/
│   └── ui/
├── scripts/
├── installers/
├── benchmarks/
├── project_blueprint/
├── docs/
├── LICENSE
└── README.md
```

Downloaded AI model weights should be stored in the application's local data directory rather than committed to GitHub.

## **11. Development roadmap**

01

**Audio routing proof of concept**\
Connect Google Meet to two virtual audio paths. Verify that incoming audio can be captured and outgoing generated audio reaches the client without an extension or API.

02

**Local AI model benchmarking**\
Test Faster-Whisper, IndicTrans2, Kokoro and candidate Bangla TTS models. Measure accuracy, speed, GPU memory and licensing suitability. Compare Bangla speech models on real, mixed-language meeting speech, and compare local LLMs on Bangla and English meeting summaries.

03

**Unidirectional translation**\
Implement English-to-Bangla speech translation and Bangla-to-English speech translation independently.

04

**Bidirectional real-time engine**\
Run both pipelines concurrently on the shared transcript event stream. Implement streaming, queues, interruption handling, echo prevention and automatic language detection.

05

**Meeting notes engine**\
Build Notes only capture, transcript storage, the job queue, fact extraction, fact checking and Bangla and English notes. Test it from the command line with recorded meetings before building the interface.

06

**Desktop application**\
Build the Electron dashboard, settings, session controls, model manager, device manager, live transcript and meeting notes screen.

07

**Professional meeting features**\
Implement custom dictionaries, translation profiles, keyboard shortcuts, original audio monitoring, session export, speaker separation, notes templates, the meeting library and action item tracking.

08

**Performance and reliability**\
Optimize latency, GPU usage, memory, audio quality, crash recovery and long-duration meeting stability.

09

**Production packaging**\
Build the Windows installer, package the Python runtime, verify model downloads and integrate audio driver setup.

10

**Advanced expansion**\
Develop a branded virtual audio driver, macOS support, additional languages and optional consent-based voice cloning.

Stage 05 depends on stage 02 and on speech recognition from stage 03, but not on bidirectional translation. If stage 04 is delayed by audio routing or latency problems, build stage 05 first. Notes only can then be released as a useful product on its own.

## **12. Testing and acceptance criteria**

Before considering the application production-ready, it must pass the following tests.

| Test                      | Acceptance criteria                                              |
| ------------------------- | ---------------------------------------------------------------- |
| Google Meet integration   | Both audio directions work without an API or extension           |
| Offline AI                | Translation works with AI network access disabled                |
| Bidirectional translation | Both pipelines operate concurrently                              |
| Language detection        | Correctly identifies English and Bangla in representative speech |
| Translation accuracy      | Preserves meaning, prices, dates and commitments                 |
| Voice quality             | Clear, understandable English and Bangla                         |
| Translation latency       | Target 1–3 seconds for short phrases                             |
| Long meeting stability    | At least 2 hours of continuous operation                         |
| Audio feedback            | No recurring feedback or translation loops                       |
| Device recovery           | Handles microphone or headphone reconnection                     |
| GPU memory                | Both pipelines fit within available VRAM                         |
| Privacy                   | No unauthorized external transmission                            |
| Emergency bypass          | Immediately restores original audio routing                      |
| Installation              | Works without requiring manual Python installation               |
| Commercial licensing      | All production models and dependencies approved                  |

### **Meeting notes tests**

Use at least 20 consented or scripted meetings in Bangla, English and mixed speech, each with notes written by a person for comparison. The percentages are starting targets, to be adjusted after stage 02.

| Test                      | Acceptance criteria                                              |
| ------------------------- | ---------------------------------------------------------------- |
| Notes only mode           | Works with no virtual audio device installed                     |
| Notes language            | Bangla, English and Both each work for any meeting language      |
| Decisions and actions     | At least 90% of those in the reference notes are found           |
| Invented information      | No unsupported decision, price, date or commitment               |
| Values                    | Every price and date matches the transcript or is marked         |
| Language consistency      | Bangla and English notes contain the same facts                  |
| Bangla quality            | A native speaker rates the notes clear and natural               |
| Speaker labels            | "You" and "Client" are not mixed up, including without headphones |
| Effect on translation     | Turning on notes does not measurably increase latency            |
| Long meeting              | A 3-hour meeting produces complete notes                         |
| Processing time           | About 5 minutes for a 60-minute meeting on the RTX 3080          |
| Crash recovery            | Transcript is kept, and unfinished notes resume after restart    |
| Search                    | Finds Bangla words containing vowel signs and conjuncts          |
| Deletion                  | Deleting a meeting removes its transcript, notes and audio       |

## **13. Later features**

These are not part of the current build.

| Feature                  | Status                                                        |
| ------------------------ | ------------------------------------------------------------- |
| AI meeting agent         | Planned in [MeetSync-B2-Meeting-Agent.md](MeetSync-B2-Meeting-Agent.md) |
| Ask questions across past meetings | Idea; can share the B2 knowledge search             |
| Calendar connection      | Idea; automatic titles and participants                       |
| Task tool connection     | Idea; send action items to tools the user chooses             |

The current build prepares for them only through the event stream, model adapters, job queue and stored transcripts.


# **Final technology stack summary**

This is the complete technology stack I would choose for the project.

| Layer                           | Selected technology                  |
| ------------------------------- | ------------------------------------ |
| Desktop framework               | **Electron**                         |
| Frontend framework              | **React**                            |
| Programming language            | **TypeScript**                       |
| UI styling                      | **Tailwind CSS**                     |
| UI components                   | **shadcn/ui**                        |
| Icons                           | Lucide React                         |
| Frontend state                  | Zustand                              |
| AI backend                      | **Python 3.11**                      |
| Backend framework               | FastAPI                              |
| Real-time communication         | WebSocket                            |
| Audio processing                | NumPy + SoundDevice                  |
| Native audio engine             | C++                                  |
| Windows audio API               | WASAPI                               |
| Virtual audio prototyping       | VB-CABLE                             |
| Production virtual audio driver | C++ + WDK + SysVAD                   |
| Voice activity detection        | **Silero VAD**                       |
| English speech recognition      | **Faster-Whisper Large V3 Turbo**    |
| Bangla speech recognition       | **Whisper Turbo fine-tuned for Bangla, subject to validation** |
| Meeting notes LLM               | **Gemma 4 12B, subject to validation** |
| LLM runtime                     | llama.cpp                            |
| Speaker separation              | pyannote Community-1                 |
| Full-text search                | SQLite FTS5                          |
| Language detection              | Whisper                              |
| Primary translation             | **IndicTrans2 Distilled**            |
| English TTS                     | **Kokoro-82M**                       |
| Bangla TTS                      | **BanglaBox, subject to validation** |
| Alternative Bangla TTS          | IndicF5 / Indic Tiny TTS             |
| Noise suppression               | RNNoise                              |
| Echo cancellation               | WebRTC Audio Processing              |
| Audio resampling                | libsoxr                              |
| GPU acceleration                | NVIDIA CUDA                          |
| ASR inference                   | CTranslate2                          |
| AI inference                    | PyTorch + ONNX Runtime               |
| Model distribution              | Hugging Face Hub                     |
| Local database                  | SQLite                               |
| Database ORM                    | SQLAlchemy                           |
| Database migrations             | Alembic                              |
| Local storage                   | Filesystem                           |
| Python packaging                | PyInstaller                          |
| Desktop packaging               | electron-builder                     |
| Windows installer               | NSIS                                 |
| Frontend testing                | Vitest + Playwright                  |
| Backend testing                 | Pytest                               |
| Version control                 | Git + GitHub                         |
| CI/CD                           | GitHub Actions                       |
| Primary OS                      | Windows 11                           |
| Future OS                       | macOS + Linux                        |

## **Final AI stack at a glance**

**Input audio**

**RNNoise**

Noise suppression

**Silero VAD**

Voice activity detection

**Faster-Whisper with English and Bangla models**

Speech recognition + language detection

**IndicTrans2 Distilled**

Bidirectional text translation

**Kokoro-82M**

English voice

**BanglaBox / Indic TTS**

Bangla voice

**Translated audio output**

Physical headphones or virtual microphone

**Meeting notes, after the meeting**

Saved transcript → pyannote speaker labels → Gemma 4 → Fact checks → Bangla or English notes

## **Final project decisions**

| Decision                              | Selection                             |
| ------------------------------------- | ------------------------------------- |
| Desktop application                   | Yes                                   |
| Browser extension                     | No                                    |
| Google Meet API                       | No                                    |
| Cloud backend                         | No                                    |
| Paid AI APIs                          | No                                    |
| Local AI processing                   | Yes                                   |
| GPU acceleration                      | Yes                                   |
| Bidirectional translation             | Yes                                   |
| Automatic meeting notes               | Yes, in this plan                     |
| Notes language                        | Bangla, English or both               |
| Notes without translation             | Yes                                   |
| AI meeting agent                      | Later, in the B2 plan                 |
| Automatic language detection          | Yes                                   |
| Manual language configuration         | Yes                                   |
| Universal meeting application support | Yes, where audio routing is supported |
| Internet required for AI inference    | No                                    |
| Recurring AI API cost                 | **$0**                                |

**The most important development decision is to build the audio routing and AI translation engine first, before building the professional desktop dashboard.**

Once we successfully demonstrate a real Google Meet conversation in which you speak Bangla and your client hears English, while your client speaks English and you hear Bangla, the core project is validated.

The meeting notes feature is validated when a real client call in mixed Bangla and English produces correct Bangla and English notes, with every decision, price and deadline traceable to the transcript.

The remaining work will be optimization, reliability, user experience and production packaging. The main unresolved decisions are the Bangla speech recognition model, the meeting notes LLM, the final Bangla TTS model, measured real-time latency and virtual audio driver licensing and distribution.