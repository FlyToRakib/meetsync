# Contributing

Thank you for helping. For anything larger than a small fix, open an issue first so we can agree on the approach.

## Set up

Follow "Run from source" in the [README](README.md).

## Before a pull request

```bash
pnpm format
pnpm lint
pnpm typecheck
pnpm test
pnpm build
pnpm test:e2e
```

In `engine`, run `uv run ruff format .`, `uv run ruff check .`, `uv run pyright` and `uv run pytest`.
In `audio-helper`, run `cargo fmt`, `cargo clippy --all-targets` and `cargo test`.

After changing `engine/meetsync/api/messages.py`, run `pnpm contracts` and commit the result.

## Rules

- Follow the standards in the [development plan](docs/DEVELOPMENT.md).
- Use a title such as `feat: add notes export` or `fix: keep the microphone choice`.
- Commits name only the people responsible for them. Do not add tool credits or generated co-author lines.
- Never commit recordings, transcripts, models or personal data.
- Contributions are accepted under Apache-2.0.
