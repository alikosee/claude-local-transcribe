import json

from conftest import make_transcript
from local_transcribe.render import (
    format_clock,
    format_duration,
    format_srt_time,
    mark_low_confidence,
    render,
)
from local_transcribe.transcript import Segment, Word


def test_format_clock():
    assert format_clock(0, hours=False) == "00:00.0"
    assert format_clock(5.24, hours=False) == "00:05.2"
    assert format_clock(65.0, hours=False) == "01:05.0"
    assert format_clock(3725.5, hours=True) == "1:02:05.5"


def test_format_duration():
    assert format_duration(42.4) == "00:42"
    assert format_duration(3600) == "1:00:00"


def test_format_srt_time():
    assert format_srt_time(136.612) == "00:02:16,612"
    assert format_srt_time(0) == "00:00:00,000"


def test_mark_low_confidence_groups_consecutive_words():
    seg = Segment(
        5.2,
        9.8,
        " Sınır sıfır nokta yirmi iki milimetre.",
        (
            Word(5.2, 5.6, " Sınır", 0.9),
            Word(5.6, 6.0, " sıfır", 0.3),
            Word(6.0, 6.4, " nokta", 0.4),
            Word(6.4, 6.8, " yirmi", 0.2),
            Word(6.8, 7.2, " iki", 0.1),
            Word(7.2, 9.8, " milimetre.", 0.95),
        ),
    )
    assert mark_low_confidence(seg, 0.5) == "Sınır ⟨sıfır nokta yirmi iki?⟩ milimetre."


def test_mark_low_confidence_separate_groups_and_first_word():
    seg = Segment(
        0,
        3,
        " a b c d",
        (
            Word(0, 1, " a", 0.1),
            Word(1, 2, " b", 0.9),
            Word(2, 3, " c", 0.2),
            Word(3, 4, " d", 0.9),
        ),
    )
    assert mark_low_confidence(seg, 0.5) == "⟨a?⟩ b ⟨c?⟩ d"


def test_mark_low_confidence_without_words_uses_text():
    assert mark_low_confidence(Segment(0, 1, " Merhaba.", ()), 0.5) == "Merhaba."


def test_render_txt_header_and_lines():
    out = render(make_transcript(), "txt", 0.5)
    assert out.splitlines()[0] == (
        "# language: tr (0.98) · model: large-v3 · device: cpu/int8 · audio: 00:42 · elapsed: 00:31"
    )
    assert "[00:00.0 → 00:05.2] Bu değer standart olsun ve ayarlanabilir olsun." in out
    assert "[00:05.2 → 00:09.8] Sınır ⟨sıfır nokta yirmi iki?⟩ milimetre." in out
    assert out.endswith("milimetre.\n")


def test_render_txt_no_speech():
    lines = render(make_transcript(segments=()), "txt", 0.5).splitlines()
    assert lines[1] == "(no speech detected)"


def test_render_txt_fallback_note():
    out = render(make_transcript(fallback="cuda unavailable"), "txt", 0.5)
    assert "device: cpu/int8 (cuda unavailable)" in out.splitlines()[0]


def test_render_txt_long_audio_uses_hours():
    out = render(make_transcript(duration=3725.0), "txt", 0.5)
    assert "audio: 1:02:05" in out
    assert "[0:00:00.0 → 0:00:05.2]" in out


def test_render_json_shape():
    data = json.loads(render(make_transcript(), "json", 0.5))
    assert list(data) == [
        "language",
        "language_probability",
        "model",
        "device",
        "compute_type",
        "fallback",
        "audio_duration",
        "elapsed",
        "segments",
    ]
    assert data["fallback"] is None
    assert list(data["segments"][0]) == ["start", "end", "text", "words"]
    assert list(data["segments"][0]["words"][0]) == ["start", "end", "word", "probability"]
    assert data["segments"][1]["text"] == "Sınır sıfır nokta yirmi iki milimetre."


def test_render_json_keeps_non_ascii():
    assert "değer" in render(make_transcript(), "json", 0.5)


def test_render_srt():
    out = render(make_transcript(), "srt", 0.5)
    assert out.startswith(
        "1\n00:00:00,000 --> 00:00:05,200\nBu değer standart olsun ve ayarlanabilir olsun.\n\n2\n"
    )
    assert "⟨" not in out
    assert out.endswith("milimetre.\n")


def test_render_srt_empty():
    assert render(make_transcript(segments=()), "srt", 0.5) == ""
