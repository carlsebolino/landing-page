"""Use disposable Git repositories for pre-push integration tests."""

import os
import shutil
import subprocess
import tempfile
import venv
from collections.abc import Iterator
from pathlib import Path

import pytest

from scripts.locks import ROOT
from scripts.pre_push import outgoing

ZERO = b"0" * 40
TIP = b"a" * 40

# The disposable commits use a small stand-in for the full suite so that
# coverage running these tests never recursively invokes itself.
RUNNER = """\
import os
import subprocess
import sys
from pathlib import Path

if sys.argv[1:] != ["all"] or Path("untracked").exists():
    sys.exit(2)
head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
with Path(os.environ["CHECK_LOG"]).open("a", encoding="utf-8") as log:
    print(head, Path.cwd(), file=log)
Path("report").touch()
sys.exit(0 if Path("state").read_text() == "good" else 7)
"""


def git(*args: str, success: bool = True) -> str:
    executable = shutil.which("git")
    assert executable
    result = subprocess.run(  # noqa: S603
        [executable, *args], capture_output=True, text=True, check=False
    )
    if success:
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()
    assert result.returncode != 0
    return result.stderr


@pytest.fixture
def repository() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as folder, pytest.MonkeyPatch.context() as patch:
        for key in list(os.environ):
            if key.startswith("GIT_"):
                patch.delenv(key)
        root = Path(folder)
        local = root / "local"
        local.mkdir()
        patch.chdir(local)
        patch.setenv("CHECK_LOG", str(root / "checks"))
        git("init", "-q", "-b", "feature/local")
        git("init", "-q", "--bare", "../remote.git")
        git("config", "user.name", "Hook fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("config", "commit.gpgSign", "false")
        git("config", "core.hooksPath", ".githooks")
        git("remote", "add", "fixture", "../remote.git")
        Path(".githooks").mkdir()
        hook = Path(".githooks/pre-push")
        shutil.copy(ROOT / hook, hook)
        hook.chmod(0o755)
        venv.EnvBuilder(with_pip=False).create(local / ".venv")
        Path("scripts").mkdir()
        shutil.copy(ROOT / "scripts/pre_push.py", "scripts")
        Path("scripts/check.py").write_text(RUNNER, encoding="utf-8")
        yield root / "checks"


def commit(state: str) -> str:
    Path("state").write_text(state, encoding="utf-8")
    git("add", "scripts/check.py", "state")
    git("commit", "-qm", state)
    return git("rev-parse", "HEAD")


def checked(log: Path) -> list[str]:
    calls = [
        line.split(" ", 1) for line in log.read_text(encoding="utf-8").splitlines()
    ]
    assert all(not Path(directory).exists() for _, directory in calls)
    assert not Path("report").exists()
    return [tip for tip, _ in calls]


def test_clean_feature_and_deletion(repository: Path) -> None:
    tip = commit("good")
    git("push", "fixture", "HEAD:refs/heads/feature/clean")
    assert git("ls-remote", "fixture").split() == [tip, "refs/heads/feature/clean"]
    git("push", "fixture", ":refs/heads/feature/clean")
    assert not git("ls-remote", "fixture")
    assert checked(repository) == [tip]


def test_protected_destination_blocks_entire_push(repository: Path) -> None:
    commit("good")
    for branch in ("dev", "main"):
        output = git(
            "push",
            "fixture",
            "HEAD:refs/heads/allowed",
            f"HEAD:refs/heads/{branch}",
            success=False,
        )
        assert f"Direct push to refs/heads/{branch} blocked" in output
    assert not repository.exists()
    assert not git("ls-remote", "fixture")


def test_distinct_outgoing_commits_ignore_dirty_files(repository: Path) -> None:
    first = commit("good")
    git("tag", "-a", "first", "-m", "first")
    Path("another").touch()
    git("add", "another")
    second = commit("good")
    Path("state").write_text("bad", encoding="utf-8")
    Path("untracked").touch()
    Path("scripts/check.py").write_text("raise SystemExit(8)", encoding="utf-8")
    git("add", "scripts/check.py")
    before = git("status", "--porcelain")
    git(
        "push",
        "fixture",
        "HEAD:refs/heads/feature/latest",
        "HEAD~1:refs/heads/feature/old",
        "HEAD~1:refs/heads/feature/copy",
        "refs/tags/first",
    )
    assert sorted(checked(repository)) == sorted([first, second])
    assert git("status", "--porcelain") == before
    assert Path("state").read_text() == "bad"


def test_failing_non_head_tip_stops_push(repository: Path) -> None:
    bad = commit("bad")
    commit("good")
    output = git(
        "push",
        "fixture",
        "HEAD:refs/heads/feature/clean",
        "HEAD~1:refs/heads/feature/fails",
        success=False,
    )
    assert "Pre-push validation failed" in output
    assert bad in checked(repository)
    assert not git("ls-remote", "fixture")


@pytest.mark.parametrize("branch", [b"main", b"dev"])
def test_protected_delete_and_force_update(branch: bytes) -> None:
    for source in (b"(delete) " + ZERO, b"HEAD " + TIP):
        with pytest.raises(SystemExit, match="blocked"):
            outgoing([source + b" refs/heads/" + branch + b" " + b"b" * 40])


def test_malformed_input_fails_closed() -> None:
    for row in (
        b"partial",
        b"HEAD -x refs/heads/test " + ZERO,
        b"HEAD " + ZERO + b" refs/heads/test " + TIP,
    ):
        with pytest.raises(SystemExit):
            outgoing([row])
