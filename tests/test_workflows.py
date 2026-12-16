"""CI workflow hygiene, checked as text (the standard library has no YAML parser)."""

import re
from pathlib import Path

WORKFLOWS = Path(__file__).parents[1] / ".github" / "workflows"
PINNED = re.compile(r"uses: [\w.-]+/[\w.-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")


def workflow_files():
    files = sorted(WORKFLOWS.glob("*.yml"))
    assert [f.name for f in files] == ["lock.yml", "test.yml"]
    return files


def test_every_action_is_pinned_to_a_full_commit_sha():
    for path in workflow_files():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "uses:" in line:
                assert PINNED.search(line.strip()), f"{path.name}: {line.strip()}"


def test_token_is_read_only():
    for path in workflow_files():
        text = path.read_text(encoding="utf-8")
        assert "permissions:\n  contents: read\n" in text, path.name
        assert "write" not in text, path.name


def test_runners_are_pinned_versions():
    for path in workflow_files():
        text = path.read_text(encoding="utf-8")
        assert "-latest" not in text, path.name


def test_every_supported_os_is_in_the_matrix():
    # docs/design.md §10, 2026-12-16: macOS was paused while the repository was private and
    # returned when it became public.
    for path in workflow_files():
        text = path.read_text(encoding="utf-8")
        assert "os: [ubuntu-26.04, windows-2025, macos-26]\n" in text, path.name
        assert "paused" not in text, path.name


def test_lock_workflow_decodes_audio_after_installing():
    # Installing alone passed while PyAV 19 broke decoding on Python 3.12 and 3.13.
    text = (WORKFLOWS / "lock.yml").read_text(encoding="utf-8")
    install = text.index("setup_env.py env")
    decode = text.index("tools/ci/decode_check.py")
    assert install < decode
    script = (WORKFLOWS.parents[1] / "tools" / "ci" / "decode_check.py").read_text(encoding="utf-8")
    assert "decode_audio" in script


def test_installs_only_from_hashed_locks():
    for path in workflow_files():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "pip install" in line:
                assert "--require-hashes" in line, f"{path.name}: {line.strip()}"
