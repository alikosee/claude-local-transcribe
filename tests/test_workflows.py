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


def test_macos_is_paused_until_the_repository_is_public():
    # docs/design.md §10, 2026-12-16: no macOS runner was acquired while the repository is
    # private. Restore macos-26 to both matrices when it is public, and update this test.
    for path in workflow_files():
        text = path.read_text(encoding="utf-8")
        assert "os: [ubuntu-26.04, windows-2025]\n" in text, path.name
        assert "# macOS (macos-26) is paused until the repository is public" in text, path.name


def test_installs_only_from_hashed_locks():
    for path in workflow_files():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "pip install" in line:
                assert "--require-hashes" in line, f"{path.name}: {line.strip()}"
