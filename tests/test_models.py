import re

from local_transcribe.models import ALLOW_PATTERNS, MODELS, human_size


def test_models_table():
    assert list(MODELS) == ["tiny", "base", "small", "medium", "turbo", "large-v3"]
    for name, spec in MODELS.items():
        assert spec.name == name
        assert re.fullmatch(r"[0-9a-f]{40}", spec.revision), name
    assert MODELS["turbo"].repo_id == "dropbox-dash/faster-whisper-large-v3-turbo"
    assert MODELS["large-v3"].repo_id == "Systran/faster-whisper-large-v3"


def test_model_sizes_match_hf_api_2026_12_15():
    assert MODELS["small"].size_bytes == 486_212_372
    assert MODELS["turbo"].size_bytes == 1_621_665_983
    assert MODELS["large-v3"].size_bytes == 3_090_835_702


def test_allow_patterns_match_faster_whisper_1_2_1():
    assert ALLOW_PATTERNS == (
        "config.json",
        "preprocessor_config.json",
        "model.bin",
        "tokenizer.json",
        "vocabulary.*",
    )


def test_human_size():
    assert human_size(486_212_372) == "486.2 MB"
    assert human_size(3_090_835_702) == "3.09 GB"
