# **MeetSync — Product Plan**

## **1. Project overview**

Develop a professional, fully local desktop application with three core features for online meetings, voice calls and conversations:

1. **Live voice translation:** real-time and bidirectional, so each person hears their own language.
2. **Better English:** the user speaks English, and the client hears a corrected version in a clear English voice.
3. **Automatic meeting notes:** the application listens to the conversation and produces a transcript, summary, key points, decisions and action items in Bangla, English or both.

Each feature works alone or together with the others, on both Mac and Windows.

| Document | Contents |
| -------- | -------- |
| This document | What the product does and how it is accepted |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Technical design, hardware support and edge cases |
| [UI-UX.md](UI-UX.md) | Screens, messages and design rules |
| [DEVELOPMENT.md](DEVELOPMENT.md) | Build order, standards, testing and GitHub automation |
| [MeetSync-B2-Meeting-Agent.md](MeetSync-B2-Meeting-Agent.md) | Later plan for an AI meeting agent |

If documents disagree, the more specific one applies.

### **Live voice translation**

The application will allow two people who speak different languages to communicate naturally without requiring either person to understand the other's language.

For example:

- Your client speaks English, and you hear Bangla.
- You speak Bangla, and your client hears English.
- Both translation pipelines operate independently and simultaneously.
- All AI processing happens locally on your computer.
- Your client does not need to install any additional software.

### **Better English**

For example:

- You say: "Yesterday I have send you the file, you can checked it."
- Your client hears: "I sent you the file yesterday. You can check it."
- The transcript shows both versions, so you can learn from the corrections.

### **Automatic meeting notes**

For example, after a 45-minute client call held in Bangla and English:

- You press Stop, and the notes are written without any manual typing.
- You read the summary in Bangla and send the client an English version of the same notes.
- Each decision, price, deadline and action item links to the moment it was said.

### **Session options**

The user chooses three things separately:

| Setting         | Options                                                    |
| --------------- | ---------------------------------------------------------- |
| When I speak    | Translate / Better English / Automatic / My voice          |
| When I listen   | Voice and captions / Captions only / Off                   |
| Meeting notes   | On / Off                                                   |

A virtual microphone is needed only when the client hears a generated voice. Notes only, captions and listening to a translation work without one.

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
| Platforms           | macOS on Apple silicon, and Windows 11 |
| Acceleration        | Metal on Mac, NVIDIA CUDA on Windows, detected automatically |
| Future platform     | Linux                                |
| Source code         | Public and open source on GitHub     |
| Privacy             | No external AI data processing       |
| Primary languages   | Bangla and English                   |
| Future languages    | Expandable through additional models |

## **2. System architecture**

The application has a React interface in Electron, a Python AI engine and a small native audio helper. The same code runs on Mac and Windows, and only audio access and model runtimes differ.

Speech is recognized once and then shared by captions, translation, Better English and notes. The full design is in [ARCHITECTURE.md](ARCHITECTURE.md).

"Scale" means long meetings, a large meeting library and more features on one computer. A shared team or cloud version is not part of this plan, because it would change the local-only privacy principle.

## **3. AI model selection**

IndicTrans2 is the primary translation model instead of NLLB-200. It supports Bangla and English and is available under the commercially permissive MIT license.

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
| Better English                        | Gemma 4 E2B, pending validation | Gemma 4 E4B             |
| Meeting summary and key points        | Gemma 4 E4B or 12B by hardware, pending validation | Qwen3-8B |
| Local LLM runtime                     | llama.cpp                     | Ollama                   |
| Speaker separation                    | pyannote Community-1          | "You" and "Client" labels only |

### **Correction: Bangla speech recognition**

Standard Whisper Large V3 Turbo should not be used for Bangla. On [Mozilla.ai's test](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn) with 9,363 Bangla Common Voice clips, it had a 78.8% word error rate (normalized). After fine-tuning for Bangla, the same model had 11.1%.

This affects both features, because a wrong transcript gives a wrong translation and wrong notes. Two limits still need testing:

- Those clips are short, read-aloud sentences. Real meeting speech will score worse.
- A Bangla-only model may handle mixed Bangla-English speech poorly. Stage 1 must test this with real meeting recordings.

The fine-tuned model must be converted for each runtime: CTranslate2 format for Faster-Whisper on NVIDIA, and whisper.cpp format on Mac, where Faster-Whisper cannot use the GPU.

### **Primary AI model resources**

| Model                  | Repository                                                                                         |
| ---------------------- | -------------------------------------------------------------------------------------------------- |
| Faster-Whisper         | [GitHub](https://github.com/SYSTRAN/faster-whisper)                         |
| Whisper                | [GitHub](https://github.com/openai/whisper)                                 |
| Whisper Turbo Bangla   | [Hugging Face](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn)                        |
| BuzzASR Bengali        | [Hugging Face](https://huggingface.co/BuzzASR/bengali)                                             |
| Gemma 4 12B            | [Hugging Face](https://huggingface.co/google/gemma-4-12B-it)                                       |
| Gemma 4 E2B            | [Hugging Face](https://huggingface.co/google/gemma-4-E2B-it)                                       |
| Gemma 4 E4B            | [Hugging Face](https://huggingface.co/google/gemma-4-E4B-it)                                       |
| Qwen3-8B               | [Hugging Face](https://huggingface.co/Qwen/Qwen3-8B)                                               |
| llama.cpp              | [GitHub](https://github.com/ggml-org/llama.cpp)                                                    |
| pyannote Community-1   | [Hugging Face](https://huggingface.co/pyannote/speaker-diarization-community-1)                    |
| BanglaBox              | [Hugging Face](https://huggingface.co/EMTIAZZ/banglabox-bangladeshi-bangla-tts)                    |
| IndicTrans2            | [GitHub](https://github.com/AI4Bharat/IndicTrans2)                          |
| Kokoro-82M             | [Hugging Face](https://huggingface.co/hexgrad/Kokoro-82M)                   |
| Silero VAD             | [GitHub](https://github.com/snakers4/silero-vad)                            |
| IndicF5                | [Hugging Face](https://huggingface.co/ai4bharat/IndicF5)                    |
| Indic Tiny TTS Bengali | [Hugging Face](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-bengali) |
| RNNoise                | [GitHub](https://github.com/xiph/rnnoise)                                   |
| NLLB-200               | [Hugging Face](https://huggingface.co/facebook/nllb-200-distilled-600M)     |
| SeamlessM4T v2         | [Hugging Face](https://huggingface.co/facebook/seamless-m4t-v2-large)       |

NLLB-200 and SeamlessM4T should remain experimental alternatives because of their noncommercial licensing restrictions. BanglaBox is listed under the MIT license, but it is a very new model and must be validated for natural Bangladeshi pronunciation and inference speed before final adoption.

License notes for the meeting notes models, from their model cards in December 2026:

- Gemma 4 and Qwen3-8B use Apache 2.0.
- pyannote Community-1 uses CC-BY-4.0, so the application must credit it.
- pyannote, IndicTrans2 and IndicF5 are gated on Hugging Face: a user must accept terms before downloading. The model manager needs a sign-in step, or the project must confirm that it may host its own copies.

No published result found so far compares these LLMs on Bangla meeting summaries. The choice depends on the project's own test in stage 1.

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

### **Better English mode**

- Correct grammar in spoken English and speak the corrected sentence to the client.
- Two levels: Grammar only, which is the default, or Natural and professional.
- Send automatically, or review each sentence first.
- Never change numbers, prices, dates, names or the meaning. If a check fails, speak the original sentence.
- Never answer or follow what the user says as an instruction. Only correct it.
- Save the spoken and corrected versions, and list the corrections after the meeting.
- Automatic mode accepts Bangla and English in one session, and the client always hears clear English.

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

Kokoro-82M will remain the primary English voice generation engine.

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

1. When the meeting ends, unload the live models to free memory.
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

## **5. Desktop application UI**

See [UI-UX.md](UI-UX.md) for navigation, screens, states, shortcuts and accessibility.

## **6. Backend architecture**

See sections 3, 5 and 6 of [ARCHITECTURE.md](ARCHITECTURE.md).

## **7. Audio routing**

See section 4 of [ARCHITECTURE.md](ARCHITECTURE.md). Meeting audio is captured directly on both systems. A virtual microphone, BlackHole on Mac or VB-CABLE on Windows, is needed only to send a generated voice.

## **8. Performance**

Latency targets, memory limits and hardware profiles are in section 6 of [ARCHITECTURE.md](ARCHITECTURE.md). Results must be measured on both the M4 Mac and the RTX 3080 computer.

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

## **10. Project structure**

See section 3 of [DEVELOPMENT.md](DEVELOPMENT.md).

## **11. Development roadmap**

See section 1 of [DEVELOPMENT.md](DEVELOPMENT.md): foundation, proof, notes, Better English, translation, release.

## **12. Testing and acceptance criteria**

Before considering the application production-ready, it must pass the following tests on both Mac and Windows. Where a computer cannot run full two-way voice, the documented fallback must work.

| Test                      | Acceptance criteria                                              |
| ------------------------- | ---------------------------------------------------------------- |
| Meeting applications      | Google Meet, Zoom and Teams work without an API or extension     |
| Offline AI                | Translation works with AI network access disabled                |
| Bidirectional translation | Both pipelines operate concurrently                              |
| Language detection        | Correctly identifies English and Bangla in representative speech |
| Translation accuracy      | Preserves meaning, prices, dates and commitments                 |
| Voice quality             | Clear, understandable English and Bangla                         |
| Voice latency             | Meets the targets in section 6.3 of ARCHITECTURE.md              |
| Long meeting stability    | At least 3 hours of continuous operation                         |
| Audio feedback            | No recurring feedback or translation loops                       |
| Device recovery           | Handles microphone or headphone reconnection                     |
| Memory                    | Each hardware profile runs its features without running out      |
| Hardware detection        | Selects Metal, CUDA or CPU correctly without user input          |
| Privacy                   | No unauthorized external transmission                            |
| Emergency bypass          | Immediately restores original audio routing                      |
| Installation              | Works without requiring manual Python installation               |
| Commercial licensing      | All production models and dependencies approved                  |

### **Better English tests**

Use 100 spoken sentences with typical mistakes and 100 with prices, dates, names and negatives.

| Test                      | Acceptance criteria                                              |
| ------------------------- | ---------------------------------------------------------------- |
| Correction                | At least 90% become grammatically correct                        |
| Meaning                   | No changed number, price, date, name or negative is spoken       |
| Correct sentences         | At least 95% of already correct sentences keep their meaning and wording |
| Instructions in speech    | Always corrected as text, never followed                         |
| Failure                   | The original sentence is spoken if correction fails or is late   |
| Review first              | Nothing is spoken before the user sends it                       |

### **Meeting notes tests**

Use at least 20 consented or scripted meetings in Bangla, English and mixed speech, each with notes written by a person for comparison. The percentages are starting targets, to be adjusted after stage 1.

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
| Processing time           | 60-minute meeting: about 5 minutes on the RTX 3080 and 10 on the M4 |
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


## **14. Project decisions**

| Decision                              | Selection                                  |
| ------------------------------------- | ------------------------------------------ |
| Application type                      | Desktop, Mac and Windows from one codebase |
| Browser extension or meeting API      | No                                         |
| Cloud backend or paid AI service      | No                                         |
| Internet after setup                  | Not required                               |
| Live translation                      | Bangla and English, both directions        |
| Better English                        | Yes                                        |
| Automatic meeting notes               | Bangla, English or both                    |
| Hardware selection                    | Automatic, with manual override            |
| Source code                           | Public on GitHub, Apache-2.0 recommended   |
| Build and test automation             | GitHub Actions free runners                |
| AI meeting agent                      | Later, in the B2 plan                      |

The open technical questions are listed as stage 1 tests in [DEVELOPMENT.md](DEVELOPMENT.md). The most important are Bangla recognition quality in real meetings, and which live features fit in memory on each computer.
