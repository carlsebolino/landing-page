"""Hosted release steps. Azure retains the staging report and controls slot access."""

import json
import os
import re
import sys
from datetime import timedelta
from http.client import HTTPException
from pathlib import Path
from subprocess import SubprocessError

from scripts import (
    dev_build,
    git_checks,
    package,
    promotion,
    provenance,
    slots,
    validate_main_pr,
)
from scripts.reservation import Pin, Record
from scripts.slot_preparation import unique_fields

MAIN = "refs/heads/main"


def context(staging: bool, deployment: bool) -> None:
    env = os.environ
    definition = env["STAGING_DEFINITION_ID" if staging else "PROMOTION_DEFINITION_ID"]
    if not (
        env["BUILD_REPOSITORY_ID"] == env["VALIDATOR_REPOSITORY_ID"]
        and env["SYSTEM_TEAMPROJECTID"] == env["VALIDATOR_PROJECT_ID"]
        and env["BUILD_REPOSITORY_PROVIDER"] == "TfsGit"
        and env["BUILD_SOURCEBRANCH"] == (dev_build.DEV if staging else MAIN)
        and env["BUILD_REASON"] == ("Manual" if staging else "IndividualCI")
        and env["SYSTEM_DEFINITIONID"] == definition
        and re.fullmatch("[1-9][0-9]*", definition)
        and re.fullmatch("[a-f0-9]{40}", env["BUILD_SOURCEVERSION"])
        and re.fullmatch("[1-9][0-9]*", env["BUILD_BUILDID"])
        and env["SYSTEM_STAGEATTEMPT"] == env["SYSTEM_JOBATTEMPT"] == "1"
        and not env.get("SYSTEM_PULLREQUEST_PULLREQUESTID")
    ):
        raise ValueError("Unauthorized release job")
    if deployment:
        expected = env[
            "STAGING_ENVIRONMENT_ID" if staging else "PRODUCTION_ENVIRONMENT_ID"
        ]
        if (
            not re.fullmatch("[1-9][0-9]*", expected)
            or env["ENVIRONMENT_ID"] != expected
        ):
            raise ValueError("Wrong deployment environment")
    dev_build.check_checkout(env["BUILD_SOURCEVERSION"])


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
        and dev_build.pr_approved(pr["reviewers"])
        and dev_build.approved_policy(pr["pullRequestId"], MAIN)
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
    target = parents(pin)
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
        json.dump(receipt(pin, merge, target, digest), stream, sort_keys=True)


def stage(folder: Path) -> None:
    env = os.environ
    context(True, True)
    tree = git_checks.git("rev-parse", "HEAD^{tree}").decode().strip()
    run = provenance.Run.configured(env["DEV_RUN"], env["BUILD_SOURCEVERSION"], tree)
    if (
        env["BUILD_BUILDID"] == run.run
        or env["STAGING_DEFINITION_ID"] == run.definition
    ):
        raise ValueError("Staging must be independent of dev CI")
    pin = Pin(run, provenance.sha(folder / provenance.MANIFEST))
    previous = slots.production_build()
    if run.run == previous:
        raise ValueError("Candidate already in production")
    checks = {
        "result": "failed",
        "source": run.commit,
        "tree": tree,
        "devRun": run.run,
        "stagingRun": env["BUILD_BUILDID"],
        "manifestSha256": pin.manifest,
        "pair": slots.pair_identity(),
    }
    with (folder.parent / "staging-smoke.json").open("x", encoding="ascii") as stream:
        try:
            slots.probe("production", previous)
            checks["productionBefore"] = previous
            checks["zipSha256"] = slots.verify(folder, pin)
            try:
                slots.deploy(folder / "release.zip")
                checks["deploymentLog"] = "passed"
                slots.probe("staging", run.run)
                checks.update(stagingBuild=run.run, rootAndHealth="passed")
            finally:
                slots.probe("production", previous)
                checks["productionAfter"] = previous
            checks["result"] = "passed"
        finally:
            json.dump(checks, stream, sort_keys=True)


def read_report(root: Path) -> dict[str, str]:
    data = json.loads(
        (root / "smoke/staging-smoke.json").read_bytes(),
        object_pairs_hook=unique_fields,
    )
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        raise ValueError("Malformed staging report")
    return data


def staged(root: Path) -> tuple[Pin, dict[str, str]]:
    data = read_report(root)
    run = provenance.Run.configured(data["devRun"], data["source"], data["tree"])
    pin = Pin(run, data["manifestSha256"])
    if not (
        re.fullmatch("[1-9][0-9]*", data["stagingRun"])
        and data["result"] == data["rootAndHealth"] == data["deploymentLog"] == "passed"
        and data["stagingBuild"] == run.run
        and data["productionBefore"] == data["productionAfter"] != run.run
        and re.fullmatch("[1-9][0-9]*", data["productionBefore"])
        and all(
            re.fullmatch("[a-f0-9]{64}", data[key])
            for key in ("zipSha256", "manifestSha256", "pair")
        )
        and git_checks.git("rev-parse", "HEAD^{tree}").decode().strip() == run.tree
    ):
        raise ValueError("Invalid staging evidence")
    return pin, data


def parents(pin: Pin) -> str:
    refs = git_checks.git("show", "-s", "--format=%P", "HEAD").decode().split()
    if (
        len(refs) != 2
        or refs[1] != pin.run.commit
        or refs[0] == refs[1]
        or git_checks.git("rev-parse", "HEAD^2^{tree}").decode().strip() != pin.run.tree
    ):
        raise ValueError("Wrong promotion parents or source tree")
    return refs[0]


def gate(root: Path) -> None:
    """The only PR step with a read-only Azure DevOps token."""
    env = os.environ
    pr_build = env["BUILD_REASON"] == "PullRequest"
    if pr_build:
        git_checks.validate()
        validate_main_pr.validate(env)
    else:
        context(False, False)
    pin, data = staged(root)
    if data["stagingRun"] != env["STAGING_RUN"]:
        raise ValueError("Report does not belong to the downloaded run")
    target = parents(pin)
    provenance.confirm_build(pin.run, staging_run=data["stagingRun"])
    provenance.confirm_build(pin.run)
    if pr_build:
        if env["SYSTEM_PULLREQUEST_SOURCECOMMITID"] != pin.run.commit:
            raise ValueError("Staged source superseded")
    else:
        pr = completed_pr(pin, env["BUILD_SOURCEVERSION"], target)
        print(f"Verified completed promotion PR {pr}.")
    print(f"##vso[task.setvariable variable=DEV_RUN]{pin.run.run}")


def verify_download(folder: Path, pin: Pin, data: dict[str, str]) -> None:
    ttl = timedelta(seconds=int(os.environ["EVIDENCE_TTL_SECONDS"]))
    if (
        os.environ["DEV_RUN"] != pin.run.run
        or provenance.verify(folder, pin.run, pin.manifest, ttl) != data["zipSha256"]
    ):
        raise ValueError("Downloaded ZIP differs from staging")


def review_data(root: Path, pin: Pin, data: dict[str, str]) -> dict[str, object]:
    merge = os.environ["BUILD_SOURCEVERSION"]
    results = root / "main-results"
    record = receipt(pin, merge, parents(pin), data["zipSha256"])
    if (
        json.loads((results / "merge.json").read_bytes()) != record
        or data["pair"] != slots.pair_identity()
    ):
        raise ValueError("Mismatched validation or slot pair")
    return {
        **record,
        "stagingRun": data["stagingRun"],
        "previousProduction": data["productionBefore"],
        "reportSha256": provenance.sha(root / "smoke/staging-smoke.json"),
        "testsSha256": provenance.sha(results / "tests.xml"),
        "summarySha256": provenance.sha(results / "summary.md"),
    }


def swap(folder: Path, pin: Pin, data: dict[str, str]) -> None:
    root = folder.parent
    review = root / "main-results/review.json"
    if json.loads(review.read_bytes()) != review_data(root, pin, data):
        raise ValueError("Staging changed after review")
    previous = data["productionBefore"]
    state = Record(
        "approved",
        0,
        previous,
        data["zipSha256"],
        data["stagingRun"],
        data["pair"],
        merge=os.environ["BUILD_SOURCEVERSION"],
        promotion=os.environ["BUILD_BUILDID"],
        review=provenance.sha(review),
    )
    with promotion.outcome(root, pin, state) as report:
        slots.probe("production", previous)
        report["productionBefore"] = previous
        slots.probe("staging", pin.run.run)
        report["stagingBefore"] = pin.run.run
        report["result"] = "swap-uncertain"
        slots.azure("deployment", "slot", "swap", "--target-slot", "production")
        report["result"] = "production-health-failed"
        slots.probe("production", pin.run.run)
        report["productionAfter"] = pin.run.run
        report["result"] = "retained-health-failed"
        slots.probe("staging", previous)
        report["stagingAfter"] = previous


def run(action: str) -> None:
    root = Path(os.environ["AGENT_TEMPDIRECTORY"])
    folder = root / "dev-candidate"
    if action == "stage":
        stage(folder)
        return
    if action == "gate":
        gate(root)
        return
    if action != "verify":
        context(False, action == "swap")
    pin, data = staged(root)
    verify_download(folder, pin, data)
    if action == "validate":
        validate_merge(pin, os.environ["BUILD_SOURCEVERSION"], folder)
        results = root / "main-results"
        promotion.validation(results)
        review = review_data(root, pin, data)
        with (results / "review.json").open("x", encoding="ascii") as stream:
            json.dump(review, stream, indent=2, sort_keys=True)
    elif action == "swap":
        swap(folder, pin, data)
    elif action != "verify":
        raise ValueError("Unknown release operation")


if __name__ == "__main__":
    try:
        (operation,) = sys.argv[1:]
        run(operation)
    except (
        OSError,
        SubprocessError,
        HTTPException,
        TypeError,
        KeyError,
        ValueError,
        OverflowError,
        RecursionError,
    ):
        raise SystemExit(
            "Release blocked. Check run identity, evidence and slot state before retrying."
        ) from None
