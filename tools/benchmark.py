"""Measure speed and peak memory of models on one recording (design §4).

    <venv python> tools/benchmark.py AUDIO --data-dir DIR --models small turbo large-v3
        [--device cpu|cuda] [--language tr] [--show-text]

Each model runs in its own child process, so each peak is that model's alone. The child reports
its own peak RAM; for --device cuda the parent polls nvidia-smi and reports the peak GPU memory
in use above what was in use before the child started. Output holds numbers only: no file name,
no path, and the transcript only on screen with --show-text (never written to a file).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "transcribe" / "scripts"

TABLE_HEADER = (
    "| Model | Device | Language | Audio | Load | Transcribe | RTF | Peak RAM | Peak VRAM |\n"
    "|---|---|---|---|---|---|---|---|---|"
)


def peak_memory_bytes() -> int:
    """Peak resident memory of this process so far."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        psapi = ctypes.WinDLL("psapi")
        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(Counters),
            wintypes.DWORD,
        ]
        handle = kernel32.GetCurrentProcess()
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            raise OSError("GetProcessMemoryInfo failed")
        return int(counters.PeakWorkingSetSize)
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def parse_nvidia_smi(text: str) -> int | None:
    """Largest memory.used value (MiB) in `--format=csv,noheader,nounits` output."""
    values = [int(line) for line in text.split() if line.strip().isdigit()]
    return max(values) if values else None


def gpu_memory_used_mib() -> int | None:
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_nvidia_smi(result.stdout) if result.returncode == 0 else None


def format_row(result: dict, peak_vram_mib: int | None) -> str:
    duration = result["duration"]
    minutes, seconds = divmod(round(duration), 60)
    rtf = result["transcribe_seconds"] / duration if duration else 0.0
    vram = "-" if peak_vram_mib is None else f"{peak_vram_mib} MiB"
    return (
        f"| {result['model']} | {result['device']}/{result['compute_type']}"
        f" | {result['language']} | {minutes:02d}:{seconds:02d}"
        f" | {result['load_seconds']:.1f} s | {result['transcribe_seconds']:.1f} s | {rtf:.2f}"
        f" | {round(result['peak_ram_bytes'] / 1_000_000)} MB | {vram} |"
    )


def _child(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(SCRIPTS))
    from local_transcribe.cli import OFFLINE_ENV

    os.environ.update(OFFLINE_ENV)
    import ctranslate2
    import faster_whisper
    from faster_whisper import WhisperModel

    from local_transcribe.engine import BEAM_SIZE, model_path, resolve_compute_type

    compute_type = resolve_compute_type(args.compute_type, args.device)
    start = time.perf_counter()
    model = WhisperModel(
        str(model_path(args.data_dir / "models", args.model)),
        device=args.device,
        compute_type=compute_type,
    )
    loaded = time.perf_counter()
    segments, info = model.transcribe(
        str(args.audio),
        language=None if args.language == "auto" else args.language,
        beam_size=BEAM_SIZE,
        vad_filter=True,
        word_timestamps=True,
    )
    text = [segment.text for segment in segments]
    done = time.perf_counter()
    result = {
        "model": args.model,
        "device": args.device,
        "compute_type": compute_type,
        "language": info.language,
        "duration": info.duration,
        "load_seconds": loaded - start,
        "transcribe_seconds": done - loaded,
        "peak_ram_bytes": peak_memory_bytes(),
        "faster_whisper": faster_whisper.__version__,
        "ctranslate2": ctranslate2.__version__,
    }
    if args.show_text:
        result["text"] = "".join(text).strip()
    print(json.dumps(result, ensure_ascii=False))
    return 0


class _VramPoller(threading.Thread):
    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.baseline = gpu_memory_used_mib()
        self.peak = self.baseline
        self.stop = threading.Event()

    def run(self) -> None:
        while not self.stop.wait(0.5):
            used = gpu_memory_used_mib()
            if used is not None and (self.peak is None or used > self.peak):
                self.peak = used

    def delta(self) -> int | None:
        if self.baseline is None or self.peak is None:
            return None
        return self.peak - self.baseline


def _parent(args: argparse.Namespace) -> int:
    rows = []
    versions = None
    for name in args.models:
        poller = _VramPoller() if args.device == "cuda" else None
        if poller:
            poller.start()
        cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            str(args.audio),
            "--child",
            "--data-dir",
            str(args.data_dir),
            "--models",
            name,
            "--device",
            args.device,
            "--compute-type",
            args.compute_type,
            "--language",
            args.language,
        ]
        if args.show_text:
            cmd.append("--show-text")
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        if poller:
            poller.stop.set()
            poller.join()
        if result.returncode != 0:
            last = (result.stderr.strip().splitlines() or ["?"])[-1]
            error = last.split(":")[0]
            print(f"{name}: failed ({error})", file=sys.stderr)
            continue
        data = json.loads(result.stdout.strip().splitlines()[-1])
        versions = (data["faster_whisper"], data["ctranslate2"])
        rows.append(format_row(data, poller.delta() if poller else None))
        if args.show_text:
            print(f"\n--- {name} (on screen only) ---\n{data['text']}\n")
    print(
        f"Machine: {platform.platform()}, {os.cpu_count()} logical CPUs; "
        f"Python {platform.python_version()}"
        + (f"; faster-whisper {versions[0]}, CTranslate2 {versions[1]}" if versions else "")
    )
    print("Settings: beam_size=5, vad_filter=True, word_timestamps=True")
    print(TABLE_HEADER)
    for row in rows:
        print(row)
    return 0 if len(rows) == len(args.models) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="benchmark.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("audio", type=Path)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--compute-type", default="auto")
    parser.add_argument("--language", default="auto")
    parser.add_argument("--show-text", action="store_true")
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.child:
        args.model = args.models[0]
        return _child(args)
    return _parent(args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
