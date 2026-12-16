"""Gate and assemble a single Linux candidate in the protected dev CI job."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

from scripts import (
    artifact,
    branch_policies,
    git_checks,
    locks,
    package,
    provenance,
    validate_main_pr,
)

DEV = "refs/heads/dev"
SAFE_FIELDS = frozenset(
    [
        "results",
        "pullRequestId",
        "status",
        "mergeStatus",
        "targetRefName",
        "repository",
        "id",
        "lastMergeCommit",
        "commitId",
        "completionOptions",
        "mergeStrategy",
        "reviewers",
        "configuration",
        "isEnabled",
        "isBlocking",
        "type",
        "settings",
        "scope",
        "BUILD_SOURCEVERSION",
        "BUILD_REASON",
        "BUILD_SOURCEBRANCH",
        "BUILD_REPOSITORY_PROVIDER",
        "SYSTEM_JOBATTEMPT",
        "SYSTEM_STAGEATTEMPT",
        "BUILD_BUILDID",
        "DEV_DEFINITION_ID",
        "SYSTEM_DEFINITIONID",
        "SYSTEM_TEAMPROJECTID",
        "BUILD_REPOSITORY_ID",
        "BUILD_ARTIFACTSTAGINGDIRECTORY",
        "VALIDATOR_ORGANIZATION",
        "VALIDATOR_PROJECT_ID",
        "VALIDATOR_REPOSITORY_ID",
        "TTK_MAINTAINERS_ID",
        "SYSTEM_ACCESSTOKEN",
    ]
)


class VerificationError(ValueError):
    """Safe diagnostic for dev CI. Other release callers still catch ValueError."""


def failure_reason(error: Exception) -> str:
    # Never format raw exceptions, response data, URLs or arbitrary missing keys.
    if isinstance(error, validate_main_pr.LookupStatusError):
        return f"HTTP {error.status:d}"
    if isinstance(error, KeyError):
        key = error.args[0] if error.args else None
        if isinstance(key, str) and key in SAFE_FIELDS:
            return f"missing {key}"
        return "missing required field"
    if isinstance(error, (json.JSONDecodeError, UnicodeDecodeError)):
        return "invalid response encoding or JSON"
    if isinstance(error, TimeoutError):
        return "request timed out"
    if isinstance(error, subprocess.SubprocessError):
        return "subprocess failed"
    if isinstance(error, (OSError, HTTPException)):
        return "connection or I/O failure"
    return "invalid metadata"


@contextmanager
def diagnose(step: str) -> Iterator[None]:
    try:
        yield
    except VerificationError:
        raise
    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        HTTPException,
        RecursionError,
        subprocess.SubprocessError,
    ) as exc:
        raise VerificationError(f"{step} failed ({failure_reason(exc)}).") from None


def check_checkout(commit: str) -> None:
    git = git_checks.git
    if git("rev-parse", "HEAD").decode().strip() != commit or git(
        "status", "--porcelain", "--untracked-files=all"
    ):
        raise SystemExit("Checkout differs from the integrated commit.")
    package.application_files(Path.cwd())


def check_context() -> str:
    env = os.environ
    commit = env["BUILD_SOURCEVERSION"]
    if not (
        locks.system() == "linux"
        and env["BUILD_REASON"] == "IndividualCI"
        and env["BUILD_SOURCEBRANCH"] == DEV
        and env["BUILD_REPOSITORY_PROVIDER"] == "TfsGit"
        and env["SYSTEM_JOBATTEMPT"] == "1"
        and env["SYSTEM_STAGEATTEMPT"] == "1"
        and not env.get("SYSTEM_PULLREQUEST_PULLREQUESTID")
        and re.fullmatch(r"[1-9][0-9]*", env["BUILD_BUILDID"])
        and re.fullmatch(r"[1-9][0-9]*", env["DEV_DEFINITION_ID"])
        and env["SYSTEM_DEFINITIONID"] == env["DEV_DEFINITION_ID"]
        and re.fullmatch(r"[0-9a-f]{40}", commit)
        and commit != "0" * 40
    ):
        raise SystemExit("Expected a first-attempt protected dev CI run.")
    for actual, approved in (
        ("SYSTEM_TEAMPROJECTID", "VALIDATOR_PROJECT_ID"),
        ("BUILD_REPOSITORY_ID", "VALIDATOR_REPOSITORY_ID"),
    ):
        if validate_main_pr.identifier(env[actual]) != validate_main_pr.identifier(
            env[approved]
        ):
            raise SystemExit("Unexpected project or repository.")
    check_checkout(commit)
    return commit


def merge_pr_id(base: str, commit: str, token: str) -> int:
    # The query is read-only. Match the commit that completed the PR, including squash.
    connection = HTTPSConnection("dev.azure.com", timeout=10)
    try:
        connection.request(
            "POST",
            f"{base}/pullrequestquery?api-version=7.1",
            body=json.dumps(
                {"queries": [{"type": "lastMergeCommit", "items": [commit]}]}
            ),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        response = connection.getresponse()
        # Azure also returns 201 for this POST. Both require an exact PR match.
        if response.status not in (200, 201):
            raise validate_main_pr.LookupStatusError(response.status)
        (result,) = json.loads(response.read())["results"]
        if not isinstance(result, dict):
            raise TypeError("Invalid merge query result")
        matches = result.get(commit, [])
        if not isinstance(matches, list):
            raise TypeError("Invalid PR matches")
        if not matches:
            raise VerificationError("Merge query found no PR for the build commit.")
        if len(matches) != 1:
            raise VerificationError(
                "Merge query found multiple PRs for the build commit."
            )
        (match,) = matches
        number = match["pullRequestId"]
        if type(number) is not int or number <= 0:
            raise ValueError("Invalid PR ID")
        return number
    finally:
        connection.close()


def merged_pr(base: str, commit: str, token: str) -> object:
    with diagnose("Merge query"):
        number = merge_pr_id(base, commit, token)
    with diagnose("PR details lookup"):
        pr = validate_main_pr.lookup(
            f"{base}/pullrequests/{number}?api-version=7.1", token
        )
    if not isinstance(pr, dict) or pr.get("pullRequestId") != number:
        raise SystemExit("Inconsistent pull request identity.")
    return pr


def credited_to_maintainers(groups: object) -> bool:
    """Check Azure's vote attribution against the protected group identity."""
    if not isinstance(groups, list) or not os.environ.get("TTK_MAINTAINERS_ID"):
        return False
    expected = validate_main_pr.identifier(os.environ["TTK_MAINTAINERS_ID"])
    return any(
        isinstance(group, dict)
        and isinstance(group.get("id"), str)
        and group["id"].lower() == expected
        for group in groups
    )


def pr_approved(reviewers: object) -> bool:
    if not isinstance(reviewers, list):
        return False
    approved = False
    for reviewer in reviewers:
        if not isinstance(reviewer, dict):
            return False
        vote = reviewer.get("vote")
        if type(vote) is not int or vote not in (0, 5, 10):
            return False
        if not vote or reviewer.get("isContainer", False) is not False:
            continue
        validate_main_pr.identifier(reviewer["id"])
        # Apply the same group attribution rule to authors and other reviewers.
        if credited_to_maintainers(reviewer.get("votedFor")):
            approved = True
    return approved


def approved_policy(pr_id: int, target: str) -> bool:
    """Require the completed PR's blocking maintainer policy, not just a vote."""
    env = os.environ
    project = validate_main_pr.identifier(env["VALIDATOR_PROJECT_ID"])
    group = validate_main_pr.identifier(env["TTK_MAINTAINERS_ID"])
    repo = validate_main_pr.identifier(env["VALIDATOR_REPOSITORY_ID"])
    result = validate_main_pr.lookup(
        f"/{env['VALIDATOR_ORGANIZATION']}/{project}/_apis/policy/evaluations"
        f"?artifactId=vstfs:///CodeReview/CodeReviewId/{project}/{pr_id}"
        "&api-version=7.1-preview.1",
        env["SYSTEM_ACCESSTOKEN"],
    )
    if not isinstance(result, dict) or not isinstance(result.get("value"), list):
        return False
    found = False
    for evaluation in result["value"]:
        config = evaluation["configuration"]
        if config["isEnabled"] is True and config["isBlocking"] is True:
            if evaluation["status"] != "approved":
                return False
            if config["type"]["id"] == branch_policies.REVIEWER:
                rule = config["settings"]
                if not (
                    branch_policies.maintainer_rule(rule, group)
                    and branch_policies.exact_scope(
                        rule["scope"], repo, target.removeprefix("refs/heads/")
                    )
                ):
                    return False
                found = True
    return found


def authorize(commit: str) -> None:
    env = os.environ
    organization = env["VALIDATOR_ORGANIZATION"]
    token = env["SYSTEM_ACCESSTOKEN"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", organization) or not token.strip():
        raise SystemExit("Invalid CI lookup configuration.")
    project = validate_main_pr.identifier(env["VALIDATOR_PROJECT_ID"])
    repo = validate_main_pr.identifier(env["VALIDATOR_REPOSITORY_ID"])
    base = f"/{organization}/{project}/_apis/git/repositories/{repo}"
    pr = merged_pr(base, commit, token)
    if not (
        isinstance(pr, dict)
        and pr["status"] == "completed"
        and pr["mergeStatus"] == "succeeded"
        and pr["targetRefName"] == DEV
        and pr["repository"]["id"] == repo
        and pr["lastMergeCommit"]["commitId"] == commit
        and "forkSource" not in pr
        and isinstance(pr["completionOptions"], dict)
        and pr["completionOptions"].get("bypassPolicy", False) is False
        and not pr["completionOptions"].get("bypassReason")
        and pr["completionOptions"]["mergeStrategy"] == "squash"
    ):
        raise SystemExit(
            "PR details must confirm a squash merge into dev without bypass."
        )
    with diagnose("TTK_MAINTAINERS_ID validation"):
        validate_main_pr.identifier(env["TTK_MAINTAINERS_ID"])
    with diagnose("PR reviewer validation"):
        if not pr_approved(pr["reviewers"]):
            raise SystemExit("PR votes do not confirm maintainer approval.")
    with diagnose("Branch policy evaluation"):
        if not approved_policy(pr["pullRequestId"], DEV):
            raise SystemExit("Blocking policies do not confirm maintainer approval.")
    print(f"Confirmed completed dev PR for {commit}.")


def digest(path: Path) -> bytes:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").digest()


def assemble(commit: str, build_id: str, staging: Path) -> None:
    candidate = staging / "candidate"
    if candidate.exists() or "SYSTEM_ACCESSTOKEN" in os.environ:
        raise SystemExit("Use a fresh staging directory and a token-free build step.")
    with tempfile.TemporaryDirectory(dir=staging) as folder:
        ready = Path(folder) / "ready"
        # The reporting runner executes ALL_CHECKS and retains sanitized evidence.
        subprocess.run(  # noqa: S603
            [sys.executable, "-m", "scripts.pr_checks", str(ready)], check=True
        )
        check_checkout(commit)
        archive = ready / "release.zip"
        report = ready / "runtime.cdx.json"
        package.build(archive, build_id)
        original = digest(archive)
        artifact.inspect_zip(archive, build_id, report)
        package.verify(archive, build_id)
        check_checkout(commit)
        if (
            digest(archive) != original
            or not report.is_file()
            or {p.name for p in ready.iterdir()} != set(provenance.FILES)
        ):
            raise SystemExit("Package changed or inventory missing.")
        provenance.write(ready, build_id, commit)
        ready.rename(candidate)


def main() -> None:
    try:
        with diagnose("CI context and checkout"):
            commit = check_context()
            build_id = os.environ["BUILD_BUILDID"]
            staging = Path(os.environ["BUILD_ARTIFACTSTAGINGDIRECTORY"])
        # A one-use handoff within the same clean job, never part of the artifact.
        receipt = staging / "approved-dev"
        expected = f"{build_id} {commit}"
        match sys.argv[1:]:
            case ["authorize"]:
                with diagnose("Dev PR authorization"):
                    authorize(commit)
                with (
                    diagnose("Saving dev approval"),
                    receipt.open("x", encoding="ascii") as stream,
                ):
                    stream.write(expected)
            case ["assemble"]:
                with diagnose("Reading dev approval"):
                    if receipt.read_text(encoding="ascii") != expected:
                        raise SystemExit("Approval does not match this run and commit.")
                    receipt.unlink()
                with diagnose("Dev candidate assembly"):
                    assemble(commit, build_id, staging)
            case _:
                raise SystemExit("Use authorize or assemble.")
    except VerificationError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
