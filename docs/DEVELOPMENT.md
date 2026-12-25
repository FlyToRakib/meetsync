# MeetSync Development Plan

Build order, coding standards, testing and GitHub automation. See [ARCHITECTURE.md](ARCHITECTURE.md) for the design.

## 1. Build order

Each stage ends with something that works on **both** the Mac and the RTX 3080 computer. The interface grows with each stage.

| Stage | Build | Finished when |
|---|---|---|
| **0. Foundation** | Repository, app shell, engine, audio helper, generated types, CI | The app starts on both systems, shows "Ready" and recovers when the engine is stopped. CI passes |
| **1. Proof** | Audio tests and model benchmarks | The questions in section 2 are answered with measurements |
| **2. Notes** → v0.1 | Capture, transcript, meeting library, notes in Bangla and English | A real 60-minute meeting produces correct notes on both computers |
| **3. Better English** → v0.2 | Virtual microphone, correction, English voice, bypass, mini window | A real call works using only corrected English |
| **4. Translation** → v0.3 | Bangla to English, English to Bangla, automatic mode | A real call works in both directions |
| **5. Release** → v1.0 | Speaker labels, accessibility, Bangla interface, signing, updates, long tests | All acceptance tests in [MeetSync.md](MeetSync.md) pass |

**Why this order:** Notes needs no virtual microphone and proves capture and recognition. Better English then adds live voice with fewer models than translation. Two-way translation is hardest, so it comes after the shared parts are stable.

The [meeting agent](MeetSync-B2-Meeting-Agent.md) starts after v1.0.

## 2. Stage 1 questions

Write a small, disposable test for each. Record the result in `docs/decisions/`.

| # | Question | If the answer is no |
|---|---|---|
| 1 | Can both systems capture Meet, Zoom and Teams without MeetSync's own voice? | Capture the full output device, or use a virtual cable |
| 2 | Can Windows lower the original voice without lowering the capture? | Voice-over, or a second cable |
| 3 | Does generated voice sound clear to the other person after the meeting app's noise removal? | Adjust the level, or tell the user which setting to change |
| 4 | Which Bangla recognizer is best on real meetings and mixed speech? | Collect consented samples and consider fine-tuning |
| 5 | Is correction accurate and fast enough with E2B or E4B? | Default to Review first |
| 6 | Which Bangla voice is natural and fast enough on each computer? | Captions by default |
| 7 | Which LLM writes trustworthy Bangla notes? | Extract facts in English, then translate |
| 8 | What are the real memory use and delay of each session type? | Change the profiles |

Benchmark set, kept outside the public repository unless every speaker agrees to publication:

- 60 minutes of consented speech: Bangla, English with a Bangladeshi accent, and mixed.
- 100 spoken English sentences with typical mistakes, plus correct versions.
- 100 sentences containing prices, dates, names and negatives.
- 10 meetings with notes written by a person.

## 3. Repository

```text
meetsync/
├── apps/desktop/          Electron and React
│   ├── src/main/          windows, tray, hotkeys, process supervision
│   ├── src/preload/       typed bridge
│   ├── src/renderer/      features/, components/, locales/
│   └── tests/
├── engine/                Python
│   ├── meetsync/
│   │   ├── api/           HTTP, WebSocket, message models
│   │   ├── session/       session state and pipeline
│   │   ├── speech/        detection, recognition, voice
│   │   ├── language/      translation, correction, value checks
│   │   ├── notes/         extraction, checking, export
│   │   ├── models/        manifest, downloads, hardware
│   │   └── storage/       database, migrations, jobs
│   └── tests/
├── audio-helper/          Rust
├── contracts/             generated schema and TypeScript types
├── benchmarks/
├── docs/decisions/        one short page per important decision
└── .github/
```

## 4. Tools

| Area | Choice |
|---|---|
| Desktop | Electron, React, TypeScript, Vite, Tailwind, shadcn/ui |
| Interface state | Zustand for live state, TanStack Query for engine data |
| Engine | Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Audio helper | Rust stable, `cpal`, native Core Audio and WASAPI capture, WebRTC echo cancellation |
| Packages | pnpm, uv, Cargo, all with committed lock files |
| Packaging | electron-builder and electron-updater |

Python 3.12 is chosen because Kokoro does not currently support 3.13.

## 5. Coding standards

| Language | Format and lint | Types | Tests |
|---|---|---|---|
| TypeScript | Prettier, ESLint | `strict`, no `any` without a reason | Vitest, Playwright |
| Python | Ruff | Pyright strict in our code | Pytest |
| Rust | rustfmt, Clippy with warnings as errors | — | cargo test |

- Organize by feature. Keep functions short and names clear.
- Comments explain why, not what.
- Handle errors where a decision can be made. Never ignore one silently.
- Give each error a stable code; the interface turns it into a clear message.
- No blocking work in the async engine loop. No memory allocation, locks or file access in an audio callback.
- Every queue has a maximum size and a defined behaviour when full.
- All interface text goes in the language files.
- Add a dependency only when it saves real work, is maintained and has a compatible licence.
- Measure before optimizing. A performance change includes before and after numbers.

## 6. Testing

| Level | Covers | Runs |
|---|---|---|
| Unit | Rules, value checks, queues, state changes | Every pull request |
| Integration | Engine with small fake models, database, downloads, crashes | Every pull request |
| Audio | WAV files instead of devices: loops, drift, device loss | Every pull request |
| App | Playwright: setup, session, notes, errors, accessibility | Every pull request, Mac and Windows |
| Install | Install, open, update and remove the packaged app | Each release |
| Real AI | Accuracy, memory and delay with the real models | By hand on the M4 and RTX 3080 before each release |
| Real meetings | Meet, Zoom and Teams checklist | By hand before each release |

GitHub's free runners have no GPU, so CI cannot prove real AI speed. `benchmarks/run` produces a results file on each test computer, and a release needs both files.

Do not connect the personal computers to the public repository as self-hosted runners. A pull request from a stranger could run code on them.

## 7. GitHub

### Automation

| Workflow | Runs on | Does |
|---|---|---|
| `ci.yml` | Pull requests and `main` | Lint, types, tests and build on Ubuntu, macOS and Windows; generated types and licence check |
| `security.yml` | Pull requests and weekly | CodeQL, dependency review and secret scan |
| `release.yml` | Version tag | Build, test, sign, checksums and a draft release |

- Standard GitHub runners are free for public repositories. GPU and larger runners are not used.
- Run the language jobs in parallel, cache packages and cancel outdated runs. Target: under 10 minutes.
- Pin actions to a full commit, and give each workflow the least access it needs.
- Never give secrets to pull requests from forks.
- Dependabot opens grouped weekly updates.

### Working rules

- `main` is protected and always works. Use short branches, pull requests, passing checks and squash merge.
- Commit titles follow Conventional Commits, such as `feat: add notes export`.
- Versions follow SemVer, with a changelog written for users.
- Commits are authored by the people responsible for them. Do not add automated tool credits, co-author lines or "generated by" text to commits, pull requests, code or documents.

### Files for a public project

`README`, `LICENSE`, `CONTRIBUTING`, `CODE_OF_CONDUCT`, `SECURITY`, `PRIVACY`, `THIRD_PARTY_NOTICES`, `CHANGELOG`, and issue and pull request templates.

### Licence

Recommended: **Apache-2.0**. It allows free use and includes patent protection. It has these effects:

- GPL code cannot be included. This excludes eSpeak NG, current Piper and BlackHole's source from the app. Kokoro can use eSpeak for unknown words, so stage 1 must check its quality without it.
- Models keep their own licences, listed in the app and in `THIRD_PARTY_NOTICES`.
- NLLB-200 and SeamlessM4T are not shipped, because of their non-commercial licences.

### Signing

| System | Without signing | Plan |
|---|---|---|
| Mac | Users must approve the app in System Settings, and automatic updates do not work | Apple Developer Program, a paid yearly membership |
| Windows | SmartScreen may warn users | Apply to SignPath Foundation, which is free for accepted open source projects |

Unsigned builds are acceptable for early testers up to v0.3. Signing is required for v1.0.

## 8. Definition of done

- It works on Mac and Windows.
- Its edge cases in [ARCHITECTURE.md](ARCHITECTURE.md) are handled and tested.
- Errors have a clear message and a next step.
- No speech or personal data appears in logs.
- Text, documents and changelog are updated.
- CI passes and delay or memory has not become worse.

## 9. Main risks

| Risk | Effect | Response |
|---|---|---|
| Bangla recognition is weak in real meetings | Poor notes and translation | Test first; show uncertainty; allow corrections |
| Two-way voice does not fit in 16 GB or 10 GB | Mac or PC cannot run every feature live | Captions for one direction |
| Correction changes the meaning | Wrong message to a client | Value checks, original sentence as fallback, Review first |
| Bangla voice is slow or unnatural | Unpleasant to hear | Lighter voice or captions |
| Virtual microphone setup is confusing | Users give up | Notes works without it; guided setup and test |
| Model or library changes | Broken installs | Fixed versions and our own converted copies |

## 10. Stage 0 task list

Each item is one pull request.

1. Add the licence, public project files, `.gitignore` and `.editorconfig`.
2. Create the desktop app with lint, types, tests and secure defaults.
3. Create the engine with a health check, token and typed messages.
4. Create the audio helper with device listing and a level meter.
5. Generate TypeScript types from the engine's messages, with a CI check.
6. Start, watch and restart the engine and helper from Electron.
7. Detect the hardware and show the result.
8. Add the database, first migration and backup.
9. Build the navigation, themes, English and Bangla text setup, and Home screen.
10. Add the CI, security and draft release workflows.

## 11. Decisions for the project owner

| Decision | Recommendation | Needed by |
|---|---|---|
| Licence | Apache-2.0 | Stage 0 |
| RTX 3080 memory: 10 GB or 12 GB | Check in Task Manager | Stage 1 |
| Consented test recordings | At least 60 minutes | Stage 1 |
| Apple Developer membership | Join before the public release | v1.0 |
