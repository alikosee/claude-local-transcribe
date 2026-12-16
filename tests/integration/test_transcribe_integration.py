"""Runs the real script with the real environment and models. Local only.

Needs LT_DATA_DIR pointing to a data folder set up with setup_env.py (venv/ and models/small/).
The speech is synthesized during the test with Windows' System.Speech, so no audio file is kept
in the repository. Run with: pytest -m integration
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(sys.platform != "win32", reason="speech is synthesized with Windows SAPI"),
    pytest.mark.skipif(not os.environ.get("LT_DATA_DIR"), reason="LT_DATA_DIR is not set"),
]

ROOT = Path(__file__).parents[2]
SCRIPT = ROOT / "skills" / "transcribe" / "scripts" / "transcribe.py"
SENTENCE = "The quick brown fox jumps over the lazy dog."
EXPECTED_WORDS = ("quick", "brown", "fox", "lazy", "dog")

SYNTHESIZE = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,
  [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
  [System.Speech.AudioFormat.AudioChannel]::Mono)
$s.SetOutputToWaveFile($env:LT_WAV, $format)
$s.Speak($env:LT_TEXT)
$s.Dispose()
"""

BLOCK_NETWORK = """
import runpy, socket, sys
def refuse(*args, **kwargs):
    raise RuntimeError("network access attempted")
socket.socket.connect = refuse
socket.create_connection = refuse
socket.getaddrinfo = refuse
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return Path(os.environ["LT_DATA_DIR"]).resolve()


@pytest.fixture(scope="session")
def python(data_dir) -> str:
    path = data_dir / "venv" / "Scripts" / "python.exe"
    assert path.is_file(), "run setup_env.py env first"
    return str(path)


@pytest.fixture(scope="session")
def speech_wav(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("Ses Kaydı") / "konuşma ğüşiöç.wav"
    env = {**os.environ, "LT_WAV": str(path), "LT_TEXT": SENTENCE}
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", SYNTHESIZE],
        env=env,
        check=True,
        capture_output=True,
    )
    assert path.stat().st_size > 10_000
    return path


def transcribe(python, *args, prefix=()):
    return subprocess.run(
        [python, *prefix, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=600,
    )


def assert_words(text: str) -> None:
    lowered = text.lower()
    for word in EXPECTED_WORDS:
        assert word in lowered, f"{word!r} missing from: {text}"


def test_english_sentence_small_cpu(python, speech_wav):
    result = transcribe(
        python, speech_wav, "--model", "small", "--language", "en", "--device", "cpu"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("# language: en (1.00) · model: small · device: cpu/int8")
    assert_words(result.stdout)


def test_language_detection(python, speech_wav):
    result = transcribe(python, speech_wav, "--model", "small", "--device", "cpu")
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("# language: en (")


def test_runs_with_network_blocked(python, speech_wav):
    result = transcribe(
        python,
        speech_wav,
        "--model",
        "small",
        "--language",
        "en",
        "--device",
        "cpu",
        prefix=("-c", BLOCK_NETWORK),
    )
    assert result.returncode == 0, result.stderr
    assert_words(result.stdout)


def test_json_and_srt_formats_real_model(python, speech_wav):
    common = ("--model", "small", "--language", "en", "--device", "cpu")
    as_json = transcribe(python, speech_wav, *common, "--format", "json")
    assert as_json.returncode == 0, as_json.stderr
    data = json.loads(as_json.stdout)
    assert data["language"] == "en" and data["segments"]
    assert all(0.0 <= w["probability"] <= 1.0 for s in data["segments"] for w in s["words"])
    as_srt = transcribe(python, speech_wav, *common, "--format", "srt")
    assert as_srt.returncode == 0 and as_srt.stdout.startswith("1\n00:00:")


def test_device_auto_succeeds(python, speech_wav):
    result = transcribe(python, speech_wav, "--model", "small", "--language", "en")
    assert result.returncode == 0, result.stderr
    assert_words(result.stdout)


def test_corrupt_audio_exit_5(python, tmp_path):
    bad = tmp_path / "Bozuk Kayıt ğüş.wav"
    bad.write_bytes(os.urandom(4096))
    result = transcribe(python, bad, "--model", "small", "--device", "cpu")
    assert result.returncode == 5
    assert result.stderr == "error: the audio file could not be read or decoded\n"
    assert "Bozuk" not in result.stdout + result.stderr


def test_duration_probe_real_audio(python, speech_wav):
    result = transcribe(python, speech_wav, "--duration")
    assert result.returncode == 0, result.stderr
    assert re.fullmatch(r"audio: 00:0[1-9]\n", result.stdout), result.stdout
