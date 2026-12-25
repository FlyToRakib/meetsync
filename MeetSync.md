MeetSync


# **Local AI Voice Translator — Project Plan**

## **1. Project overview**

Develop a professional, fully local desktop application that enables real-time, bidirectional voice translation during online meetings, voice calls and conversations.

The application will allow two people who speak different languages to communicate naturally without requiring either person to understand the other's language.

For example:

- Your client speaks English, and you hear Bangla.
- You speak Bangla, and your client hears English.
- Both translation pipelines operate independently and simultaneously.
- All AI processing happens locally on your computer.
- Your client does not need to install any additional software.

The application will work at the operating-system audio level, making it independent of individual communication platforms.

### **Core project principles**

| Principle           | Requirement                          |
| ------------------- | ------------------------------------ |
| Architecture        | Local-first desktop application      |
| AI processing       | Fully local                          |
| Translation         | Bidirectional, near real-time        |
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

## **3. AI model selection**

Since you will use this application for professional client meetings, I would make one improvement to our earlier model selection: **use IndicTrans2 as the primary translation model instead of NLLB-200.** IndicTrans2 supports Bangla and English and is available under the commercially permissive MIT license.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://openreview.net\&sz=32)

openreview\.net+1



| Purpose                               | Primary model                 | Alternative model        |
| ------------------------------------- | ----------------------------- | ------------------------ |
| Speech recognition                    | Faster-Whisper Large V3 Turbo | Whisper Large V3         |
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

### **Primary AI model resources**

| Model                  | Repository                                                                                         |
| ---------------------- | -------------------------------------------------------------------------------------------------- |
| Faster-Whisper         | [GitHub](https://github.com/SYSTRAN/faster-whisper?utm_source=chatgpt.com)                         |
| Whisper                | [GitHub](https://github.com/openai/whisper?utm_source=chatgpt.com)                                 |
| IndicTrans2            | [GitHub](https://github.com/AI4Bharat/IndicTrans2?utm_source=chatgpt.com)                          |
| Kokoro-82M             | [Hugging Face](https://huggingface.co/hexgrad/Kokoro-82M?utm_source=chatgpt.com)                   |
| Silero VAD             | [GitHub](https://github.com/snakers4/silero-vad?utm_source=chatgpt.com)                            |
| IndicF5                | [Hugging Face](https://huggingface.co/ai4bharat/IndicF5?utm_source=chatgpt.com)                    |
| Indic Tiny TTS Bengali | [Hugging Face](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-bengali?utm_source=chatgpt.com) |
| RNNoise                | [GitHub](https://github.com/xiph/rnnoise?utm_source=chatgpt.com)                                   |
| NLLB-200               | [Hugging Face](https://huggingface.co/facebook/nllb-200-distilled-600M?utm_source=chatgpt.com)     |
| SeamlessM4T v2         | [Hugging Face](https://huggingface.co/facebook/seamless-m4t-v2-large?utm_source=chatgpt.com)       |

NLLB-200 and SeamlessM4T should remain experimental alternatives because of their noncommercial licensing restrictions. BanglaBox must be validated for licensing, natural Bangladeshi pronunciation and inference speed before final adoption.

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

## **5. Desktop application UI structure**

**AI Voice Translator**

Dashboard

Live Session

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

Conversation history should be disabled by default or explicitly enabled by the user. Raw meeting audio should not be permanently stored by default.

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
│   │   └── tts/
│   ├── pipelines/
│   │   ├── incoming/
│   │   └── outgoing/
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
Test Faster-Whisper, IndicTrans2, Kokoro and candidate Bangla TTS models. Measure accuracy, speed, GPU memory and licensing suitability.

03

**Unidirectional translation**\
Implement English-to-Bangla speech translation and Bangla-to-English speech translation independently.

04

**Bidirectional real-time engine**\
Run both pipelines concurrently. Implement streaming, queues, interruption handling, echo prevention and automatic language detection.

05

**Desktop application**\
Build the Electron dashboard, settings, session controls, model manager, device manager and live transcript.

06

**Professional meeting features**\
Implement custom dictionaries, translation profiles, keyboard shortcuts, original audio monitoring and session export.

07

**Performance and reliability**\
Optimize latency, GPU usage, memory, audio quality, crash recovery and long-duration meeting stability.

08

**Production packaging**\
Build the Windows installer, package the Python runtime, verify model downloads and integrate audio driver setup.

09

**Advanced expansion**\
Develop a branded virtual audio driver, macOS support, additional languages and optional consent-based voice cloning.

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
| Speech recognition              | **Faster-Whisper Large V3 Turbo**    |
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

**Faster-Whisper Large V3 Turbo**

Speech recognition + language detection

**IndicTrans2 Distilled**

Bidirectional text translation

**Kokoro-82M**

English voice

**BanglaBox / Indic TTS**

Bangla voice

**Translated audio output**

Physical headphones or virtual microphone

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
| Automatic language detection          | Yes                                   |
| Manual language configuration         | Yes                                   |
| Universal meeting application support | Yes, where audio routing is supported |
| Internet required for AI inference    | No                                    |
| Recurring AI API cost                 | **$0**                                |

**The most important development decision is to build the audio routing and AI translation engine first, before building the professional desktop dashboard.**

Once we successfully demonstrate a real Google Meet conversation in which you speak Bangla and your client hears English, while your client speaks English and you hear Bangla, the core project is validated.

The remaining work will be optimization, reliability, user experience and production packaging. The main unresolved decisions are the final Bangla TTS model, measured real-time latency and virtual audio driver licensing and distribution.