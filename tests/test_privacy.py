"""The audio file's path and name must never appear in output, errors or written files."""

import io
import socket

import pytest

from conftest import FakeAudioError, FakeBackend
from local_transcribe.cli import main


def forbidden(audio_file):
    return [str(audio_file), audio_file.name, "Ses Kaydı", "7f3a", "Gizli Klasör"]


def run(argv, backend):
    out, err = io.StringIO(), io.StringIO()
    code = main([str(a) for a in argv], backend=backend, stdout=out, stderr=err)
    return code, out.getvalue() + err.getvalue()


def scenarios(audio_file, models_dir, out_dir):
    common = ["--models-dir", models_dir, "--device", "cpu"]
    path_error = RuntimeError(f"failed while reading {audio_file}")
    apostrophe = str(audio_file.with_name("Ses Kaydı O'Brien-7f3a.wav"))
    return {
        "success": ([audio_file, *common], FakeBackend()),
        "json": ([audio_file, *common, "--format", "json"], FakeBackend()),
        "out": ([audio_file, *common, "--out", out_dir], FakeBackend()),
        "bad_audio": (
            [audio_file, *common],
            FakeBackend(audio_error=FakeAudioError(f"Invalid data found: '{audio_file}'")),
        ),
        "missing_audio": ([audio_file.with_name("Ses Kaydı yok-7f3a.wav"), *common], FakeBackend()),
        "no_model": ([audio_file, *common, "--model", "large-v3"], FakeBackend()),
        "bad_format": ([audio_file, *common, "--format", "xml"], FakeBackend()),
        "extra_argument": ([audio_file, audio_file, *common], FakeBackend()),
        "bad_float": ([audio_file, *common, "--low-confidence", audio_file], FakeBackend()),
        "unexpected": ([audio_file, *common], FakeBackend(internal_error=path_error)),
        # Found in the final review: argparse quotes these differently or names the token itself.
        "equals_form": ([audio_file, *common, f"--model={audio_file}"], FakeBackend()),
        "apostrophe_choice": ([audio_file, *common, "--model", apostrophe], FakeBackend()),
        "apostrophe_float": ([audio_file, *common, "--low-confidence", apostrophe], FakeBackend()),
        "abbreviated_option": ([audio_file, *common, f"--mo={audio_file}"], FakeBackend()),
        "duration_bad_audio": (
            [audio_file, "--duration"],
            FakeBackend(audio_error=FakeAudioError(f"Invalid data found: '{audio_file}'")),
        ),
    }


@pytest.mark.parametrize(
    "name",
    [
        "success",
        "json",
        "out",
        "bad_audio",
        "missing_audio",
        "no_model",
        "bad_format",
        "extra_argument",
        "bad_float",
        "unexpected",
        "equals_form",
        "apostrophe_choice",
        "apostrophe_float",
        "abbreviated_option",
        "duration_bad_audio",
    ],
)
def test_no_path_or_name_in_output(name, audio_file, models_dir, tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    argv, backend = scenarios(audio_file, models_dir, out_dir)[name]
    _, text = run(argv, backend)
    written = "".join(p.read_text(encoding="utf-8") for p in out_dir.iterdir())
    for needle in forbidden(audio_file):
        assert needle not in text, f"{name}: leaked {needle!r} in output"
        assert needle not in written, f"{name}: leaked {needle!r} in written file"


def test_main_makes_no_network_calls(audio_file, models_dir, monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    code, _ = run([audio_file, "--models-dir", models_dir, "--device", "cpu"], FakeBackend())
    assert code == 0
