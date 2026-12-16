"""Shared test helpers. No test here needs faster-whisper or a model."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from local_transcribe.transcript import Segment, Transcript, Word


def _words(start: float, pairs: list[tuple[str, float]], step: float) -> tuple[Word, ...]:
    words = []
    t = start
    for text, probability in pairs:
        words.append(Word(round(t, 3), round(t + step, 3), text, probability))
        t += step
    return tuple(words)


SEGMENT_1 = Segment(
    0.0,
    5.2,
    " Bu değer standart olsun ve ayarlanabilir olsun.",
    _words(
        0.0,
        [
            (" Bu", 0.99),
            (" değer", 0.97),
            (" standart", 0.95),
            (" olsun", 0.96),
            (" ve", 0.99),
            (" ayarlanabilir", 0.9),
            (" olsun.", 0.94),
        ],
        0.7,
    ),
)

SEGMENT_2 = Segment(
    5.2,
    9.8,
    " Sınır sıfır nokta yirmi iki milimetre.",
    _words(
        5.2,
        [
            (" Sınır", 0.9),
            (" sıfır", 0.3),
            (" nokta", 0.4),
            (" yirmi", 0.2),
            (" iki", 0.1),
            (" milimetre.", 0.95),
        ],
        0.7,
    ),
)


def make_transcript(**overrides) -> Transcript:
    base = Transcript(
        language="tr",
        language_probability=0.98,
        model="large-v3",
        device="cpu",
        compute_type="int8",
        duration=42.4,
        elapsed=31.0,
        segments=(SEGMENT_1, SEGMENT_2),
    )
    return replace(base, **overrides)


@pytest.fixture
def transcript() -> Transcript:
    return make_transcript()


# --- A stand-in for faster-whisper, shaped like its Segment, Word and TranscriptionInfo. ---


class FakeAudioError(Exception):
    """Plays the role of av.error.FFmpegError; its message carries the path, like PyAV's do."""


def fw_word(start, end, word, probability):
    return SimpleNamespace(start=start, end=end, word=word, probability=probability)


def fw_segment(start, end, text, words):
    return SimpleNamespace(start=start, end=end, text=text, words=words)


def default_fw_segments():
    return [
        fw_segment(
            0.0,
            1.0,
            " Merhaba dünya.",
            [fw_word(0.0, 0.5, " Merhaba", 0.9), fw_word(0.5, 1.0, " dünya.", 0.4)],
        )
    ]


class FakeModel:
    def __init__(self, backend, device):
        self.backend = backend
        self.device = device

    def transcribe(self, audio, **kwargs):
        b = self.backend
        b.transcribe_calls.append({"audio": audio, "device": self.device, **kwargs})
        if b.audio_error is not None:
            raise b.audio_error
        if b.decode_error is not None:
            raise b.decode_error
        if b.language_error and kwargs.get("language") is not None:
            raise ValueError(f"'{kwargs['language']}' is not a valid language code")
        info = SimpleNamespace(language=b.language, language_probability=0.97, duration=b.duration)

        def generate():
            if b.fail_on == self.device and b.fail_at == "iterate":
                raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
            if b.internal_error is not None:
                raise b.internal_error
            yield from b.segments

        return generate(), info


class FakeBackend:
    def __init__(
        self,
        cuda_count=0,
        fail_on=None,
        fail_at="iterate",
        segments=None,
        audio_error=None,
        decode_error=None,
        language_error=False,
        internal_error=None,
        language="tr",
        duration=1.0,
    ):
        self.cuda_count = cuda_count
        self.fail_on = fail_on
        self.fail_at = fail_at
        self.segments = default_fw_segments() if segments is None else segments
        self.audio_error = audio_error  # the file cannot be opened: raised by every read
        self.decode_error = decode_error  # the file opens, decoding fails: raised by transcribe
        self.language_error = language_error
        self.internal_error = internal_error
        self.language = language
        self.duration = duration
        self.loads = []
        self.transcribe_calls = []

    def cuda_device_count(self):
        return self.cuda_count

    def load_model(self, model_path, device, compute_type):
        self.loads.append((model_path, device, compute_type))
        if self.fail_on == device and self.fail_at == "load":
            raise RuntimeError("CUDA failed with error no CUDA-capable device is detected")
        return FakeModel(self, device)

    def is_audio_error(self, exc):
        return isinstance(exc, FakeAudioError)

    def audio_duration(self, audio):
        if self.audio_error is not None:
            raise self.audio_error
        return self.duration


@pytest.fixture
def models_dir(tmp_path):
    """A models directory holding fake 'small' and 'turbo' (the default) models.

    The file sets match the real pinned commits: small has vocabulary.txt and no
    preprocessor_config.json; turbo has vocabulary.json and preprocessor_config.json.
    """
    root = tmp_path / "data" / "models"
    files = {
        "small": ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt"),
        "turbo": (
            "config.json",
            "model.bin",
            "tokenizer.json",
            "vocabulary.json",
            "preprocessor_config.json",
        ),
    }
    for name, names in files.items():
        folder = root / name
        folder.mkdir(parents=True)
        for file in names:
            (folder / file).write_bytes(b"{}")
    return root


@pytest.fixture
def audio_file(tmp_path):
    folder = tmp_path / "Gizli Klasör"
    folder.mkdir()
    path = folder / "Ses Kaydı ğüşiöç-7f3a.wav"
    path.write_bytes(b"RIFF fake audio")
    return path
