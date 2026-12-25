# MeetSync

MeetSync is a local-first AI meeting assistant for Mac and Windows. It is being built to:

- write meeting notes in Bangla or English
- correct spoken English and say it in a clear voice
- translate live between Bangla and English

AI runs on your own computer. There are no paid AI services, and your meetings are not uploaded.

**Status: early development.** The app starts, checks your computer and tests your microphone. The features above are not available yet.

## Supported computers

- Mac with Apple silicon, macOS 15 or later
- Windows 11, with an NVIDIA graphics card recommended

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

[Apache-2.0](LICENSE). AI models have their own licences.
