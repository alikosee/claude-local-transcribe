import importlib
import sys
from pathlib import Path

import pytest

from conftest import FakeAudioError, FakeBackend
from local_transcribe import engine
from local_transcribe.engine import (
    FasterWhisperBackend,
    default_models_dir,
    model_path,
    resolve_compute_type,
    resolve_device,
    transcribe_file,
)
from local_transcribe.errors import ExitCode, TranscribeError


def run(audio, models_dir, backend, device="cpu", compute_type="auto", language=None):
    return transcribe_file(
        audio,
        model="small",
        models_dir=models_dir,
        language=language,
        device=device,
        compute_type=compute_type,
        backend=backend,
    )


def test_resolve_device():
    assert resolve_device("auto", 0) == "cpu"
    assert resolve_device("auto", 1) == "cuda"
    assert resolve_device("cpu", 1) == "cpu"
    assert resolve_device("cuda", 2) == "cuda"


def test_resolve_device_cuda_missing_raises():
    with pytest.raises(TranscribeError) as e:
        resolve_device("cuda", 0)
    assert e.value.code is ExitCode.NO_DEVICE


def test_resolve_compute_type():
    assert resolve_compute_type("auto", "cpu") == "int8"
    assert resolve_compute_type("auto", "cuda") == "float16"
    assert resolve_compute_type("float32", "cpu") == "float32"


def test_model_path_found(models_dir):
    assert model_path(models_dir, "small") == models_dir / "small"


def test_model_path_missing(models_dir):
    with pytest.raises(TranscribeError) as e:
        model_path(models_dir, "large-v3")
    assert e.value.code is ExitCode.NO_MODEL
    assert str(models_dir) not in e.value.message
    assert "large-v3" in e.value.message


@pytest.mark.parametrize(
    ("name", "missing"),
    [
        ("small", "model.bin"),
        ("small", "config.json"),
        # Without tokenizer.json faster-whisper 1.2.1 fetches a tokenizer from the network.
        ("small", "tokenizer.json"),
        ("small", "vocabulary.txt"),
        # turbo and large-v3 use 128 mel bins; without this file faster-whisper assumes 80.
        ("turbo", "preprocessor_config.json"),
    ],
)
def test_model_path_incomplete(models_dir, name, missing):
    (models_dir / name / missing).unlink()
    with pytest.raises(TranscribeError) as e:
        model_path(models_dir, name)
    assert e.value.code is ExitCode.NO_MODEL


def test_model_path_accepts_vocabulary_json(models_dir):
    assert (models_dir / "turbo" / "vocabulary.json").is_file()
    assert model_path(models_dir, "turbo") == models_dir / "turbo"


def test_transcribe_file_maps_fields(audio_file, models_dir):
    t = run(audio_file, models_dir, FakeBackend(duration=12.5))
    assert (t.language, t.language_probability, t.duration) == ("tr", 0.97, 12.5)
    assert (t.model, t.device, t.compute_type, t.fallback) == ("small", "cpu", "int8", None)
    assert t.segments[0].text == " Merhaba dünya."
    assert [w.text for w in t.segments[0].words] == [" Merhaba", " dünya."]
    assert t.segments[0].words[1].probability == 0.4


def test_transcribe_file_passes_fixed_options(audio_file, models_dir):
    backend = FakeBackend()
    run(audio_file, models_dir, backend, language="tr")
    call = backend.transcribe_calls[0]
    assert call["audio"] == str(audio_file)
    assert call["language"] == "tr"
    assert call["beam_size"] == 5
    assert call["vad_filter"] is True
    assert call["word_timestamps"] is True
    assert backend.loads == [(str(models_dir / "small"), "cpu", "int8")]


def test_elapsed_uses_clock(audio_file, models_dir):
    ticks = iter([10.0, 13.5])
    t = transcribe_file(
        audio_file,
        model="small",
        models_dir=models_dir,
        language=None,
        device="cpu",
        compute_type="auto",
        backend=FakeBackend(),
        clock=lambda: next(ticks),
    )
    assert t.elapsed == 3.5


@pytest.mark.parametrize("fail_at", ["load", "iterate"])
def test_auto_falls_back_to_cpu_on_cuda_runtime_error(audio_file, models_dir, fail_at):
    backend = FakeBackend(cuda_count=1, fail_on="cuda", fail_at=fail_at)
    t = run(audio_file, models_dir, backend, device="auto")
    assert (t.device, t.compute_type, t.fallback) == ("cpu", "int8", "cuda unavailable")
    assert [load[1] for load in backend.loads] == ["cuda", "cpu"]


def test_auto_uses_cuda_when_it_works(audio_file, models_dir):
    t = run(audio_file, models_dir, FakeBackend(cuda_count=1), device="auto")
    assert (t.device, t.compute_type, t.fallback) == ("cuda", "float16", None)


@pytest.mark.parametrize("fail_at", ["load", "iterate"])
def test_explicit_cuda_runtime_error_is_no_device(audio_file, models_dir, fail_at):
    backend = FakeBackend(cuda_count=1, fail_on="cuda", fail_at=fail_at)
    with pytest.raises(TranscribeError) as e:
        run(audio_file, models_dir, backend, device="cuda")
    assert e.value.code is ExitCode.NO_DEVICE


def test_explicit_cuda_without_gpu_is_no_device(audio_file, models_dir):
    with pytest.raises(TranscribeError) as e:
        run(audio_file, models_dir, FakeBackend(cuda_count=0), device="cuda")
    assert e.value.code is ExitCode.NO_DEVICE


def test_cpu_runtime_error_is_not_swallowed(audio_file, models_dir):
    backend = FakeBackend(internal_error=RuntimeError("boom"))
    with pytest.raises(RuntimeError):
        run(audio_file, models_dir, backend)


def test_audio_error_maps_to_bad_audio_without_path(audio_file, models_dir):
    backend = FakeBackend(
        audio_error=FakeAudioError(f"[Errno 1094995529] Invalid data: '{audio_file}'")
    )
    with pytest.raises(TranscribeError) as e:
        run(audio_file, models_dir, backend)
    assert e.value.code is ExitCode.BAD_AUDIO
    assert str(audio_file) not in e.value.message
    assert audio_file.name not in e.value.message


def test_unreadable_audio_is_found_before_loading_a_model(audio_file, models_dir):
    backend = FakeBackend(audio_error=FakeAudioError("Invalid data found"))
    with pytest.raises(TranscribeError) as e:
        run(audio_file, models_dir, backend)
    assert e.value.code is ExitCode.BAD_AUDIO
    assert backend.loads == []


def test_file_without_audio_stream_is_bad_audio(audio_file, models_dir):
    # A video with no sound: the real backend's audio_duration raises this before decoding.
    no_stream = TranscribeError(ExitCode.BAD_AUDIO, "the audio file could not be read or decoded")
    backend = FakeBackend(audio_error=no_stream)
    with pytest.raises(TranscribeError) as e:
        run(audio_file, models_dir, backend)
    assert e.value.code is ExitCode.BAD_AUDIO
    assert backend.loads == []


def test_decode_error_during_transcription_is_bad_audio(audio_file, models_dir):
    backend = FakeBackend(decode_error=FakeAudioError(f"Invalid data: '{audio_file}'"))
    with pytest.raises(TranscribeError) as e:
        run(audio_file, models_dir, backend)
    assert e.value.code is ExitCode.BAD_AUDIO
    assert audio_file.name not in e.value.message


def test_missing_audio_file_is_bad_audio(tmp_path, models_dir):
    with pytest.raises(TranscribeError) as e:
        run(tmp_path / "missing.wav", models_dir, FakeBackend())
    assert e.value.code is ExitCode.BAD_AUDIO
    assert "missing" not in e.value.message


def test_directory_as_audio_is_bad_audio(tmp_path, models_dir):
    with pytest.raises(TranscribeError) as e:
        run(tmp_path, models_dir, FakeBackend())
    assert e.value.code is ExitCode.BAD_AUDIO


def test_unsupported_language_is_usage(audio_file, models_dir):
    with pytest.raises(TranscribeError) as e:
        run(audio_file, models_dir, FakeBackend(language_error=True), language="xx")
    assert e.value.code is ExitCode.USAGE


def test_default_models_dir_outside_venv_is_none(monkeypatch):
    monkeypatch.setattr(sys, "prefix", sys.base_prefix)
    assert default_models_dir() is None


def test_default_models_dir_in_venv(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "data" / "venv"))
    assert default_models_dir() == Path(tmp_path / "data" / "models")


def test_engine_module_does_not_import_faster_whisper(monkeypatch):
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    monkeypatch.setitem(sys.modules, "ctranslate2", None)
    importlib.reload(engine)


def test_real_backend_without_faster_whisper_is_no_env(monkeypatch):
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    monkeypatch.setitem(sys.modules, "ctranslate2", None)
    with pytest.raises(TranscribeError) as e:
        FasterWhisperBackend().cuda_device_count()
    assert e.value.code is ExitCode.NO_ENV
