"""Plain data the engine produces and the renderers consume (no faster-whisper types)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Word:
    start: float
    end: float
    text: str
    probability: float


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str
    words: tuple[Word, ...]


@dataclass(frozen=True)
class Transcript:
    language: str
    language_probability: float
    model: str
    device: str
    compute_type: str
    duration: float
    elapsed: float
    segments: tuple[Segment, ...]
    fallback: str | None = None
