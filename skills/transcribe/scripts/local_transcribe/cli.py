"""Command line for transcribe.py. See skills/transcribe/reference.md for the user guide."""

from __future__ import annotations

import argparse
import io
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from .engine import (
    Backend,
    FasterWhisperBackend,
    default_models_dir,
    probe_duration,
    transcribe_file,
)
from .errors import ExitCode, TranscribeError
from .render import FORMATS, format_duration, render

MODEL_NAMES: tuple[str, ...] = ("tiny", "base", "small", "medium", "turbo", "large-v3")
DEFAULT_MODEL = "turbo"
DEVICES: tuple[str, ...] = ("auto", "cpu", "cuda")
COMPUTE_TYPES: tuple[str, ...] = ("auto", "int8", "float16", "float32")

# Set before faster-whisper (and through it huggingface_hub) is imported: the hub reads them at
# import time. Models are loaded from a local folder, so the hub is never needed while transcribing.
OFFLINE_ENV: dict[str, str] = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "HF_HUB_DISABLE_PROGRESS_BARS": "1",
}

REDACTED = "<arg>"


class _UsageError(Exception):
    pass


class _HelpShown(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    """An ArgumentParser that raises instead of exiting and writes help to a given stream."""

    def __init__(self, *args, out: TextIO, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._out = out

    def error(self, message: str) -> None:  # type: ignore[override]
        raise _UsageError(message)

    def exit(self, status: int = 0, message: str | None = None) -> None:  # type: ignore[override]
        if message:
            self._out.write(message)
        raise _HelpShown

    def _print_message(self, message: str, file: TextIO | None = None) -> None:
        if message:
            self._out.write(message)


def build_parser(out: TextIO | None = None) -> argparse.ArgumentParser:
    parser = _Parser(
        prog="transcribe.py",
        description="Transcribe a local audio file to text, offline, with faster-whisper.",
        out=out or sys.stdout,
        allow_abbrev=False,
    )
    parser.add_argument("audio", metavar="AUDIO", help="audio file to transcribe")
    parser.add_argument("--model", choices=MODEL_NAMES, default=DEFAULT_MODEL)
    parser.add_argument(
        "--language", default="auto", help="language code such as tr or en, or auto"
    )
    parser.add_argument("--device", choices=DEVICES, default="auto")
    parser.add_argument("--compute-type", choices=COMPUTE_TYPES, default="auto")
    parser.add_argument("--format", choices=FORMATS, default="txt")
    parser.add_argument(
        "--out", type=Path, metavar="DIR", help="write a file here instead of stdout"
    )
    parser.add_argument(
        "--low-confidence",
        type=float,
        default=0.5,
        metavar="FLOAT",
        help="mark words below this probability as ⟨word?⟩ (0 to 1)",
    )
    parser.add_argument(
        "--models-dir",
        type=Path,
        metavar="DIR",
        help="folder holding one sub-folder per model (default: <data>/models beside the venv)",
    )
    parser.add_argument(
        "--duration",
        action="store_true",
        help="print only the recording's length, without loading a model",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    backend: Backend | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    os.environ.update(OFFLINE_ENV)
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    use_utf8(stdout)
    use_utf8(stderr)
    args_list = list(sys.argv[1:] if argv is None else argv)
    try:
        return _run(args_list, backend, stdout)
    except _HelpShown:
        return int(ExitCode.OK)
    except _UsageError as exc:
        stderr.write(f"error: {_redact(str(exc))} (see --help)\n")
        return int(ExitCode.USAGE)
    except TranscribeError as exc:
        stderr.write(f"error: {exc.message}\n")
        return int(exc.code)
    except Exception as exc:  # never print a traceback: it can carry the audio path
        stderr.write(f"error: unexpected internal error ({type(exc).__name__})\n")
        return int(ExitCode.INTERNAL)


def _run(argv: list[str], backend: Backend | None, stdout: TextIO) -> int:
    args = build_parser(stdout).parse_args(argv)
    if args.duration:
        seconds = probe_duration(Path(args.audio), backend or FasterWhisperBackend())
        length = "unknown length" if seconds is None else format_duration(seconds)
        stdout.write(f"audio: {length}\n")
        stdout.flush()
        return int(ExitCode.OK)
    if not 0.0 <= args.low_confidence <= 1.0:
        raise TranscribeError(ExitCode.USAGE, "--low-confidence must be between 0 and 1")
    models_dir = args.models_dir or default_models_dir()
    if models_dir is None:
        raise TranscribeError(ExitCode.USAGE, "no models directory found; pass --models-dir DIR")
    audio = Path(args.audio)
    out_file = None
    if args.out is not None:
        if args.out.exists() and not args.out.is_dir():
            raise TranscribeError(ExitCode.USAGE, "the --out path is not a directory")
        out_file = args.out / f"{audio.stem}.{args.format}"
        if out_file.exists():
            raise _file_exists()

    transcript = transcribe_file(
        audio,
        model=args.model,
        models_dir=models_dir,
        language=None if args.language == "auto" else args.language,
        device=args.device,
        compute_type=args.compute_type,
        backend=backend or FasterWhisperBackend(),
    )
    text = render(transcript, args.format, args.low_confidence)

    if out_file is None:
        stdout.write(text)
    else:
        try:
            out_file.parent.mkdir(parents=True, exist_ok=True)
            with open(out_file, "x", encoding="utf-8", newline="\n") as f:
                f.write(text)
        except FileExistsError:
            raise _file_exists() from None
        stdout.write(f"wrote: 1 {args.format} file to the output directory\n")
    stdout.flush()
    return int(ExitCode.OK)


def _file_exists() -> TranscribeError:
    return TranscribeError(
        ExitCode.USAGE, "the output file already exists; choose another --out directory"
    )


def use_utf8(stream: TextIO) -> None:
    """Windows consoles use a legacy code page that cannot encode → ⟨ ⟩ or Turkish letters."""
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is None:
        return
    try:
        reconfigure(encoding="utf-8")
    except (ValueError, io.UnsupportedOperation):
        pass


CHOICES: dict[str, tuple[str, ...]] = {
    "--model": MODEL_NAMES,
    "--device": DEVICES,
    "--compute-type": COMPUTE_TYPES,
    "--format": FORMATS,
}
_SAFE_DETAILS = ("expected one argument",)
_ARGUMENT = re.compile(r"argument (--[a-z-]+|AUDIO): (.*)\Z", re.DOTALL)


def _redact(message: str) -> str:
    """Rebuild an argparse message from parts that cannot hold a user value; a value may be a path.

    argparse quotes offending values in several ways (plain, repr(), double quotes) and repeats
    whole tokens such as "--model=VALUE", so masking them is fragile. Instead the message keeps
    only the option name and, for a choice, the allowed values.
    """
    if message.startswith("the following arguments are required:"):
        return message
    if message.startswith("unrecognized arguments:"):
        return f"unrecognized arguments: {REDACTED}"
    match = _ARGUMENT.match(message)
    if match is None:
        return "invalid command line"
    option, detail = match.groups()
    if detail in _SAFE_DETAILS:
        return message
    if option in CHOICES:
        return f"argument {option}: invalid choice (choose from {', '.join(CHOICES[option])})"
    return f"argument {option}: invalid value"
