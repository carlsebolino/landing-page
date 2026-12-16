"""Protected release entry points. PR and slot jobs use an administrator-owned copy."""

import json
import os
import re
import sqlite3
import sys
import time
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
from pathlib import Path
from subprocess import SubprocessError

from scripts import dev_build, package, pr_guard, provenance, slots, validate_main_pr
from scripts.reservation import Pin

MAIN = "refs/heads/main"


def context(action: str) -> Pin:
    env = os.environ
    pin = Pin(
        provenance.Run.configured(env["DEV_RUN"], env["DEV_COMMIT"], env["DEV_TREE"]),
        env["MANIFEST_SHA256"],
    )
    if (
        env["BUILD_REPOSITORY_ID"] != pin.run.repository
        or env["SYSTEM_TEAMPROJECTID"] != pin.run.project
        or env["BUILD_REPOSITORY_PROVIDER"] != "TfsGit"
        or not re.fullmatch("[0-9a-f]{64}", pin.manifest)
    ):
        raise ValueError("Foreign release context")
    if action == "gate":
        if env["SYSTEM_DEFINITIONID"] != env["STAGING_GATE_DEFINITION_ID"]:
            raise ValueError("Wrong PR gate definition")
        return pin
    staging = action == "stage"
    if not (
        env["BUILD_SOURCEBRANCH"] == (dev_build.DEV if staging else MAIN)
        and env["BUILD_REASON"] == ("Manual" if staging else "IndividualCI")
        and env["SYSTEM_DEFINITIONID"]
        == env["STAGING_DEFINITION_ID" if staging else "PROMOTION_DEFINITION_ID"]
        and re.fullmatch("[1-9][0-9]*", env["BUILD_BUILDID"])
        and env["SYSTEM_STAGEATTEMPT"] == env["SYSTEM_JOBATTEMPT"] == "1"
        and not env.get("SYSTEM_PULLREQUEST_PULLREQUESTID")
    ):
        raise ValueError("Unauthorized release job")
    return pin


def completed_pr(pin: Pin, merge: str, target: str) -> int:
    org = os.environ["VALIDATOR_ORGANIZATION"]
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9-]*", org) or not re.fullmatch(
        "[a-f0-9]{40}", merge
    ):
        raise ValueError("Invalid merge lookup")
    run = pin.run
    base = f"/{org}/{run.project}/_apis/git/repositories/{run.repository}"
    pr = dev_build.merged_pr(base, merge, os.environ["SYSTEM_ACCESSTOKEN"])
    if not (
        isinstance(pr, dict)
        and pr["status"] == "completed"
        and pr["mergeStatus"] == "succeeded"
        and pr["repository"]["id"] == run.repository
        and "forkSource" not in pr
        and pr["targetRefName"] == MAIN
        and pr["sourceRefName"] == dev_build.DEV
        and pr["lastMergeCommit"]["commitId"] == merge
        and pr["lastMergeSourceCommit"]["commitId"] == run.commit
        and pr["lastMergeTargetCommit"]["commitId"] == target
        and pr["completionOptions"]["mergeStrategy"] == "noFastForward"
        and pr["completionOptions"].get("bypassPolicy", False) is False
        and not pr["completionOptions"].get("bypassReason")
        and dev_build.independent_approval(
            validate_main_pr.identifier(pr["createdBy"]["id"]), pr["reviewers"]
        )
    ):
        raise ValueError("Not the approved promotion")
    return int(pr["pullRequestId"])


def receipt(pin: Pin, merge: str, target: str, digest: str) -> dict[str, str]:
    if not re.fullmatch("[a-f0-9]{40}", target) or target in {
        merge,
        pin.run.commit,
        "0" * 40,
    }:
        raise ValueError("Invalid target parent")
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Invalid tested digest")
    return {
        "promotion": os.environ["BUILD_BUILDID"],
        "merge": merge,
        "target": target,
        "source": pin.run.commit,
        "tree": pin.run.tree,
        "devRun": pin.run.run,
        "manifestSha256": pin.manifest,
        "zipSha256": digest,
    }


def validate_merge(pin: Pin, merge: str, folder: Path) -> None:
    """Isolated hosted validation. Never run build, deploy or swap here."""
    from scripts import pr_checks

    dev_build.check_checkout(merge)
    parents = pr_guard.git("show", "-s", "--format=%P", "HEAD").decode().split()
    if len(parents) != 2 or parents[1] != pin.run.commit or parents[0] == parents[1]:
        raise ValueError("Unexpected main parents")
    for ref in ("HEAD", "HEAD^2"):
        if pr_guard.git("rev-parse", ref + "^{tree}").decode().strip() != pin.run.tree:
            raise ValueError("Divergent promotion tree")
    output = Path(os.environ["AGENT_TEMPDIRECTORY"]) / "main-results"
    if pr_checks.run(output):
        raise ValueError("Main validation failed")
    dev_build.check_checkout(merge)
    ttl = timedelta(seconds=int(os.environ["EVIDENCE_TTL_SECONDS"]))
    digest = provenance.verify(folder, pin.run, pin.manifest, ttl)
    package.verify(folder / "release.zip", pin.run.run)
    if provenance.verify(folder, pin.run, pin.manifest, ttl) != digest:
        raise ValueError("Retested ZIP changed")
    dev_build.check_checkout(merge)
    with (output / "merge.json").open("x", encoding="ascii") as stream:
        json.dump(receipt(pin, merge, parents[0], digest), stream, sort_keys=True)


def qualify(db: Path, pin: Pin, merge: str, promotion: str) -> None:
    results = Path(os.environ["AGENT_TEMPDIRECTORY"]) / "main-results"
    if results.is_symlink() or {p.name for p in results.iterdir()} != {
        "tests.xml",
        "summary.md",
        "merge.json",
    }:
        raise ValueError("Missing or unexpected validation evidence")
    for path in results.iterdir():
        provenance.sha(path)
    data = json.loads((results / "merge.json").read_bytes())
    target, digest = data["target"], data["zipSha256"]
    if data != receipt(pin, merge, target, digest):
        raise ValueError("Main results belong to a different promotion")
    pr = completed_pr(pin, merge, target)
    slots.qualify(db, pin, pr, merge, promotion, digest, results)


def stage(db: Path, pin: Pin, folder: Path) -> None:
    env = os.environ
    if (
        env["BUILD_SOURCEVERSION"] != pin.run.commit
        or not re.fullmatch("[1-9][0-9]*", env["STAGING_ENVIRONMENT_ID"])
        or env["ENVIRONMENT_ID"] != env["STAGING_ENVIRONMENT_ID"]
        or env["STAGING_DEFINITION_ID"] == pin.run.definition
    ):
        raise ValueError("Wrong staging job or revision")
    checks = {
        "result": "failed",
        "devRun": pin.run.run,
        "source": pin.run.commit,
        "manifestSha256": pin.manifest,
        "stagingRun": env["BUILD_BUILDID"],
    }
    report = folder.parent / "staging-smoke.json"
    with report.open("x", encoding="ascii") as stream:
        try:
            deadline = int(time.time()) + int(env["RESERVATION_SECONDS"])
            slots.stage(
                db,
                pin,
                folder,
                env["PREVIOUS_RUN"],
                deadline,
                env["BUILD_BUILDID"],
                checks,
            )
            checks["result"] = "passed"
        finally:
            checks["finished"] = datetime.now(UTC).isoformat()
            json.dump(checks, stream, sort_keys=True)


def gate(db: Path, pin: Pin) -> None:
    validate_main_pr.validate(os.environ)
    pr = int(os.environ["SYSTEM_PULLREQUEST_PULLREQUESTID"])
    source = os.environ["SYSTEM_PULLREQUEST_SOURCECOMMITID"]
    # Withdraw a prior pass before any fallible Git or health recheck.
    with slots.hold(db, pin, "staged") as state:
        if state.pr == pr:
            state.pr = 0
            if source != pin.run.commit:
                state.phase = "invalidated"
    if source != pin.run.commit:
        raise ValueError("Staged candidate superseded")
    pr_guard.validate()
    tree = pr_guard.git("rev-parse", "HEAD^{tree}").decode().strip()
    slots.gate(db, pin, pr, source, tree)


def run(action: str) -> None:
    env = os.environ
    pin = context(action)
    merge, promotion = env["BUILD_SOURCEVERSION"], env["BUILD_BUILDID"]
    folder = Path(env["AGENT_TEMPDIRECTORY"]) / "dev-candidate"
    if action == "validate":
        validate_merge(pin, merge, folder)
        return
    db = Path(env["RELEASE_JOURNAL"])
    match action:
        case "gate":
            gate(db, pin)
        case "stage":
            stage(db, pin, folder)
        case "qualify":
            qualify(db, pin, merge, promotion)
        case "swap":
            # Approval is enforced by the protected environment and service connection.
            if (
                not re.fullmatch("[1-9][0-9]*", env["PRODUCTION_ENVIRONMENT_ID"])
                or env["ENVIRONMENT_ID"] != env["PRODUCTION_ENVIRONMENT_ID"]
            ):
                raise ValueError("Wrong production environment")
            slots.swap(db, pin, folder, merge, promotion, env["PREVIOUS_RUN"])
        case _:
            raise ValueError("Unknown release operation")


if __name__ == "__main__":
    try:
        (operation,) = sys.argv[1:]
        run(operation)
    except (
        OSError,
        SubprocessError,
        sqlite3.Error,
        HTTPException,
        TypeError,
        KeyError,
        ValueError,
        OverflowError,
        RecursionError,
    ):
        raise SystemExit(
            "Release blocked. Inspect protected evidence and reconcile slot state before retrying."
        ) from None
