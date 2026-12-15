"""Shared test helpers. No test here needs faster-whisper or a model."""

from __future__ import annotations

from dataclasses import replace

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
