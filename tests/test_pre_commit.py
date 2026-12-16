"""Exercise staged checks against real indexes in disposable repositories."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from scripts import pre_commit
from scripts.locks import ROOT


@pytest.fixture
def repo() -> Iterator[Path]:
    # An inherited alternate index must never redirect fixture writes.
    with tempfile.TemporaryDirectory() as folder, pytest.MonkeyPatch.context() as patch:
        for key in list(os.environ):
            if key.startswith("GIT_"):
                patch.delenv(key)
        patch.chdir(folder)
        pre_commit.git("init", "-q")
        pre_commit.git("config", "core.autocrlf", "false")
        shutil.copy(ROOT / "pyproject.toml", folder)
        pre_commit.git("add", "pyproject.toml")
        yield Path(folder)


def run_checks() -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "scripts.pre_commit"],
        env=dict(os.environ, PYTHONPATH=str(ROOT)),
        text=True,
        capture_output=True,
        check=False,
    )


def marker() -> bytes:
    return (
        b"gh"
        + b"p_"
        + hashlib.sha256(b"artificial staged fixture").hexdigest()[:36].encode()
    )


def test_valid_index_ignores_unstaged_edits(repo: Path) -> None:
    staged = {
        "two words.py": b"answer = 42\n",
        "config.yaml": b"answer: 42\n---\nnext: true\n",
        "data.json": b'{"answer": 42}\r\n',
        "empty.txt": b"",
        "image.bin": b"\0" * pre_commit.MAX_BYTES,
    }
    for name, data in staged.items():
        (repo / name).write_bytes(data)
    pre_commit.git("add", ".")
    before = pre_commit.git("ls-files", "--stage")
    (repo / "two words.py").write_bytes(b"answer=42")
    (repo / "pyproject.toml").write_bytes(b"invalid toml")
    (repo / "data.json").write_bytes(b"token = " + marker())
    result = run_checks()
    assert result.returncode == 0, result.stderr
    assert "Pre-commit took" in result.stderr
    assert pre_commit.git("ls-files", "--stage") == before
    assert (repo / "two words.py").read_bytes() == b"answer=42"


def test_video_exception_uses_staged_bytes_and_keeps_scanning(repo: Path) -> None:
    name = pre_commit.VIDEO_PATH.decode()
    path = repo / name
    path.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / name, path)
    pre_commit.git("add", name)
    before = pre_commit.git("ls-files", "--stage")
    path.write_bytes(b"unstaged edit")
    result = run_checks()
    assert result.returncode == 0, result.stderr
    assert pre_commit.git("ls-files", "--stage") == before
    assert path.read_bytes() == b"unstaged edit"

    (repo / "notes.txt").write_bytes(b"token = " + marker() + b"\n")
    pre_commit.git("add", "notes.txt")
    result = run_checks()
    assert result.returncode == 1
    assert "Gitleaks blocked" in result.stderr
    assert marker().decode() not in result.stdout + result.stderr


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("changed", "SHA-256"),
        ("truncated", "size"),
        ("export", "1 MiB"),
        ("symlink", "mode"),
        ("executable", "mode"),
    ],
)
def test_video_exception_is_exact(repo: Path, case: str, reason: str) -> None:
    original = ROOT / pre_commit.VIDEO_PATH.decode()
    name = (
        "assets/" + original.name
        if case == "export"
        else pre_commit.VIDEO_PATH.decode()
    )
    path = repo / name
    path.parent.mkdir(parents=True)
    shutil.copyfile(original, path)
    if case == "changed":
        with path.open("r+b") as stream:
            stream.write(b"\xff")
    if case == "truncated":
        path.write_bytes(b"small replacement\n")
    pre_commit.git("add", name)
    if case in {"symlink", "executable"}:
        mode = "120000" if case == "symlink" else "100755"
        oid = pre_commit.git("rev-parse", ":" + name).decode().strip()
        pre_commit.git("update-index", "--cacheinfo", mode, oid, name)
    shutil.copyfile(original, path)
    result = run_checks()
    assert result.returncode == 1
    assert reason in result.stderr
    assert "fatal:" not in result.stderr


def test_staged_imports_without_local_modules(repo: Path) -> None:
    # Only the changed file is present in the hook's temporary directory.
    path = repo / "example.py"
    imports = "import pytest\n\nfrom config import Config\nfrom scripts import locks\n"
    source = imports + "\nprint(pytest, Config, locks)\n"
    path.write_text(source, encoding="utf-8")
    pre_commit.git("add", path.name)
    result = run_checks()
    assert result.returncode == 0, result.stderr

    path.write_text(source.replace("pytest\n\n", "pytest\n"), encoding="utf-8")
    pre_commit.git("add", path.name)
    result = run_checks()
    assert result.returncode == 1
    assert "Ruff check" in result.stderr


@pytest.mark.parametrize(
    ("name", "data", "reason"),
    [
        ("example.py", b"answer=42\n", "Ruff format"),
        ("example.py", b"import os\n", "Ruff check"),
        ("example.py", b"assert True\n", "Ruff check"),
        ("notes.txt", b"one \r\ntwo\r\n", "trailing whitespace"),
        ("notes.txt", b"one", "one newline"),
        ("notes.txt", b"one\n\n", "one newline"),
        ("data.json", b'{"value": NaN}\n', "invalid JSON"),
        ("data.yml", b"ok: true\n---\nbad: [\n", "invalid YML"),
        ("data.yaml", b"bad: [\n", "invalid YAML"),
        ("notes.txt", b"<<<<<<< HEAD\n", "conflict marker"),
        ("file.bin", b"\0" * (pre_commit.MAX_BYTES + 1), "1 MiB"),
        ("config.txt", b"token = " + marker() + b"\n", "Gitleaks blocked"),
    ],
    ids=[
        "format",
        "lint",
        "project-rules",
        "spaces",
        "missing-lf",
        "extra-lf",
        "json",
        "yml",
        "yaml",
        "conflict",
        "size",
        "secret",
    ],
)
def test_bad_index_blocks_despite_clean_worktree(
    repo: Path, name: str, data: bytes, reason: str
) -> None:
    path = repo / name
    path.write_bytes(data)
    pre_commit.git("add", name)
    path.write_bytes(b"{}\n")
    result = run_checks()
    assert result.returncode == 1
    assert reason in result.stderr
    assert marker().decode() not in result.stdout + result.stderr
    assert pre_commit.git("show", ":" + name) == data
    assert path.read_bytes() == b"{}\n"
