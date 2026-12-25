# MeetSync

MeetSync is a private AI meeting assistant for Mac and Windows. It:

- writes meeting notes in Bangla, English or both, each linked to the words that prove it
- **Better English:** you speak imperfect English or Bangla, and your client hears correct English
- shows and speaks what your client says in Bangla
- tells the other people in the meeting apart
- finds anything that was said, and collects your tasks from every meeting

AI runs on your own computer. There are no paid AI services, and your meetings are never uploaded.

**Status: early version (0.2).** It is ready to try, but not yet proven in real calls or on an NVIDIA card. See [what was measured](docs/decisions/0001-models-and-measurements.md), and check important notes yourself.

## Supported computers

- Mac with Apple silicon, macOS 15 or later
- Windows 11, with an NVIDIA graphics card recommended

## Install

Download the installer from [Releases](https://github.com/FlyToRakib/meetsync/releases). It is not signed yet:

- **Mac:** open MeetSync once, then allow it in System Settings → Privacy & Security.
- **Windows:** in the blue SmartScreen window, choose More info → Run anyway.

The first launch installs the engine, and each feature downloads its models once (about 4 to 5 GB). After that MeetSync works without internet.

Better English also needs a free virtual microphone: [BlackHole 2ch](https://existential.audio/blackhole/) on Mac or [VB-CABLE](https://vb-audio.com/Cable/) on Windows. Choose it as the microphone in your meeting app.

## Run from source

Install [Node.js 22](https://nodejs.org), [pnpm](https://pnpm.io/installation), [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Rust](https://rustup.rs). Then:

```bash
pnpm run setup
pnpm dev
```

## Documents

- [Product plan](docs/MeetSync.md)
- [Architecture](docs/ARCHITECTURE.md)
- [UI and UX](docs/UI-UX.md)
- [Development plan](docs/DEVELOPMENT.md)
- [Contributing](CONTRIBUTING.md), [security](SECURITY.md) and [privacy](PRIVACY.md)

## Licence

[Apache-2.0](LICENSE). Other software and the AI models [have their own licences](THIRD_PARTY.md).
