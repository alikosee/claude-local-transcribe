# local-transcribe

[![test](https://github.com/alikosee/claude-local-transcribe/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/alikosee/claude-local-transcribe/actions/workflows/test.yml)

A Claude Code plugin that transcribes audio files on your own computer with
[faster-whisper](https://github.com/SYSTRAN/faster-whisper). After a one-time setup it works
fully offline: **your audio never leaves your machine.**

Claude Code cannot listen to audio. This plugin turns a recording into text locally, so Claude can
read it and tell you what was said, and it marks the words it is unsure about instead of guessing.

[Türkçe](README.tr.md)

## Install

In Claude Code:

```
/plugin marketplace add alikosee/claude-local-transcribe
/plugin install local-transcribe@local-transcribe
```

With Claude Code 2.1.275 or later, one step also works:
`/plugin install local-transcribe --marketplace alikosee/claude-local-transcribe`.

Where `/plugin` is not available, as in the VS Code extension, run the same steps in a terminal:

```
claude plugin marketplace add alikosee/claude-local-transcribe
claude plugin install local-transcribe@local-transcribe
```

The plugin itself contains no model and no Python packages. The first time you use it, Claude
shows exactly what would be installed and downloaded, with sizes, and waits for your yes.

### Update

In a terminal:

```
claude plugin marketplace update local-transcribe
claude plugin update local-transcribe@local-transcribe
```

Then restart Claude Code. The plugin's data folder, with the environment and the models, is kept.
When a release changes the Python packages (the [changelog](CHANGELOG.md) says so, as for 1.0.2),
ask Claude to run the environment setup again with `--yes`; no model is downloaded again.

## Use

```
/local-transcribe:transcribe meeting.mp3
/transcribe interview.wav --language tr
/transcribe lecture.wav --model large-v3 --format srt --out ./subtitles
```

A video file works too: the speech in its sound track is transcribed and the picture is ignored
(tested on Windows with MP4 and WebM).

`/transcribe` works as a short form when no other command has that name. Claude runs the
transcription, summarizes what was said, and lists the uncertain passages separately. Output
looks like this:

```
# language: tr (0.98) · model: turbo · device: cpu/int8 · audio: 00:42 · elapsed: 00:31
[00:00.0 → 00:05.2] Bu değer standart olsun ve ayarlanabilir olsun.
[00:05.2 → 00:09.8] Sınır ⟨sıfır nokta yirmi iki?⟩ milimetre.
```

`⟨…?⟩` marks words heard with low confidence (below `--low-confidence`, default 0.5).
All options and exit codes are in [skills/transcribe/reference.md](skills/transcribe/reference.md).

The skill runs only when you call it (`disable-model-invocation: true`); Claude never starts it on
its own.

The transcription command runs without a permission prompt: the skill allows exactly that
command, run with Claude Code's Bash tool. Setup commands always ask. This was tested on Windows
with Git Bash installed. Without Git Bash, Claude Code on Windows has no Bash tool (Claude Code
documentation, "Tools reference"), so expect a prompt for each transcription.

## Requirements

| | Minimum | Notes |
|---|---|---|
| Operating system | Windows x64, macOS on Apple Silicon (14 or later), Linux x64 | On macOS only the CI checks run so far (see below). Intel Macs are not supported: onnxruntime publishes no macOS x86_64 wheel after 1.23.2. |
| Python | 3.11, 3.12 or 3.13 | Used once to create a separate environment. Your own Python is not changed. |
| Disk | Environment about 330 MB, plus the model | Environment measured on Windows x64 with Python 3.11: 329.4 MB. |
| GPU | Not needed | See [GPU](#gpu). |
| FFmpeg | Not needed | PyAV bundles it. |

### What is tested

| Platform | What is tested |
|---|---|
| Windows x64, Python 3.11 | Unit tests, installation from the lock file, and transcription with real models (small, turbo, large-v3) on the CPU |
| Windows x64, Linux x64, macOS arm64 with Python 3.11 | Unit tests in CI |
| Windows x64, Linux x64, macOS arm64 with Python 3.11, 3.12, 3.13 | Installation from the lock file, and decoding an audio file with it, in CI |

Transcription with real models has been run only on Windows. Other combinations install the same
pinned packages, but their model runs are untested.

## Models

| Model | Download | Notes |
|---|---|---|
| tiny | 78.2 MB | |
| base | 147.9 MB | |
| small | 486.2 MB | |
| medium | 1.53 GB | |
| turbo | 1.62 GB | Default. large-v3-turbo |
| large-v3 | 3.09 GB | |

Sizes are exact: each model is pinned to one Hugging Face commit. Speed and memory on a real
recording are in [Performance](#performance).

## Performance

One 01:13 Turkish speech recording on the CPU (`int8`), AMD Ryzen 7 7800X3D, Windows 11,
faster-whisper 1.2.1:

| Model | Transcribe | RTF | Peak RAM |
|---|---|---|---|
| small | 13.3 s | 0.18 | 726 MB |
| turbo | 17.2 s | 0.24 | 1,969 MB |
| large-v3 | 46.6 s | 0.64 | 3,428 MB |

RTF is transcribe time divided by audio length; below 1 is faster than real time. Times exclude
loading the model (1–6 s). One recording on one machine: your numbers will differ. Full conditions
are in [docs/benchmarks.md](docs/benchmarks.md).

## GPU

`--device auto` uses an NVIDIA GPU when CTranslate2 can run on it and otherwise falls back to the
CPU, saying so in the header line. CTranslate2 needs the CUDA 12 cuBLAS library and cuDNN 9
(faster-whisper README). On Windows the CTranslate2 wheel ships cuDNN but not cuBLAS, so
`cublas64_12.dll` must come from an NVIDIA CUDA 12 installation.

GPU transcription is **untested**. It was tried on an RTX 5070 Ti under Windows; without
`cublas64_12.dll` CTranslate2 stops with "Library cublas64_12.dll is not found", and the plugin
fell back to the CPU as designed.

## Privacy and security

| Rule | How it is enforced |
|---|---|
| Audio stays on your computer | The transcription code makes no network calls. A test blocks Python's network calls and transcribes anyway. |
| Offline after setup | Models load from a local folder. `HF_HUB_OFFLINE=1` is set while transcribing. |
| No telemetry | `HF_HUB_DISABLE_TELEMETRY=1`. |
| No file names or paths in output | Output and error messages never contain them (`tests/test_privacy.py`). |
| Pinned supply chain | Packages are installed only from `requirements.lock`, with SHA-256 hashes. Models are pinned to commits. |
| Nothing runs by itself | `disable-model-invocation: true`. Setup never installs anything without `--yes`. |
| No temporary files | Nothing is written to disk unless you pass `--out`. |

The audio never leaves your computer. The transcript is different: Claude reads it to answer you,
so the transcript, and the command line with the file's path, become
part of the Claude Code conversation like any other text Claude reads.

The setup step is the only one that uses the network: it downloads packages from PyPI and the
model from Hugging Face. See [SECURITY.md](SECURITY.md) to report a vulnerability.

## Where things are stored

Everything the plugin installs lives in its data folder, `~/.claude/plugins/data/<plugin id>/`:
`venv/` for the environment and `models/<name>/` for the models. By default Claude Code deletes
this folder when you uninstall the plugin from the last place it is installed (Claude Code
documentation, plugins reference). pip and Hugging Face may also keep their usual download caches
and logs in your user folder.

## Troubleshooting

| Problem | What to do |
|---|---|
| Exit code 3 (environment not installed) | Let Claude run the setup, or run `setup_env.py env` (see reference.md). |
| Exit code 4 (model not downloaded) | Run `setup_env.py model <name>`. |
| Exit code 5 (audio unreadable) | Check the file plays; convert it to WAV or MP3. |
| Exit code 6 (device unavailable) | Use `--device cpu`, or install CUDA 12 cuBLAS (see GPU). |
| Long recording cut off | Use `--out <folder>`; Claude then reads the file. |
| Permission prompt for the transcription command | Claude ran it with PowerShell or joined another command to it. Allow it once, or ask Claude to run it on its own with the Bash tool. |
| Wrong language | Pass `--language`, for example `--language tr`. |
| `TypeError: open() got an unexpected keyword argument 'metadata_errors'` | Fixed in 1.0.2 (Python 3.12 and 3.13). Update the plugin, then run the environment setup again; the models are kept. |

## Development

```
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r requirements-dev.lock
.venv\Scripts\python -m pytest
.venv\Scripts\ruff check .
claude plugin validate . --strict
```

Tests with real models (Windows; the test speech is synthesized with Windows' System.Speech):
set up a data folder with `setup_env.py env` and `setup_env.py model small` using
`--data-dir .data`, then in PowerShell run
`$env:LT_DATA_DIR = ".data"; .venv\Scripts\python -m pytest -m integration`.

### Updating dependencies

`requirements.lock` is generated from the lock-only project in `tools/lock/` with
[uv](https://docs.astral.sh/uv/), which resolves for all supported platforms at once:

```
uv lock --project tools/lock --no-python-downloads --exclude-newer <RFC 3339 time>
uv export --project tools/lock --format requirements-txt --no-emit-project --frozen -o requirements.lock
```

## License and acknowledgements

MIT, see [LICENSE](LICENSE).

Built on [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT),
[CTranslate2](https://github.com/OpenNMT/CTranslate2) (MIT),
[PyAV](https://github.com/PyAV-Org/PyAV) (BSD-3-Clause) and OpenAI's
[Whisper](https://github.com/openai/whisper) models (MIT), in the CTranslate2 conversions published
by Systran and, for turbo, by dropbox-dash on Hugging Face.
