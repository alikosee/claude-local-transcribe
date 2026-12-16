import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import FakeAudioError, FakeBackend, fw_segment, fw_word
from local_transcribe.cli import DEFAULT_MODEL, OFFLINE_ENV, main
from local_transcribe.errors import ExitCode, TranscribeError

SCRIPT = Path(__file__).parents[1] / "skills" / "transcribe" / "scripts" / "transcribe.py"


def call(argv, backend=None):
    out, err = io.StringIO(), io.StringIO()
    code = main([str(a) for a in argv], backend=backend or FakeBackend(), stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


def base_args(audio_file, models_dir, *extra):
    return [audio_file, "--models-dir", models_dir, "--device", "cpu", *extra]


def test_default_model_is_turbo():
    # docs/design.md §10 K3: chosen by the maintainer from docs/benchmarks.md (2026-12-16).
    assert DEFAULT_MODEL == "turbo"


def test_default_output_is_txt_on_stdout(audio_file, models_dir):
    code, out, err = call(base_args(audio_file, models_dir))
    assert code == 0 and err == ""
    assert out.startswith("# language: tr (0.97) · model: turbo · device: cpu/int8")
    assert "[00:00.0 → 00:01.0] Merhaba ⟨dünya.?⟩" in out


def test_json_format(audio_file, models_dir):
    code, out, _ = call(base_args(audio_file, models_dir, "--format", "json"))
    assert code == 0 and json.loads(out)["segments"][0]["text"] == "Merhaba dünya."


def test_low_confidence_threshold_is_used(audio_file, models_dir):
    _, out, _ = call(base_args(audio_file, models_dir, "--low-confidence", "0.3"))
    assert "⟨" not in out


def test_language_auto_passes_none(audio_file, models_dir):
    backend = FakeBackend()
    call(base_args(audio_file, models_dir), backend)
    assert backend.transcribe_calls[0]["language"] is None


def test_language_code_is_passed(audio_file, models_dir):
    backend = FakeBackend()
    call(base_args(audio_file, models_dir, "--language", "tr"), backend)
    assert backend.transcribe_calls[0]["language"] == "tr"


@pytest.mark.parametrize("value", ["-0.1", "1.5", "abc"])
def test_low_confidence_out_of_range_is_usage(audio_file, models_dir, value):
    code, _, err = call(base_args(audio_file, models_dir, "--low-confidence", value))
    assert code == ExitCode.USAGE and err.startswith("error: ")


def test_unknown_model_choice_is_usage(audio_file, models_dir):
    code, _, _ = call(base_args(audio_file, models_dir, "--model", "huge"))
    assert code == ExitCode.USAGE


def test_missing_audio_argument_is_usage():
    code, _, err = call([])
    assert code == ExitCode.USAGE and "error:" in err


def test_help_returns_0_and_prints_usage():
    code, out, _ = call(["--help"])
    assert code == 0 and "usage: transcribe.py" in out


def test_no_models_dir_outside_venv_is_usage(audio_file, monkeypatch):
    monkeypatch.setattr(sys, "prefix", sys.base_prefix)
    code, _, err = call([audio_file, "--device", "cpu"])
    assert code == ExitCode.USAGE and "--models-dir" in err


def test_out_writes_file_and_reports_without_path(audio_file, models_dir, tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    code, out, _ = call(base_args(audio_file, models_dir, "--out", out_dir, "--format", "srt"))
    assert code == 0
    assert out == "wrote: 1 srt file to the output directory\n"
    written = out_dir / f"{audio_file.stem}.srt"
    assert written.read_bytes().startswith(b"1\n00:00:00,000 --> 00:00:01,000\n")


def test_out_refuses_overwrite(audio_file, models_dir, tmp_path):
    (tmp_path / f"{audio_file.stem}.txt").write_text("keep", encoding="utf-8")
    code, _, _ = call(base_args(audio_file, models_dir, "--out", tmp_path))
    assert code == ExitCode.USAGE
    assert (tmp_path / f"{audio_file.stem}.txt").read_text(encoding="utf-8") == "keep"


def test_out_creates_a_missing_directory(audio_file, models_dir, tmp_path):
    # Final review: the README example `--out ./subtitles` failed when the folder did not exist.
    out_dir = tmp_path / "new" / "subtitles"
    code, _, _ = call(base_args(audio_file, models_dir, "--out", out_dir))
    assert code == 0
    assert (out_dir / f"{audio_file.stem}.txt").is_file()


def test_out_that_is_a_file_is_usage(audio_file, models_dir, tmp_path):
    not_a_dir = tmp_path / "file.txt"
    not_a_dir.write_text("x", encoding="utf-8")
    code, _, err = call(base_args(audio_file, models_dir, "--out", not_a_dir))
    assert code == ExitCode.USAGE
    assert "not a directory" in err


class NoEnvBackend(FakeBackend):
    def load_model(self, *args):
        raise TranscribeError(ExitCode.NO_ENV, "the transcription environment is not installed")


@pytest.mark.parametrize(
    ("extra", "backend", "expected"),
    [
        ([], NoEnvBackend(), ExitCode.NO_ENV),
        (["--model", "large-v3"], FakeBackend(), ExitCode.NO_MODEL),
        (
            [],
            FakeBackend(audio_error=FakeAudioError("x")),
            ExitCode.BAD_AUDIO,
        ),
    ],
)
def test_exit_codes_from_engine_errors(audio_file, models_dir, extra, backend, expected):
    code, _, err = call(base_args(audio_file, models_dir, *extra), backend)
    assert code == expected and err.startswith("error: ")


def test_cuda_without_gpu_exit_6(audio_file, models_dir):
    argv = [audio_file, "--models-dir", models_dir, "--device", "cuda"]
    code, _, _ = call(argv, FakeBackend(cuda_count=0))
    assert code == ExitCode.NO_DEVICE


def test_unexpected_exception_returns_1_without_traceback(audio_file, models_dir):
    backend = FakeBackend(internal_error=KeyError("boom"))
    code, _, err = call(base_args(audio_file, models_dir), backend)
    assert code == ExitCode.INTERNAL
    assert err == "error: unexpected internal error (KeyError)\n"


def test_no_speech_prints_marker_and_returns_0(audio_file, models_dir):
    code, out, _ = call(base_args(audio_file, models_dir), FakeBackend(segments=[]))
    assert code == 0 and out.splitlines()[1] == "(no speech detected)"


def test_stdout_cp1252_does_not_crash(audio_file, models_dir):
    raw = io.BytesIO()
    stdout = io.TextIOWrapper(raw, encoding="cp1252")
    segs = [fw_segment(0.0, 1.0, " ğüşiöç", [fw_word(0.0, 1.0, " ğüşiöç", 0.9)])]
    code = main(
        [str(a) for a in base_args(audio_file, models_dir)],
        backend=FakeBackend(segments=segs),
        stdout=stdout,
        stderr=io.StringIO(),
    )
    stdout.flush()
    assert code == 0
    assert "→ 00:01.0] ğüşiöç" in raw.getvalue().decode("utf-8")


def test_offline_env_constants():
    assert OFFLINE_ENV == {
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "HF_HUB_DISABLE_PROGRESS_BARS": "1",
    }


def test_main_sets_offline_env(audio_file, models_dir, monkeypatch):
    for key in OFFLINE_ENV:
        monkeypatch.setenv(key, "0")
    call(base_args(audio_file, models_dir))
    assert all(os.environ[key] == "1" for key in OFFLINE_ENV)


def test_entry_script_runs_from_any_directory(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0 and "usage: transcribe.py" in result.stdout


def test_entry_script_without_faster_whisper_exits_3(tmp_path, audio_file):
    models = tmp_path / "m" / "turbo"
    models.mkdir(parents=True)
    for file in (
        "config.json",
        "model.bin",
        "tokenizer.json",
        "vocabulary.json",
        "preprocessor_config.json",
    ):
        (models / file).write_bytes(b"{}")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(audio_file), "--models-dir", str(models.parent)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == ExitCode.NO_ENV, result.stderr
    assert audio_file.name not in result.stderr


def test_short_values_do_not_garble_usage_message(audio_file, models_dir):
    code, _, err = call(base_args(audio_file, models_dir, "--format", "x"))
    assert code == ExitCode.USAGE
    assert "txt" in err and "json" in err


def test_duration_prints_length_without_loading_a_model(audio_file):
    # Final review: Claude must know the length to choose a background run for long recordings.
    backend = FakeBackend(duration=754.4)
    out, err = io.StringIO(), io.StringIO()
    code = main([str(audio_file), "--duration"], backend=backend, stdout=out, stderr=err)
    assert (code, out.getvalue(), err.getvalue()) == (0, "audio: 12:34\n", "")
    assert backend.loads == []


def test_duration_unknown_is_said_so(audio_file):
    out = io.StringIO()
    code = main(
        [str(audio_file), "--duration"],
        backend=FakeBackend(duration=None),
        stdout=out,
        stderr=io.StringIO(),
    )
    assert (code, out.getvalue()) == (0, "audio: unknown length\n")


def test_duration_of_unreadable_audio_is_5(audio_file):
    err = io.StringIO()
    code = main(
        [str(audio_file), "--duration"],
        backend=FakeBackend(audio_error=FakeAudioError("bad")),
        stdout=io.StringIO(),
        stderr=err,
    )
    assert code == ExitCode.BAD_AUDIO
    assert err.getvalue() == "error: the audio file could not be read or decoded\n"
