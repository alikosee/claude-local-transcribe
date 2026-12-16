"""Run faster-whisper on one file and return a plain Transcript.

faster-whisper and CTranslate2 are imported only when first needed, so this module (and the unit
tests) work without them. In faster-whisper 1.2.1, transcribe() decodes the audio, runs VAD and
detects the language at call time; the segments it returns are a generator and the actual decoding
happens while iterating, so both phases are guarded below.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from .errors import ExitCode, TranscribeError
from .transcript import Segment, Transcript, Word

BEAM_SIZE = 5
FALLBACK_NOTE = "cuda unavailable"

NO_ENV_MESSAGE = (
    "the transcription environment is not installed (faster-whisper could not be imported); "
    "run the setup step first"
)
BAD_AUDIO_MESSAGE = "the audio file could not be read or decoded"
BAD_LANGUAGE_MESSAGE = "the model cannot use the requested language; check --language"


class Backend(Protocol):
    def cuda_device_count(self) -> int: ...

    def load_model(self, model_path: str, device: str, compute_type: str) -> Any: ...

    def is_audio_error(self, exc: BaseException) -> bool: ...

    def audio_duration(self, audio: str) -> float | None: ...


class FasterWhisperBackend:
    """The real backend. Raises TranscribeError(NO_ENV) when faster-whisper is missing."""

    def _require(self) -> None:
        try:
            import ctranslate2  # noqa: F401
            import faster_whisper  # noqa: F401
        except ImportError:
            raise TranscribeError(ExitCode.NO_ENV, NO_ENV_MESSAGE) from None

    def cuda_device_count(self) -> int:
        self._require()
        import ctranslate2

        return int(ctranslate2.get_cuda_device_count())

    def load_model(self, model_path: str, device: str, compute_type: str) -> Any:
        self._require()
        from faster_whisper import WhisperModel

        return WhisperModel(model_path, device=device, compute_type=compute_type)

    def is_audio_error(self, exc: BaseException) -> bool:
        if isinstance(exc, FileNotFoundError):
            return True
        try:
            from av.error import FFmpegError
        except ImportError:
            return False
        return isinstance(exc, FFmpegError)

    def audio_duration(self, audio: str) -> float | None:
        """Length from the container's metadata, without decoding; None when it is not stored."""
        try:
            import av
        except ImportError:
            raise TranscribeError(ExitCode.NO_ENV, NO_ENV_MESSAGE) from None
        with av.open(audio) as container:
            if not container.streams.audio:
                raise TranscribeError(ExitCode.BAD_AUDIO, BAD_AUDIO_MESSAGE)
            stream = container.streams.audio[0]
            if stream.duration is not None and stream.time_base is not None:
                return float(stream.duration * stream.time_base)
            if container.duration is not None:
                return container.duration / av.time_base
        return None


def probe_duration(audio: Path, backend: Backend) -> float | None:
    """The recording's length in seconds, read without loading a model."""
    try:
        return backend.audio_duration(str(audio))
    except TranscribeError:
        raise
    except Exception as exc:
        if backend.is_audio_error(exc):
            raise TranscribeError(ExitCode.BAD_AUDIO, BAD_AUDIO_MESSAGE) from None
        raise


def resolve_device(requested: str, cuda_count: int) -> str:
    if requested == "cpu":
        return "cpu"
    if requested == "cuda":
        if cuda_count < 1:
            raise TranscribeError(ExitCode.NO_DEVICE, _no_device("cuda"))
        return "cuda"
    return "cuda" if cuda_count > 0 else "cpu"


def resolve_compute_type(requested: str, device: str) -> str:
    if requested != "auto":
        return requested
    return "float16" if device == "cuda" else "int8"


def default_models_dir() -> Path | None:
    """<data>/models when running from the <data>/venv environment that setup creates."""
    if sys.prefix == sys.base_prefix:
        return None
    return Path(sys.prefix).parent / "models"


# faster-whisper 1.2.1 (WhisperModel.__init__) fetches a tokenizer from the network when
# tokenizer.json is missing, and assumes 80 mel bins when preprocessor_config.json is missing.
# turbo and large-v3 use 128 and ship that file; the other pinned commits do not have it.
REQUIRED_FILES: tuple[str, ...] = ("config.json", "model.bin", "tokenizer.json")
NEEDS_PREPROCESSOR_CONFIG = frozenset({"turbo", "large-v3"})


def _complete(path: Path, name: str) -> bool:
    required = list(REQUIRED_FILES)
    if name in NEEDS_PREPROCESSOR_CONFIG:
        required.append("preprocessor_config.json")
    has_vocabulary = any((path / f"vocabulary.{ext}").is_file() for ext in ("txt", "json"))
    return has_vocabulary and all((path / file).is_file() for file in required)


def model_path(models_dir: Path, name: str) -> Path:
    path = models_dir / name
    if not _complete(path, name):
        raise TranscribeError(
            ExitCode.NO_MODEL,
            f"model '{name}' is not installed in the models directory; "
            "run the setup step for this model",
        )
    return path


def transcribe_file(
    audio: Path,
    *,
    model: str,
    models_dir: Path,
    language: str | None,
    device: str,
    compute_type: str,
    backend: Backend,
    clock: Callable[[], float] = time.perf_counter,
) -> Transcript:
    if not audio.is_file():
        raise TranscribeError(ExitCode.BAD_AUDIO, BAD_AUDIO_MESSAGE)
    path = str(model_path(models_dir, model))
    # Opening the container first finds an unreadable file, or a video with no sound, before a
    # model is loaded; faster-whisper 1.2.1 raises IndexError on a file with no audio stream.
    probe_duration(audio, backend)
    cuda_count = 0 if device == "cpu" else backend.cuda_device_count()
    used_device = resolve_device(device, cuda_count)
    used_compute = resolve_compute_type(compute_type, used_device)
    fallback = None

    start = clock()
    try:
        info, segments = _run(backend, path, audio, used_device, used_compute, language)
    except RuntimeError:
        if used_device != "cuda":
            raise
        if device == "cuda":
            raise TranscribeError(ExitCode.NO_DEVICE, _no_device("cuda")) from None
        used_device = "cpu"
        used_compute = resolve_compute_type(compute_type, "cpu")
        fallback = FALLBACK_NOTE
        info, segments = _run(backend, path, audio, used_device, used_compute, language)
    elapsed = clock() - start

    return Transcript(
        language=info.language,
        language_probability=float(info.language_probability),
        model=model,
        device=used_device,
        compute_type=used_compute,
        duration=float(info.duration),
        elapsed=elapsed,
        segments=segments,
        fallback=fallback,
    )


def _run(
    backend: Backend,
    path: str,
    audio: Path,
    device: str,
    compute_type: str,
    language: str | None,
) -> tuple[Any, tuple[Segment, ...]]:
    whisper = backend.load_model(path, device, compute_type)
    try:
        raw_segments, info = whisper.transcribe(
            str(audio),
            language=language,
            beam_size=BEAM_SIZE,
            vad_filter=True,
            word_timestamps=True,
        )
        segments = tuple(_segment(s) for s in raw_segments)
    except Exception as exc:
        if backend.is_audio_error(exc):
            raise TranscribeError(ExitCode.BAD_AUDIO, BAD_AUDIO_MESSAGE) from None
        if isinstance(exc, ValueError) and language is not None:
            raise TranscribeError(ExitCode.USAGE, BAD_LANGUAGE_MESSAGE) from None
        raise
    return info, segments


def _segment(raw: Any) -> Segment:
    words = tuple(
        Word(float(w.start), float(w.end), w.word, float(w.probability)) for w in raw.words or ()
    )
    return Segment(float(raw.start), float(raw.end), raw.text, words)


def _no_device(device: str) -> str:
    return f"device '{device}' is not available"
