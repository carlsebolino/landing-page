"""Rehearse PR checks against real merge objects in disposable repositories."""

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from scripts.check import ROOT

REPO = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"


def git(*args: str) -> str:
    executable = shutil.which("git")
    assert executable
    return subprocess.check_output(  # noqa: S603
        [executable, *args], text=True, stderr=subprocess.PIPE
    ).strip()


def snapshot(*parents: str) -> str:
    git("add", "-A")
    args = [part for parent in parents for part in ("-p", parent)]
    return git("commit-tree", git("write-tree"), "-m", "fixture", *args)


@pytest.fixture
def checker() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as folder, pytest.MonkeyPatch.context() as patch:
        for key in list(os.environ):
            if key.startswith("GIT_"):
                patch.delenv(key)
        script = ROOT / "scripts/git_checks.py"
        checkout = Path(folder) / "checkout"
        checkout.mkdir()
        patch.chdir(checkout)
        git("init", "-q", "-b", "dev")
        git("config", "user.name", "PR fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("config", "commit.gpgSign", "false")
        git("update-ref", "HEAD", snapshot())
        patch.setenv("BUILD_REPOSITORY_PROVIDER", "TfsGit")
        patch.setenv("SYSTEM_TEAMPROJECTID", REPO)
        patch.setenv("VALIDATOR_PROJECT_ID", REPO)
        patch.setenv("VALIDATOR_REPOSITORY_ID", REPO)
        patch.setenv("BUILD_REPOSITORY_ID", REPO)
        patch.setenv("BUILD_REASON", "PullRequest")
        patch.setenv("BUILD_SOURCEBRANCH", "refs/pull/42/merge")
        patch.setenv("SYSTEM_PULLREQUEST_PULLREQUESTID", "42")
        patch.setenv("SYSTEM_PULLREQUEST_TARGETBRANCH", "refs/heads/dev")
        yield script


def propose(
    checker: Path, overrides: dict[str, str] | None = None, *, divergent: bool = False
) -> int:
    target = git("rev-parse", "HEAD")
    Path("main.py").write_text("answer = 42\n", encoding="utf-8")
    source = snapshot(target)
    if divergent:
        Path("main.py").write_text("answer = 43\n", encoding="utf-8")
    merge = snapshot(target, source)
    git("update-ref", "HEAD", merge)
    env = dict(
        os.environ, BUILD_SOURCEVERSION=merge, SYSTEM_PULLREQUEST_SOURCECOMMITID=source
    )
    env.update(overrides or {})
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-I", "-S", checker],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    print(merge, result.returncode, (result.stdout + result.stderr).strip())
    return result.returncode


@pytest.mark.parametrize("target", ["refs/heads/dev", "refs/heads/main"])
def test_accept_application_change(checker: Path, target: str) -> None:
    assert propose(checker, {"SYSTEM_PULLREQUEST_TARGETBRANCH": target}) == 0


@pytest.mark.parametrize(
    "mismatch",
    [
        {"BUILD_SOURCEVERSION": "a" * 40},
        {"SYSTEM_PULLREQUEST_SOURCECOMMITID": "b" * 40},
        {"BUILD_SOURCEBRANCH": "refs/heads/dev"},
        {"BUILD_REASON": "Manual"},
        {"BUILD_REPOSITORY_PROVIDER": "GitHub"},
        {"SYSTEM_TEAMPROJECTID": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"},
        {"BUILD_REPOSITORY_ID": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"},
    ],
)
def test_reject_wrong_context(checker: Path, mismatch: dict[str, str]) -> None:
    assert propose(checker, mismatch) == 1


def test_main_requires_identical_tree(checker: Path) -> None:
    assert (
        propose(
            checker,
            {"SYSTEM_PULLREQUEST_TARGETBRANCH": "refs/heads/main"},
            divergent=True,
        )
        == 1
    )
