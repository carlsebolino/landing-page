"""Rehearse dev CI with synthetic Azure data and disposable staging directories."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml  # type: ignore[import-untyped]

from scripts import (
    artifact,
    branch_policies,
    git_checks,
    locks,
    package,
    validate_main_pr,
)
from scripts import dev_build as ci
from scripts.diagnostics import failure_reason

PROJECT = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
REPO = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
AUTHOR = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
REVIEWER = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
SHA = "a" * 40
GROUP = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
ENV = {
    "TTK_MAINTAINERS_ID": GROUP,
    "VALIDATOR_PROJECT_ID": PROJECT,
    "SYSTEM_TEAMPROJECTID": PROJECT,
    "VALIDATOR_REPOSITORY_ID": REPO,
    "BUILD_REPOSITORY_ID": REPO,
    "VALIDATOR_ORGANIZATION": "example",
    "BUILD_REPOSITORY_PROVIDER": "TfsGit",
    "BUILD_SOURCEBRANCH": "refs/heads/dev",
    "BUILD_SOURCEVERSION": SHA,
    "BUILD_REASON": "IndividualCI",
    "BUILD_BUILDID": "71",
    "SYSTEM_DEFINITIONID": "9",
    "DEV_DEFINITION_ID": "9",
    "SYSTEM_JOBATTEMPT": "1",
    "SYSTEM_STAGEATTEMPT": "1",
}
PR: dict[str, object] = {
    "pullRequestId": 42,
    "repository": {"id": REPO},
    "status": "completed",
    "mergeStatus": "succeeded",
    "targetRefName": "refs/heads/dev",
    "lastMergeCommit": {"commitId": SHA},
    "completionOptions": {"mergeStrategy": "squash", "bypassPolicy": False},
    "createdBy": {"id": AUTHOR},
    "reviewers": [{"id": REVIEWER, "vote": 10, "votedFor": [{"id": GROUP}]}],
}


def test_dev_pipeline() -> None:
    pipeline = yaml.safe_load((locks.ROOT / "pipelines/dev.yml").read_text())
    assert pipeline["trigger"] == {"batch": False, "branches": {"include": ["dev"]}}
    assert pipeline["pr"] == "none"
    (job,) = pipeline["jobs"]
    checkout, python, authorize, build, publish = job["steps"]
    assert checkout["clean"] and checkout["fetchDepth"] == 0
    assert not checkout["persistCredentials"]
    assert python["inputs"]["versionSpec"] == "3.12"
    assert authorize["env"] == {"SYSTEM_ACCESSTOKEN": "$(System.AccessToken)"}
    assert "scripts.dev_build authorize" in authorize["bash"]
    assert "env" not in build and "set -euo pipefail" in build["bash"]
    assert "scripts.locks install dev" in build["bash"]
    assert "scripts.secret_scan install" in build["bash"]
    assert build["bash"].count("scripts.dev_build assemble") == 1
    for step in (authorize, build):
        assert step["target"] == {"commands": "restricted", "settableVariables": "none"}
        assert not step.get("continueOnError")
    assert publish["task"] == "PublishPipelineArtifact@1"
    assert (
        publish["inputs"]["targetPath"] == "$(Build.ArtifactStagingDirectory)/candidate"
    )
    assert "eq(variables['Agent.JobStatus'], 'Succeeded')" in publish["condition"]
    for condition in (job["condition"], publish["condition"]):
        assert "succeeded()" in condition
        assert "eq(variables['Build.SourceBranch'], 'refs/heads/dev')" in condition
        assert "eq(variables['Build.Reason'], 'IndividualCI')" in condition
        assert (
            "eq(variables['System.DefinitionId'], variables['DEV_DEFINITION_ID'])"
            in condition
        )


def test_pinned_checkout(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    git = git_checks.git
    with tempfile.TemporaryDirectory() as directory, monkeypatch.context() as local:
        local.chdir(directory)
        git("init", "-q", "-b", "dev")
        git("config", "user.name", "Build fixture")
        git("config", "user.email", "fixture@example.invalid")
        Path(".gitignore").write_text("ignored.*\n__pycache__/\n")
        for name in (
            "main.py",
            "config.py",
            "app/__init__.py",
            "app/main/routes.py",
            "app/templates/base.html",
            "app/static/css/site.css",
            "app/static/assets/images/logo.png",
            "app/static/assets/video/intro.mp4",
        ):
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture\n")
        git("add", ".")
        tree = git("write-tree").decode().strip()
        sha = git("commit-tree", tree, "-m", "fixture").decode().strip()
        git("update-ref", "HEAD", sha)
        ci.check_checkout(sha)
        with pytest.raises(SystemExit):
            ci.check_checkout(SHA)
        Path("app/main/__pycache__").mkdir()
        Path("app/main/__pycache__/routes.pyc").touch()
        ci.check_checkout(sha)
        for extra in (
            "app/main/ignored.py",
            "app/templates/ignored.html",
            "app/static/css/ignored.css",
            "app/static/assets/images/ignored.png",
            "app/static/assets/video/ignored.mp4",
            "app/static/css/untracked.css",
        ):
            Path(extra).touch()
            with pytest.raises(SystemExit):
                ci.check_checkout(sha)
            Path(extra).unlink()
        Path("main.py").write_text("value = 3\n")
        with pytest.raises(SystemExit):
            ci.check_checkout(sha)
        Path("main.py").write_bytes(b"fixture\n")
        # A reviewed asset rename needs no packaging changes.
        git("mv", "app/static/css/site.css", "app/static/css/theme.css")
        tree = git("write-tree").decode().strip()
        renamed = git("commit-tree", tree, "-m", "rename").decode().strip()
        git("update-ref", "HEAD", renamed)
        ci.check_checkout(renamed)


@pytest.fixture
def staging(monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.delenv("SYSTEM_PULLREQUEST_PULLREQUESTID", raising=False)
    monkeypatch.delenv("SYSTEM_ACCESSTOKEN", raising=False)
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(locks, "system", lambda: "linux")
    with tempfile.TemporaryDirectory() as folder, patch.object(ci, "check_checkout"):
        monkeypatch.setenv("BUILD_ARTIFACTSTAGINGDIRECTORY", folder)
        yield Path(folder)


@pytest.mark.parametrize("status", [200, 201])
def test_member_can_approve_own_dev_pr(staging: Path, status: int) -> None:
    vote = {"id": AUTHOR, "vote": 10, "votedFor": [{"id": GROUP}]}
    authorize(PR | {"reviewers": [vote]}, status=status)
    assert (staging / "approved-dev").is_file()


@pytest.mark.parametrize(
    "change",
    [
        {"votedFor": [{"id": REVIEWER}]},
        {"votedFor": {"id": GROUP}},
        {"votedFor": []},
        {"vote": 0},
        {"isContainer": True},
    ],
)
def test_self_vote_requires_group_credit(
    staging: Path, change: dict[str, object]
) -> None:
    vote = {"id": AUTHOR, "vote": 10, "votedFor": [{"id": GROUP}]}
    with pytest.raises(SystemExit):
        authorize(PR | {"reviewers": [vote | change]})
    assert not (staging / "approved-dev").exists()


def evaluation() -> dict[str, object]:
    return {
        "status": "approved",
        "configuration": {
            "isEnabled": True,
            "isBlocking": True,
            "type": {"id": branch_policies.REVIEWER},
            "settings": {
                "scope": [
                    {"refName": ci.DEV, "matchKind": "Exact", "repositoryId": REPO}
                ],
                "requiredReviewerIds": [GROUP],
                "creatorVoteCounts": True,
            },
        },
    }


@pytest.mark.parametrize("state", ["rejected", "queued", "broken", "notApplicable"])
def test_required_policy_must_pass(staging: Path, state: str) -> None:
    with (
        patch.object(
            validate_main_pr,
            "lookup",
            return_value={"value": [evaluation() | {"status": state}]},
        ),
        patch.dict(os.environ, {"SYSTEM_ACCESSTOKEN": "fixture"}),
    ):
        assert not ci.approved_policy(42, ci.DEV)


def test_wrong_policy_scope_or_group(staging: Path) -> None:
    with (
        patch.object(
            validate_main_pr, "lookup", return_value={"value": [evaluation()]}
        ),
        patch.dict(os.environ, {"SYSTEM_ACCESSTOKEN": "fixture"}),
    ):
        assert not ci.approved_policy(42, "refs/heads/main")
        with patch.dict(os.environ, {"TTK_MAINTAINERS_ID": REVIEWER}):
            assert not ci.approved_policy(42, ci.DEV)


def authorize(pr: dict[str, object], matches: int = 1, status: int = 200) -> None:
    with (
        patch.dict(os.environ, {"SYSTEM_ACCESSTOKEN": "fixture"}),
        patch.object(sys, "argv", ["dev_build", "authorize"]),
        patch.object(ci, "HTTPSConnection") as connect,
        patch.object(
            validate_main_pr, "lookup", side_effect=[pr, {"value": [evaluation()]}]
        ) as lookup,
    ):
        response = connect.return_value.getresponse.return_value
        response.status = status
        response.read.return_value = json.dumps(
            {"results": [{SHA: [{"pullRequestId": 42}] * matches}]}
        ).encode()
        ci.main()
        base = f"/example/{PROJECT}/_apis/git/repositories/{REPO}"
        request = connect.return_value.request.call_args
        assert request.args == ("POST", f"{base}/pullrequestquery?api-version=7.1")
        assert json.loads(request.kwargs["body"]) == {
            "queries": [{"type": "lastMergeCommit", "items": [SHA]}]
        }
        assert lookup.call_args_list[0].args == (
            f"{base}/pullrequests/42?api-version=7.1",
            "fixture",
        )
        assert f"CodeReviewId/{PROJECT}/42" in lookup.call_args_list[1].args[0]


@pytest.mark.parametrize(
    "key,value",
    [
        ("BUILD_REASON", "PullRequest"),
        ("BUILD_REASON", "Manual"),
        ("BUILD_SOURCEBRANCH", "refs/heads/main"),
        ("BUILD_SOURCEBRANCH", "refs/pull/42/merge"),
        ("BUILD_REPOSITORY_PROVIDER", "GitHub"),
        ("SYSTEM_PULLREQUEST_PULLREQUESTID", "42"),
        ("SYSTEM_TEAMPROJECTID", REPO),
        ("BUILD_REPOSITORY_ID", PROJECT),
        ("SYSTEM_DEFINITIONID", "12"),
        ("BUILD_SOURCEVERSION", "0" * 40),
        ("SYSTEM_JOBATTEMPT", "2"),
        ("SYSTEM_STAGEATTEMPT", "2"),
    ],
)
def test_untrusted_build_rejected(staging: Path, key: str, value: str) -> None:
    with patch.dict(os.environ, {key: value}), patch.object(ci, "authorize") as guard:
        with pytest.raises(SystemExit):
            authorize(PR)
        guard.assert_not_called()
    assert not list(staging.iterdir())


@pytest.mark.parametrize(
    "change",
    [
        {"pullRequestId": 43},
        {"targetRefName": "refs/heads/main"},
        {"repository": {"id": PROJECT}},
        {"forkSource": {}},
        {"status": "active"},
        {"mergeStatus": "failed"},
        {"lastMergeCommit": {"commitId": "b" * 40}},
        {"completionOptions": {"bypassPolicy": True}},
        {"reviewers": []},
        {"completionOptions": {"mergeStrategy": "noFastForward"}},
        {"reviewers": [{"id": REVIEWER, "vote": 10}]},
        {"reviewers": [{"id": REVIEWER, "vote": 0, "votedFor": [{"id": GROUP}]}]},
        {"reviewers": [{"id": AUTHOR, "vote": 10}]},
        {"reviewers": [{"id": REVIEWER, "vote": 10, "isContainer": True}]},
        {"reviewers": [{"id": REVIEWER, "vote": 10}, {"id": AUTHOR, "vote": -5}]},
    ],
)
def test_unapproved_commit_rejected(staging: Path, change: dict[str, object]) -> None:
    with pytest.raises(SystemExit):
        authorize(PR | change)
    assert not list(staging.iterdir())


@pytest.mark.parametrize(
    "matches,status,message",
    [
        (0, 200, "Merge query found no PR"),
        (2, 200, "Merge query found multiple PRs"),
        (0, 201, "Merge query found no PR"),
        (2, 201, "Merge query found multiple PRs"),
        (1, 202, "Merge query failed \\(HTTP 202\\)"),
        (1, 403, "Merge query failed \\(HTTP 403\\)"),
    ],
)
def test_no_unique_completed_pr(
    staging: Path, matches: int, status: int, message: str
) -> None:
    with pytest.raises(SystemExit, match=message):
        authorize(PR, matches, status)
    assert not list(staging.iterdir())


@pytest.mark.parametrize(
    "change,message",
    [
        (
            {"completionOptions": {}},
            "Dev PR authorization failed (missing mergeStrategy).",
        ),
        ({"reviewers": []}, "PR votes do not confirm maintainer approval."),
    ],
)
def test_pr_diagnostic(staging: Path, change: dict[str, object], message: str) -> None:
    with pytest.raises(SystemExit) as error:
        authorize(PR | change)
    assert str(error.value) == message
    assert not list(staging.iterdir())


@pytest.mark.parametrize(
    "policy,status,body,message",
    [
        (False, 401, b"private", "PR details lookup failed (HTTP 401)."),
        (
            False,
            200,
            b"private",
            "PR details lookup failed (invalid response encoding or JSON).",
        ),
        (True, 403, b"private", "Branch policy evaluation failed (HTTP 403)."),
        (
            True,
            200,
            b'{"value":[{}]}',
            "Branch policy evaluation failed (missing configuration).",
        ),
    ],
)
def test_lookup_diagnostics(
    staging: Path,
    capsys: pytest.CaptureFixture[str],
    policy: bool,
    status: int,
    body: bytes,
    message: str,
) -> None:
    with (
        patch.dict(os.environ, {"SYSTEM_ACCESSTOKEN": "fixture-token"}),
        patch.object(sys, "argv", ["dev_build", "authorize"]),
        patch.object(ci, "merge_pr_id", return_value=42),
        patch.object(validate_main_pr, "HTTPSConnection") as connect,
    ):
        details = MagicMock(status=200)
        details.read.return_value = json.dumps(PR).encode()
        failure = MagicMock(status=status)
        failure.read.return_value = body
        connect.return_value.getresponse.side_effect = (
            [details, failure] if policy else [failure]
        )
        with pytest.raises(SystemExit) as error:
            ci.main()
    assert str(error.value) == message
    assert capsys.readouterr() == ("", "")
    assert not list(staging.iterdir())


def test_safe_diagnostics(staging: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VALIDATOR_ORGANIZATION")
    with pytest.raises(SystemExit, match="missing VALIDATOR_ORGANIZATION"):
        authorize(PR)
    assert failure_reason(KeyError("private")) == "missing required field"
    assert failure_reason(TimeoutError("private")) == "request timed out"
    assert not list(staging.iterdir())


@pytest.mark.parametrize(
    "failure", ["", "checks", "build", "scan", "startup", "mutated", "stale"]
)
def test_publish_only_verified_zip(staging: Path, failure: str) -> None:
    authorize(PR)
    candidate = staging / "candidate"
    if failure == "stale":
        (staging / "approved-dev").write_text("70 " + SHA)
    events: list[str] = []

    def step(name: str) -> None:
        assert not candidate.exists()
        events.append(name)
        if failure == name:
            raise SystemExit(1)

    def checks_run(command: list[str], *, check: bool) -> None:
        step("checks")
        assert check
        assert command[:3] == [sys.executable, "-m", "scripts.pr_checks"]
        output = Path(command[3])
        output.mkdir()
        (output / "tests.xml").write_text("<testsuite/>")
        (output / "summary.md").write_text("Passed")

    def build(path: Path, run: str) -> None:
        step("build")
        assert run == "71"
        path.write_bytes(b"fixture")

    def scan(path: Path, run: str, report: Path) -> None:
        step("scan")
        assert path.read_bytes() == b"fixture" and run == "71"
        report.write_text(
            json.dumps(
                {
                    "metadata": {
                        "component": {
                            "name": "release.zip",
                            "version": run,
                            "hashes": [
                                {
                                    "alg": "SHA-256",
                                    "content": hashlib.sha256(
                                        path.read_bytes()
                                    ).hexdigest(),
                                }
                            ],
                        }
                    }
                }
            )
        )

    def verify(path: Path, run: str) -> None:
        step("startup")
        assert path.read_bytes() == b"fixture" and run == "71"
        if failure == "mutated":
            path.write_bytes(b"changed")

    with (
        patch.object(sys, "argv", ["dev_build", "assemble"]),
        patch.object(subprocess, "run", side_effect=checks_run) as checks,
        patch.object(git_checks, "git", return_value=b"b" * 40),
        patch.object(package, "build", side_effect=build),
        patch.object(artifact, "inspect_zip", side_effect=scan),
        patch.object(package, "verify", side_effect=verify),
    ):
        if failure:
            with pytest.raises(SystemExit) as error:
                ci.main()
            messages = {
                "checks": "Dev quality checks failed",
                "build": "Dev ZIP build failed",
                "scan": "Dev ZIP scan and inventory failed",
                "startup": "Dev ZIP startup and probes failed",
                "mutated": "Package changed",
                "stale": "Approval does not match",
            }
            assert messages[failure] in str(error.value)
            assert not candidate.exists()
            assert ("build" in events) == (failure not in {"checks", "stale"})
            return
        ci.main()
        with pytest.raises(SystemExit):
            ci.main()
        checks.assert_called_once()
    assert events == ["checks", "build", "scan", "startup"]
    assert {item.name for item in candidate.iterdir()} == {
        "release.zip",
        "runtime.cdx.json",
        "tests.xml",
        "summary.md",
        "manifest.json",
    }
    assert (candidate / "release.zip").read_bytes() == b"fixture"
