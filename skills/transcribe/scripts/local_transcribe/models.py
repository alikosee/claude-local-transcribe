"""The models setup can download, each pinned to one Hugging Face commit.

Repositories follow faster-whisper 1.2.1 (faster_whisper/utils.py, _MODELS). Its turbo entry,
mobiuslabsgmbh/faster-whisper-large-v3-turbo, now redirects to
dropbox-dash/faster-whisper-large-v3-turbo, which is used directly.

size_bytes is the sum of the files ALLOW_PATTERNS selects at that commit, read on 2026-12-15 from
https://huggingface.co/api/models/<repo>/tree/<revision>. A pinned commit cannot change, so the
sizes are exact.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSpec:
    name: str
    repo_id: str
    revision: str
    size_bytes: int


# Same files faster-whisper 1.2.1 download_model() fetches.
ALLOW_PATTERNS: tuple[str, ...] = (
    "config.json",
    "preprocessor_config.json",
    "model.bin",
    "tokenizer.json",
    "vocabulary.*",
)

MODELS: dict[str, ModelSpec] = {
    spec.name: spec
    for spec in (
        ModelSpec(
            "tiny",
            "Systran/faster-whisper-tiny",
            "d90ca5fe260221311c53c58e660288d3deb8d356",
            78_203_619,
        ),
        ModelSpec(
            "base",
            "Systran/faster-whisper-base",
            "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
            147_882_941,
        ),
        ModelSpec(
            "small",
            "Systran/faster-whisper-small",
            "536b0662742c02347bc0e980a01041f333bce120",
            486_212_372,
        ),
        ModelSpec(
            "medium",
            "Systran/faster-whisper-medium",
            "08e178d48790749d25932bbc082711ddcfdfbc4f",
            1_530_571_735,
        ),
        ModelSpec(
            "turbo",
            "dropbox-dash/faster-whisper-large-v3-turbo",
            "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
            1_621_665_983,
        ),
        ModelSpec(
            "large-v3",
            "Systran/faster-whisper-large-v3",
            "edaa852ec7e145841d8ffdb056a99866b5f0a478",
            3_090_835_702,
        ),
    )
}


def human_size(n: int) -> str:
    """Decimal units, as download pages show them: "486.2 MB", "3.09 GB"."""
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f} GB"
    return f"{n / 1_000_000:.1f} MB"
