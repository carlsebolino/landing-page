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
def guard() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as folder, pytest.MonkeyPatch.context() as patch:
        for key in list(os.environ):
            if key.startswith("GIT_"):
                patch.delenv(key)
        protected = Path(folder) / "protected.py"
        shutil.copy(ROOT / "scripts/pr_guard.py", protected)
        checkout = Path(folder) / "checkout"
        checkout.mkdir()
        patch.chdir(checkout)
        git("init", "-q", "-b", "dev")
        git("config", "user.name", "PR fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("config", "commit.gpgSign", "false")
        for name in ("pipelines/pr.yml", "scripts/check.py", "scripts/pr_guard.py"):
            Path(name).parent.mkdir(exist_ok=True)
            shutil.copy(ROOT / name, name)
        git("update-ref", "HEAD", snapshot())
        approved = subprocess.check_output(  # noqa: S603
            [sys.executable, "-I", "-S", protected, "--fingerprint"], text=True
        ).strip()
        patch.setenv("VALIDATOR_CONTROLS_SHA256", approved)
        patch.setenv("VALIDATOR_REPOSITORY_ID", REPO)
        patch.setenv("BUILD_REPOSITORY_ID", REPO)
        patch.setenv("BUILD_REASON", "PullRequest")
        patch.setenv("BUILD_SOURCEBRANCH", "refs/pull/42/merge")
        patch.setenv("SYSTEM_PULLREQUEST_PULLREQUESTID", "42")
        patch.setenv("SYSTEM_PULLREQUEST_TARGETBRANCH", "refs/heads/dev")
        yield protected


def propose(
    guard: Path, overrides: dict[str, str] | None = None, *, divergent: bool = False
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
        [sys.executable, "-I", "-S", guard],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    print(merge, result.returncode, (result.stdout + result.stderr).strip())
    return result.returncode


@pytest.mark.parametrize("target", ["refs/heads/dev", "refs/heads/main"])
def test_accept_application_change(guard: Path, target: str) -> None:
    assert propose(guard, {"SYSTEM_PULLREQUEST_TARGETBRANCH": target}) == 0


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        ("pipelines/pr.yml", "steps: [{bash: 'exit 0'}]\n"),
        ("scripts/check.py", "raise SystemExit(0)\n"),
        ("scripts/pr_guard.py", "raise SystemExit(0)\n"),
        ("pytest.py", "raise SystemExit(0)\n"),
    ],
)
def test_reject_bypass(guard: Path, path: str, replacement: str) -> None:
    Path(path).write_text(replacement, encoding="utf-8")
    assert propose(guard) == 1


@pytest.mark.parametrize(
    "mismatch",
    [
        {"BUILD_SOURCEVERSION": "a" * 40},
        {"SYSTEM_PULLREQUEST_SOURCECOMMITID": "b" * 40},
        {"BUILD_SOURCEBRANCH": "refs/heads/dev"},
        {"BUILD_REASON": "Manual"},
        {"VALIDATOR_CONTROLS_SHA256": ""},
        {"BUILD_REPOSITORY_ID": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"},
    ],
)
def test_reject_wrong_context(guard: Path, mismatch: dict[str, str]) -> None:
    assert propose(guard, mismatch) == 1


def test_main_requires_identical_tree(guard: Path) -> None:
    assert (
        propose(
            guard,
            {"SYSTEM_PULLREQUEST_TARGETBRANCH": "refs/heads/main"},
            divergent=True,
        )
        == 1
    )
