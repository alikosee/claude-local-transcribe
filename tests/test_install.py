import io
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import FakeBackend
from local_transcribe import install
from local_transcribe.errors import ExitCode

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "skills" / "transcribe" / "scripts" / "setup_env.py"


class Recorder:
    def __init__(self, codes=None):
        self.calls = []
        self.codes = list(codes or [])

    def __call__(self, cmd):
        self.calls.append([str(c) for c in cmd])
        return self.codes.pop(0) if self.codes else 0


def call(argv, **kwargs):
    out = io.StringIO()
    code = install.main([str(a) for a in argv], stdout=out, stderr=out, **kwargs)
    return code, out.getvalue()


def test_lock_file_is_the_repository_lock():
    assert install.LOCK_FILE == ROOT / "requirements.lock"


@pytest.mark.parametrize(
    ("windows", "parts"),
    [(True, ("venv", "Scripts", "python.exe")), (False, ("venv", "bin", "python"))],
)
def test_venv_python_path_per_platform(tmp_path, windows, parts):
    assert install.venv_python(tmp_path, windows=windows) == tmp_path.joinpath(*parts)


def test_env_dry_run_installs_nothing(tmp_path):
    runner = Recorder()
    code, out = call(["env", "--data-dir", tmp_path], runner=runner)
    assert code == 0 and runner.calls == []
    assert "faster-whisper==1.2.1" in out
    assert "--yes" in out
    assert not (tmp_path / "venv").exists()


def test_env_dry_run_states_the_measured_size(tmp_path):
    # Final review: consent needs a size. The values are the design §4 (3) measurement.
    _, out = call(["env", "--data-dir", tmp_path])
    assert "about 92.4 MB to download and 329.4 MB installed" in out
    assert "measured on Windows x64 with Python 3.11; other systems differ" in out


def test_env_yes_runs_venv_pip_and_import_check(tmp_path):
    runner = Recorder()
    code, _ = call(["env", "--data-dir", tmp_path, "--yes"], runner=runner)
    assert code == 0
    venv_cmd, pip_cmd, check_cmd = runner.calls
    assert venv_cmd == [sys.executable, "-m", "venv", str(tmp_path / "venv")]
    vpy = str(install.venv_python(tmp_path))
    assert pip_cmd[:4] == [vpy, "-m", "pip", "install"]
    assert {"--require-hashes", "--only-binary", ":all:", "-r"} <= set(pip_cmd)
    assert pip_cmd[pip_cmd.index("-r") + 1] == str(install.LOCK_FILE)
    assert check_cmd[0] == vpy and "import faster_whisper" in check_cmd[-1]


def test_env_step_failure_stops(tmp_path):
    runner = Recorder(codes=[0, 1])
    code, out = call(["env", "--data-dir", tmp_path, "--yes"], runner=runner)
    assert code == ExitCode.INTERNAL and len(runner.calls) == 2
    assert "error:" in out


@pytest.mark.parametrize("version", [(3, 10), (3, 14)])
def test_env_rejects_unsupported_python(tmp_path, monkeypatch, version):
    monkeypatch.setattr(install, "python_version", lambda: version)
    code, out = call(["env", "--data-dir", tmp_path, "--yes"], runner=Recorder())
    assert code == ExitCode.USAGE and "3.11" in out


def test_model_dry_run_lists_sizes_without_network(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    code, out = call(["model", "small", "turbo", "large-v3", "--data-dir", tmp_path])
    assert code == 0
    assert "486.2 MB" in out and "3.09 GB" in out
    assert "total: 5.20 GB" in out
    assert "536b0662742c02347bc0e980a01041f333bce120" in out
    assert not (tmp_path / "models").exists()


def test_model_yes_calls_downloader_with_pinned_revision(tmp_path):
    calls = []

    def downloader(**kwargs):
        calls.append(kwargs)
        target = Path(kwargs["local_dir"])
        target.mkdir(parents=True, exist_ok=True)
        for file in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt"):
            (target / file).write_bytes(b"{}")
        return str(target)

    code, out = call(["model", "small", "--data-dir", tmp_path, "--yes"], downloader=downloader)
    assert code == 0
    assert calls == [
        {
            "repo_id": "Systran/faster-whisper-small",
            "revision": "536b0662742c02347bc0e980a01041f333bce120",
            "local_dir": str(tmp_path / "models" / "small"),
            "allow_patterns": list(install.ALLOW_PATTERNS),
        }
    ]
    assert "small" in out


def test_model_dry_run_skips_installed_model(models_dir):
    # models_dir holds turbo; found in the Task 10 end-to-end run, where the dry run
    # announced a 1.62 GB download for a model that was already in place.
    code, out = call(["model", "turbo", "small", "large-v3", "--data-dir", models_dir.parent])
    assert code == 0
    assert "turbo: already installed, nothing to download" in out
    assert "small: already installed, nothing to download" in out
    assert "large-v3: 3.09 GB" in out
    assert "total: 3.09 GB" in out


def test_model_dry_run_with_everything_installed_says_so(models_dir):
    code, out = call(["model", "turbo", "--data-dir", models_dir.parent])
    assert code == 0
    assert out.endswith("Nothing to download.\n")
    assert "total" not in out and "--yes" not in out


def test_model_yes_does_not_download_installed_model(models_dir):
    calls = []
    code, out = call(
        ["model", "turbo", "--data-dir", models_dir.parent, "--yes"],
        downloader=lambda **kwargs: calls.append(kwargs),
    )
    assert code == 0
    assert calls == []
    assert "ok: turbo already installed" in out


def test_model_yes_incomplete_download_fails(tmp_path):
    code, _ = call(["model", "small", "--data-dir", tmp_path, "--yes"], downloader=lambda **k: "")
    assert code == ExitCode.NO_MODEL


def test_model_yes_without_hub_is_no_env(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "huggingface_hub", None)
    code, out = call(["model", "small", "--data-dir", tmp_path, "--yes"])
    assert code == ExitCode.NO_ENV and "env" in out


def test_unknown_model_name_is_usage(tmp_path):
    code, _ = call(["model", "huge", "--data-dir", tmp_path])
    assert code == ExitCode.USAGE


def test_check_runs_model_on_silence(models_dir):
    backend = FakeBackend(segments=[])
    code, out = call(["check", "small", "--data-dir", models_dir.parent], backend=backend)
    assert code == 0
    assert out == "ok: small loaded and ran on cpu\n"
    assert backend.loads[0][1:] == ("cpu", "int8")
    audio = backend.transcribe_calls[0]["audio"]
    assert hasattr(audio, "read")


def test_check_missing_model_is_no_model(models_dir):
    code, _ = call(["check", "large-v3", "--data-dir", models_dir.parent], backend=FakeBackend())
    assert code == ExitCode.NO_MODEL


def test_setup_script_help_runs_from_any_directory(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0 and "env" in result.stdout and "model" in result.stdout


def test_setup_output_survives_a_cp1252_console(tmp_path):
    # Final review: the dry run prints the data folder, which holds the user's profile name.
    raw = io.BytesIO()
    stdout = io.TextIOWrapper(raw, encoding="cp1252")
    data_dir = tmp_path / "Kullanıcı Şükrü"
    code = install.main(
        ["model", "small", "--data-dir", str(data_dir)], stdout=stdout, stderr=io.StringIO()
    )
    stdout.flush()
    assert code == 0
    assert "Kullanıcı Şükrü" in raw.getvalue().decode("utf-8")


@pytest.mark.parametrize("script", ["transcribe.py", "setup_env.py"])
def test_entry_scripts_write_no_bytecode(tmp_path, script):
    # The plugin folder must stay unchanged: nothing is written under ${CLAUDE_PLUGIN_ROOT}.
    import shutil

    copy = tmp_path / "scripts"
    shutil.copytree(SCRIPT.parent, copy, ignore=shutil.ignore_patterns("__pycache__"))
    env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
    subprocess.run(
        [sys.executable, str(copy / script), "--help"],
        capture_output=True,
        check=True,
        env=env,
    )
    assert list(copy.rglob("__pycache__")) == []
