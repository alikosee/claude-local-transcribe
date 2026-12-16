"""Setup: create the runtime environment, download models, check a model runs.

Nothing is installed or downloaded without --yes; without it each step only says what it would do.
The env step runs with any Python 3.11-3.13 and uses only the standard library. The model and check
steps run with the Python of the environment the env step created.

Layout under --data-dir (in the plugin, ${CLAUDE_PLUGIN_DATA}):
    venv/            the environment, installed only from requirements.lock with --require-hashes
    models/<name>/   one folder per model
"""

from __future__ import annotations

import argparse
import io
import os
import subprocess
import sys
import wave
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from .cli import use_utf8
from .engine import Backend, FasterWhisperBackend, model_path
from .errors import ExitCode, TranscribeError
from .models import ALLOW_PATTERNS, MODELS, human_size

LOCK_FILE = Path(__file__).resolve().parents[4] / "requirements.lock"
SUPPORTED_PYTHON: tuple[tuple[int, int], ...] = ((3, 11), (3, 12), (3, 13))
SAMPLE_RATE = 16_000

Runner = Callable[[Sequence[str]], int]


# docs/design.md §4 (3), 2026-12-15: PyPI wheel sizes for the lock, and the venv on disk after
# installation. Other platforms and Python versions install different wheels.
ENV_SIZE = (
    "about 92.4 MB to download and 329.4 MB installed "
    "(measured on Windows x64 with Python 3.11; other systems differ)"
)


def python_version() -> tuple[int, int]:
    return sys.version_info[:2]


def venv_python(data_dir: Path, *, windows: bool | None = None) -> Path:
    if windows is None:
        windows = os.name == "nt"
    if windows:
        return data_dir / "venv" / "Scripts" / "python.exe"
    return data_dir / "venv" / "bin" / "python"


def lock_requirements(lock: Path = LOCK_FILE) -> list[str]:
    """The requirement lines of the lock, without hashes or line continuations."""
    lines = []
    for line in lock.read_text(encoding="utf-8").splitlines():
        if line and not line[0].isspace() and not line.startswith("#"):
            lines.append(line.rstrip(" \\"))
    return lines


def main(
    argv: Sequence[str] | None = None,
    *,
    runner: Runner = subprocess.call,
    downloader: Callable[..., str] | None = None,
    backend: Backend | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    use_utf8(stdout)
    use_utf8(stderr)
    parser = _parser()
    try:
        args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
    except SystemExit as exc:
        return int(ExitCode.USAGE) if exc.code else int(ExitCode.OK)
    data_dir = args.data_dir.resolve()
    try:
        if args.command == "env":
            return _env(data_dir, args.yes, runner, stdout)
        if args.command == "model":
            return _model(data_dir, args.names, args.yes, downloader, stdout)
        return _check(data_dir, args.name, backend or FasterWhisperBackend(), stdout)
    except TranscribeError as exc:
        stderr.write(f"error: {exc.message}\n")
        return int(exc.code)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="setup_env.py",
        description="Set up local-transcribe. Nothing is installed or downloaded without --yes.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    env = sub.add_parser("env", help="create the environment from requirements.lock")
    env.add_argument("--yes", action="store_true", help="really install")

    model = sub.add_parser("model", help="download models, pinned to a commit")
    model.add_argument("names", nargs="+", choices=list(MODELS), metavar="NAME")
    model.add_argument("--yes", action="store_true", help="really download")

    check = sub.add_parser("check", help="load a model and run it on two seconds of silence")
    check.add_argument("name", choices=list(MODELS), metavar="NAME")

    for p in (env, model, check):
        p.add_argument("--data-dir", type=Path, required=True, metavar="DIR")
    return parser


def _env(data_dir: Path, yes: bool, runner: Runner, out: TextIO) -> int:
    version = python_version()
    if version not in SUPPORTED_PYTHON:
        raise TranscribeError(
            ExitCode.USAGE,
            f"Python 3.11, 3.12 or 3.13 is required; this is {version[0]}.{version[1]}",
        )
    target = data_dir / "venv"
    if not yes:
        out.write("Runtime environment (dry run: nothing is installed)\n")
        out.write(f"  python: {version[0]}.{version[1]}\n")
        out.write(f"  target: {target}\n")
        out.write(f"  size: {ENV_SIZE}\n")
        out.write("  packages (from requirements.lock, sha256-checked, wheels only):\n")
        for line in lock_requirements():
            out.write(f"    {line}\n")
        out.write("Run again with --yes to install.\n")
        return int(ExitCode.OK)

    python = str(venv_python(data_dir))
    steps = [
        ("create the environment", [sys.executable, "-m", "venv", str(target)]),
        (
            "install packages",
            [
                python,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--require-hashes",
                "--only-binary",
                ":all:",
                "-r",
                str(LOCK_FILE),
            ],
        ),
        (
            "import faster-whisper",
            [
                python,
                "-c",
                "import faster_whisper; print('faster-whisper', faster_whisper.__version__)",
            ],
        ),
    ]
    for label, cmd in steps:
        out.write(f"-> {label}\n")
        out.flush()
        code = runner(cmd)
        if code != 0:
            raise TranscribeError(ExitCode.INTERNAL, f"could not {label} (exit code {code})")
    out.write(f"ok: environment ready in {target}\n")
    return int(ExitCode.OK)


def _model(
    data_dir: Path,
    names: list[str],
    yes: bool,
    downloader: Callable[..., str] | None,
    out: TextIO,
) -> int:
    specs = [MODELS[name] for name in dict.fromkeys(names)]
    installed = {spec.name for spec in specs if _is_installed(data_dir, spec.name)}
    if not yes:
        out.write("Models (dry run: nothing is downloaded)\n")
        for spec in specs:
            if spec.name in installed:
                out.write(f"  {spec.name}: already installed, nothing to download\n")
                continue
            out.write(
                f"  {spec.name}: {human_size(spec.size_bytes)}"
                f" from huggingface.co/{spec.repo_id} at commit {spec.revision}\n"
            )
        if len(installed) == len(specs):
            out.write("Nothing to download.\n")
            return int(ExitCode.OK)
        total = sum(spec.size_bytes for spec in specs if spec.name not in installed)
        out.write(f"  total: {human_size(total)}\n")
        out.write(f"  target: {data_dir / 'models'}\n")
        out.write("Run again with --yes to download.\n")
        return int(ExitCode.OK)

    for name in sorted(installed):
        out.write(f"ok: {name} already installed\n")
    specs = [spec for spec in specs if spec.name not in installed]
    if not specs:
        return int(ExitCode.OK)

    if downloader is None:
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        try:
            from huggingface_hub import snapshot_download
        except ImportError:
            raise TranscribeError(
                ExitCode.NO_ENV,
                "huggingface_hub is missing; run this step with the Python of the environment "
                "that the env step created",
            ) from None
        downloader = snapshot_download

    for spec in specs:
        target = data_dir / "models" / spec.name
        out.write(f"-> download {spec.name} ({human_size(spec.size_bytes)})\n")
        out.flush()
        downloader(
            repo_id=spec.repo_id,
            revision=spec.revision,
            local_dir=str(target),
            allow_patterns=list(ALLOW_PATTERNS),
        )
        model_path(data_dir / "models", spec.name)
        out.write(f"ok: {spec.name} downloaded\n")
    return int(ExitCode.OK)


def _is_installed(data_dir: Path, name: str) -> bool:
    """True when the files the engine needs are present (the check step proves it loads)."""
    try:
        model_path(data_dir / "models", name)
    except TranscribeError:
        return False
    return True


def _check(data_dir: Path, name: str, backend: Backend, out: TextIO) -> int:
    from .cli import OFFLINE_ENV

    os.environ.update(OFFLINE_ENV)
    path = model_path(data_dir / "models", name)
    model = backend.load_model(str(path), "cpu", "int8")
    segments, _ = model.transcribe(
        _silence(seconds=2), beam_size=5, vad_filter=True, word_timestamps=True
    )
    list(segments)
    out.write(f"ok: {name} loaded and ran on cpu\n")
    return int(ExitCode.OK)


def _silence(seconds: int) -> io.BytesIO:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(b"\0\0" * SAMPLE_RATE * seconds)
    buffer.seek(0)
    return buffer
