# local-transcribe reference

Loaded on demand from SKILL.md. Everything here runs on the user's computer.

## transcribe.py options

| Option | Values | Default | Meaning |
|---|---|---|---|
| `AUDIO` | path | (required) | Audio or video file. Any format PyAV (bundled FFmpeg) can decode; in a video only the first audio stream is used. |
| `--model` | `tiny`, `base`, `small`, `medium`, `turbo`, `large-v3` | `turbo` | Model folder under `models/`. |
| `--language` | `auto` or a code such as `tr`, `en` | `auto` | `auto` detects the language from the start of the audio. |
| `--device` | `auto`, `cpu`, `cuda` | `auto` | `auto` uses an NVIDIA GPU when CTranslate2 sees one and falls back to the CPU if it fails. |
| `--compute-type` | `auto`, `int8`, `float16`, `float32` | `auto` | `auto` is `int8` on the CPU and `float16` on a GPU. |
| `--format` | `txt`, `json`, `srt` | `txt` | `txt` has a header line and `[start → end] text` lines. |
| `--out` | folder | (none) | Write `<audio file name without its extension>.<format>` there instead of printing. Creates the folder if needed. Never overwrites. |
| `--duration` | (flag) | off | Print only `audio: MM:SS` (or `H:MM:SS`, or `unknown length`), read from the file's metadata without loading a model. |
| `--low-confidence` | 0 to 1 | `0.5` | Words below this probability are shown as `⟨word?⟩` in `txt`. |
| `--models-dir` | folder | `<data>/models` | Found from the environment's location when omitted. |

Fixed settings: voice activity detection on, beam size 5, word timestamps on.

## Exit codes

| Code | Meaning | What to do |
|---|---|---|
| 0 | Success | Read the output. |
| 1 | Unexpected internal error | Report it; suggest opening an issue with the message (never the audio). |
| 2 | Wrong usage | Fix the options. The message says which one. |
| 3 | Environment not installed | Run setup step 3 in SKILL.md, with consent. |
| 4 | Model not downloaded | Run the `model` setup step for that model, with consent. |
| 5 | Audio could not be read or decoded | Ask the user to check the file or convert it. |
| 6 | Requested device unavailable | Retry with `--device cpu`, or let the user fix the GPU setup. |

## setup_env.py

`python setup_env.py <command> --data-dir DIR`. Nothing is installed or downloaded without `--yes`.

| Command | Run with | Does |
|---|---|---|
| `env [--yes]` | Python 3.11, 3.12 or 3.13 | Creates `DIR/venv` and installs `requirements.lock` with `pip --require-hashes`, wheels only. |
| `model NAME... [--yes]` | the dry run with any Python; `--yes` with the environment's Python | Downloads each model into `DIR/models/NAME`, pinned to one Hugging Face commit. A model already in place is skipped and shown as already installed. |
| `check NAME` | the environment's Python | Loads the model and runs it on two seconds of silence. |

## Models

Download sizes are exact for the pinned commits (Hugging Face API, 2026-12-15).

| Model | Download |
|---|---|
| tiny | 78.2 MB |
| base | 147.9 MB |
| small | 486.2 MB |
| medium | 1.53 GB |
| turbo | 1.62 GB |
| large-v3 | 3.09 GB |

Measured speed and memory are in `docs/benchmarks.md` in the repository, with the conditions of
each measurement.

## Troubleshooting

- **Exit code 3 although setup ran:** the command used another Python. Use the environment's
  Python shown in SKILL.md.
- **GPU not used:** CTranslate2 needs the CUDA 12 cuBLAS and cuDNN 9 libraries (faster-whisper
  README). Without them `--device auto` falls back to the CPU and says so in the header.
- **Long recording:** use `--out` and run in the background; see SKILL.md step 4.
- **Wrong language detected:** pass `--language` explicitly.
