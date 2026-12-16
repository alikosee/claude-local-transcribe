"""requirements.lock must pin every package with ==, carry hashes, and target our platforms."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
REQUIREMENT = re.compile(r"^([A-Za-z0-9._-]+)==([^\s;\\]+)")


def entries(lock: Path) -> dict[str, list[str]]:
    """Map each requirement line to its hash lines."""
    result: dict[str, list[str]] = {}
    current = None
    for line in lock.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line.startswith((" ", "\t")):
            current = stripped
            result[current] = []
        elif stripped.startswith("--hash=") and current is not None:
            result[current].append(stripped)
    return result


def test_every_requirement_is_pinned_and_hashed():
    found = entries(ROOT / "requirements.lock")
    assert found
    for requirement, hashes in found.items():
        assert REQUIREMENT.match(requirement), requirement
        assert hashes and all(h.startswith("--hash=sha256:") for h in hashes), requirement


def test_faster_whisper_pinned():
    names = {
        REQUIREMENT.match(r).group(1).lower(): REQUIREMENT.match(r).group(2)
        for r in entries(ROOT / "requirements.lock")
    }
    assert names["faster-whisper"] == "1.2.1"
    assert {"ctranslate2", "av", "onnxruntime", "tokenizers", "huggingface-hub"} <= set(names)


def test_av_is_one_version_below_19():
    # faster-whisper 1.2.1 calls av.open(..., metadata_errors="ignore"); PyAV 19.0.0 removed that
    # argument, so every Python must get PyAV 18 (docs/design.md §10, 2026-12-16).
    versions = [
        REQUIREMENT.match(r).group(2)
        for r in entries(ROOT / "requirements.lock")
        if REQUIREMENT.match(r).group(1).lower() == "av"
    ]
    assert len(versions) == 1, versions
    assert int(versions[0].split(".")[0]) < 19, versions


LOCK_PROJECT = ROOT / "tools" / "lock" / "pyproject.toml"


def test_lock_project_keeps_pyav_below_19():
    uv = tomllib.loads(LOCK_PROJECT.read_text(encoding="utf-8"))["tool"]["uv"]
    assert uv["constraint-dependencies"] == ["av<19"]


def test_lock_project_pins_only_faster_whisper():
    project = tomllib.loads(LOCK_PROJECT.read_text(encoding="utf-8"))["project"]
    assert project["dependencies"] == ["faster-whisper==1.2.1"]
    assert project["requires-python"] == ">=3.11,<3.14"


def test_lock_project_requires_the_three_supported_platforms():
    uv = tomllib.loads(LOCK_PROJECT.read_text(encoding="utf-8"))["tool"]["uv"]
    assert uv["package"] is False
    assert uv["no-build"] is True
    assert uv["required-environments"] == [
        "sys_platform == 'win32' and platform_machine == 'AMD64'",
        "sys_platform == 'darwin' and platform_machine == 'arm64'",
        "sys_platform == 'linux' and platform_machine == 'x86_64'",
    ]


def test_dev_lock_is_hashed_too():
    for requirement, hashes in entries(ROOT / "requirements-dev.lock").items():
        assert REQUIREMENT.match(requirement) and hashes, requirement
