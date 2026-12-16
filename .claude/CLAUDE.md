# claude-local-transcribe

A Claude Code plugin (`local-transcribe`) with one skill, `/transcribe`. It turns a local audio file into text on the user's own
computer with faster-whisper. After setup it works fully offline. The repository is public, so code, docs and
tests must be release quality.

## Source of truth

- `docs/design.md` is the single source of truth: scope, architecture, decisions (§10), acceptance criteria (§11).
  Read the relevant sections before any task.
- When a decision is made or a value is measured, update `docs/design.md` in the same change.
- Current phase: **1.0.2 is on `main`** (plan `docs/plans/2026-12-15-v1-implementation.md` is done; review in
  `docs/review-1.0.0.md`; 1.0.1 adds video tests and exit code 5 for files without sound; 1.0.2 pins PyAV below
  19 for Python 3.12 and 3.13). The repository is public and CI passes on Windows, Ubuntu and macOS
  (`docs/design.md` §10).

## Workflow

1. Design → plan → maintainer approval → implementation with TDD → independent final review.
2. Do not write the plan until the maintainer says "başla". Do not write code or install anything until the plan
   is approved.
3. TDD: write a failing test first, watch it fail, then write the code that makes it pass.
4. Ask only when the answer changes what you do next. Otherwise follow the design and say what you chose.

## Facts and numbers

- Work only from verified information. Do not invent versions, sizes, speeds, flags or API behaviour.
- Every number needs a source: a page that was read (URL and date), or a measurement on the development machine.
- Write a measurement with its conditions: machine, audio length, language, model, device, compute type.
- Keep "verified" and "to be measured" apart, as `docs/design.md` §3 and §4 do. An unmeasured value never goes into
  the README, the docs or the code as fact.
- Do not call a platform or GPU "supported" until it has been tested.

## Installs and downloads

- Install or download nothing without the maintainer's explicit approval. This covers Python packages, programs,
  models and tools. First propose what, from where, which version and how large; then wait.
- Runtime dependencies are installed only from `requirements.lock`, with hashes (`pip install --require-hashes`).
- Do not use the Claude API or any paid or cloud service.

## Privacy and security

- Audio, transcripts and file names never leave the machine. The transcription path makes no network calls.
- Output and error messages never contain the audio file's path or name.
- The maintainer's recordings, transcripts, name and email never go into the repository, tests, fixtures or logs.
- Test audio is synthesized or publicly licensed; record its source and licence next to it.
- The skill runs only when the user calls it: keep `disable-model-invocation: true` in `SKILL.md`.
- Any change to these rules needs a matching test (see `docs/design.md` §6 and §7).

## Git

- Commit and push only when the maintainer asks. Do not change git config, remotes or repository visibility.
- Commit messages are in Turkish and end with:
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`
- Never commit secrets, audio recordings or `CLAUDE.local.md`.

## Files and style

- New files are UTF-8 without BOM, with LF line endings. Keep the existing line endings of files you edit.
- `README.md` and code are in English; `README.tr.md` is in Turkish; `docs/design.md` is in Turkish.
- The plugin writes data (virtual environment, models) only under `${CLAUDE_PLUGIN_DATA}`, never under
  `${CLAUDE_PLUGIN_ROOT}`.
- Keep `SKILL.md` short (under 150 lines); details go in `reference.md`.

## Commands (Windows, from the repository root)

- Unit tests: `.venv\Scripts\python -m pytest`
- Lint and format: `.venv\Scripts\ruff check .` and `.venv\Scripts\ruff format --check .`
- Tests with real models: `$env:LT_DATA_DIR = ".data"; .venv\Scripts\python -m pytest -m integration`
- Plugin check: `claude plugin validate . --strict` (the git-ignored `CLAUDE.local.md` adds one local warning;
  run it on a clean copy of the tracked files to see the CI result)
- Runtime lock: see README.md, "Updating dependencies". Never edit `requirements.lock` by hand.
