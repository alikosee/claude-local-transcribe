# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- README: how to update the plugin, and how to install it from a terminal where `/plugin` is not
  available, as in the VS Code extension.

## [1.0.2] - 2026-12-16

### Fixed

- Transcription failed on Python 3.12 and 3.13 with `TypeError: open() got an unexpected keyword
  argument 'metadata_errors'`. `requirements.lock` installed PyAV 19.1.0 there, and PyAV 19.0.0
  removed an argument that faster-whisper 1.2.1 passes to `av.open()`. The lock now pins PyAV
  18.1.1 for every supported Python. To repair an existing installation, run the setup step for
  the environment again; the downloaded models are kept.

### Changed

- CI decodes an audio file with the installed environment on every platform and Python version,
  not only installs it.
- CI runs on macOS (macos-26, arm64) again: unit tests and installation from the lock file pass.

## [1.0.1] - 2026-12-16

### Added

- Video files are now tested and documented. They already worked in 1.0.0: the speech in a video's
  first audio stream is transcribed and the picture is ignored. Tested on Windows with MP4
  (H.264/AAC) and WebM (VP9/Opus).

### Fixed

- A file with no audio stream, such as a video without sound, now ends with exit code 5 before a
  model is loaded, instead of exit code 1.

## [1.0.0] - 2026-12-16

### Added

- `/transcribe` skill: transcribes a local audio file with faster-whisper 1.2.1, offline after
  setup, and marks low-confidence words as `⟨…?⟩`.
- Default model `turbo` (large-v3-turbo), chosen from CPU measurements on Turkish speech
  (`docs/benchmarks.md`).
- `--duration` prints a recording's length without loading a model, so long recordings run in
  the background.
- Output formats `txt`, `json` and `srt`; `--out` writes a file instead of printing and never
  overwrites.
- `--device auto` uses an NVIDIA GPU when it works and falls back to the CPU otherwise.
- Setup script with `env`, `model` and `check` steps. Nothing is installed or downloaded without
  `--yes`.
- `requirements.lock` with SHA-256 hashes for Windows x64, macOS arm64 and Linux x64 on
  Python 3.11–3.13. Six models pinned to Hugging Face commits.
- Privacy tests: no path or file name in output or errors, no network calls while transcribing.
- CI: lint, unit tests on Windows and Linux, plugin validation, lock installation on Windows and
  Linux with three Python versions. macOS jobs are paused until a macOS runner is available.

[Unreleased]: https://github.com/alikosee/claude-local-transcribe/compare/v1.0.2...HEAD
[1.0.2]: https://github.com/alikosee/claude-local-transcribe/releases/tag/v1.0.2
[1.0.1]: https://github.com/alikosee/claude-local-transcribe/releases/tag/v1.0.1
[1.0.0]: https://github.com/alikosee/claude-local-transcribe/releases/tag/v1.0.0
