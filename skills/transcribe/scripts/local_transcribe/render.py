"""Turn a Transcript into txt, json or srt text."""

from __future__ import annotations

import json
from typing import Literal

from .transcript import Segment, Transcript

Format = Literal["txt", "json", "srt"]
FORMATS: tuple[str, ...] = ("txt", "json", "srt")
NO_SPEECH = "(no speech detected)"


def format_clock(seconds: float, hours: bool) -> str:
    """Timestamp for txt lines: "MM:SS.d", or "H:MM:SS.d" when hours is true."""
    tenths = round(seconds * 10)
    whole, tenth = divmod(tenths, 10)
    if hours:
        h, rest = divmod(whole, 3600)
        m, s = divmod(rest, 60)
        return f"{h}:{m:02d}:{s:02d}.{tenth}"
    m, s = divmod(whole, 60)
    return f"{m:02d}:{s:02d}.{tenth}"


def format_duration(seconds: float) -> str:
    """Duration for the header: "MM:SS", or "H:MM:SS" from one hour on."""
    total = round(seconds)
    h, rest = divmod(total, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def format_srt_time(seconds: float) -> str:
    """SubRip timestamp: "HH:MM:SS,mmm"."""
    millis = round(seconds * 1000)
    whole, ms = divmod(millis, 1000)
    h, rest = divmod(whole, 3600)
    m, s = divmod(rest, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def mark_low_confidence(segment: Segment, threshold: float) -> str:
    """Segment text with runs of words below the threshold wrapped as ⟨…?⟩."""
    if not segment.words:
        return segment.text.strip()
    parts: list[str] = []
    run: list[str] = []

    def close_run() -> None:
        if not run:
            return
        first = run[0]
        lead = first[: len(first) - len(first.lstrip())]
        parts.append(f"{lead}⟨{first.lstrip()}{''.join(run[1:])}?⟩")
        run.clear()

    for word in segment.words:
        if word.probability < threshold:
            run.append(word.text)
        else:
            close_run()
            parts.append(word.text)
    close_run()
    return "".join(parts).strip()


def _header(t: Transcript) -> str:
    device = f"{t.device}/{t.compute_type}"
    if t.fallback:
        device += f" ({t.fallback})"
    return (
        f"# language: {t.language} ({t.language_probability:.2f}) · model: {t.model}"
        f" · device: {device} · audio: {format_duration(t.duration)}"
        f" · elapsed: {format_duration(t.elapsed)}"
    )


def _render_txt(t: Transcript, threshold: float) -> str:
    hours = t.duration >= 3600
    lines = [_header(t)]
    if not t.segments:
        lines.append(NO_SPEECH)
    for seg in t.segments:
        start = format_clock(seg.start, hours)
        end = format_clock(seg.end, hours)
        lines.append(f"[{start} → {end}] {mark_low_confidence(seg, threshold)}")
    return "\n".join(lines) + "\n"


def _render_json(t: Transcript) -> str:
    data = {
        "language": t.language,
        "language_probability": round(t.language_probability, 3),
        "model": t.model,
        "device": t.device,
        "compute_type": t.compute_type,
        "fallback": t.fallback,
        "audio_duration": round(t.duration, 3),
        "elapsed": round(t.elapsed, 3),
        "segments": [
            {
                "start": round(seg.start, 3),
                "end": round(seg.end, 3),
                "text": seg.text.strip(),
                "words": [
                    {
                        "start": round(w.start, 3),
                        "end": round(w.end, 3),
                        "word": w.text.strip(),
                        "probability": round(w.probability, 3),
                    }
                    for w in seg.words
                ],
            }
            for seg in t.segments
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _render_srt(t: Transcript) -> str:
    blocks = [
        f"{i}\n{format_srt_time(seg.start)} --> {format_srt_time(seg.end)}\n{seg.text.strip()}\n"
        for i, seg in enumerate(t.segments, start=1)
    ]
    return "\n".join(blocks)


def render(t: Transcript, fmt: Format, threshold: float) -> str:
    if fmt == "txt":
        return _render_txt(t, threshold)
    if fmt == "json":
        return _render_json(t)
    if fmt == "srt":
        return _render_srt(t)
    raise ValueError(f"unknown format: {fmt}")
