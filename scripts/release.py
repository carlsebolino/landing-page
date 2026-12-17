"""Hosted release steps. Azure retains the staging report and controls slot access."""

import json
import os
import re
import sys
from datetime import timedelta
from pathlib import Path

from scripts import (
    dev_build,
    git_checks,
    package,
    promotion,
    provenance,
    slots,
    validate_main_pr,
)
from scripts.diagnostics import CheckFailure, VerificationError, diagnose
from scripts.reservation import Pin
from scripts.slot_preparation import unique_fields

MAIN = "refs/heads/main"


def context(staging: bool, deployment: bool) -> None:
    env = os.environ
    key = "STAGING_DEFINITION_ID" if staging else "PROMOTION_DEFINITION_ID"
    required = {
        "BUILD_REPOSITORY_ID": env["VALIDATOR_REPOSITORY_ID"],
        "SYSTEM_TEAMPROJECTID": env["VALIDATOR_PROJECT_ID"],
        "BUILD_REPOSITORY_PROVIDER": "TfsGit",
        "BUILD_SOURCEBRANCH": dev_build.DEV if staging else MAIN,
        "BUILD_REASON": "ResourceTrigger" if staging else "IndividualCI",
        "SYSTEM_DEFINITIONID": env[key],
        "SYSTEM_STAGEATTEMPT": "1",
        "SYSTEM_JOBATTEMPT": "1",
    }
    if not re.fullmatch("[1-9][0-9]*", env[key]):
        raise CheckFailure(f"Invalid {key}")
    for field, expected in required.items():
        if env[field] != expected:
            raise CheckFailure(f"Unexpected {field}")
    if not re.fullmatch("[a-f0-9]{40}", env["BUILD_SOURCEVERSION"]):
        raise CheckFailure("Invalid BUILD_SOURCEVERSION")
    if not re.fullmatch("[1-9][0-9]*", env["BUILD_BUILDID"]):
        raise CheckFailure("Invalid BUILD_BUILDID")
    if env.get("SYSTEM_PULLREQUEST_PULLREQUESTID"):
        raise CheckFailure("Release job cannot run in a PR")
    if deployment:
        key = "STAGING_ENVIRONMENT_ID" if staging else "PRODUCTION_ENVIRONMENT_ID"
        if (
            not re.fullmatch("[1-9][0-9]*", env[key])
            or env["ENVIRONMENT_ID"] != env[key]
        ):
            raise CheckFailure(f"ENVIRONMENT_ID does not match a valid {key}")
    with diagnose("Release checkout"):
        try:
            dev_build.check_checkout(env["BUILD_SOURCEVERSION"])
        except SystemExit:
            raise CheckFailure("Verify the commit and clean package inputs") from None


def completed_pr(pin: Pin, merge: str, target: str) -> int:
    org = os.environ["VALIDATOR_ORGANIZATION"]
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9-]*", org) or not re.fullmatch(
        "[a-f0-9]{40}", merge
    ):
        raise CheckFailure("Invalid merge lookup")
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
        raise CheckFailure("Not the approved promotion")
    return int(pr["pullRequestId"])


def receipt(pin: Pin, merge: str, target: str, digest: str) -> dict[str, str]:
    if not re.fullmatch("[a-f0-9]{40}", target) or target in {
        merge,
        pin.run.commit,
        "0" * 40,
    }:
        raise CheckFailure("Invalid target parent")
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise CheckFailure("Invalid tested digest")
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
        raise CheckFailure("Main validation failed")
    dev_build.check_checkout(merge)
    ttl = timedelta(seconds=int(os.environ["EVIDENCE_TTL_SECONDS"]))
    digest = provenance.verify(folder, pin.run, pin.manifest, ttl)
    package.verify(folder / "release.zip", pin.run.run)
    if provenance.verify(folder, pin.run, pin.manifest, ttl) != digest:
        raise CheckFailure("Retested ZIP changed")
    dev_build.check_checkout(merge)
    with (output / "merge.json").open("x", encoding="ascii") as stream:
        json.dump(receipt(pin, merge, target, digest), stream, sort_keys=True)


def stage(folder: Path) -> None:
    # Open exclusively before preflight. Never overwrite previous evidence.
    checks = {"result": "failed"}
    with (
        diagnose("Staging report"),
        (folder.parent / "staging-smoke.json").open("x", encoding="ascii") as stream,
    ):
        try:
            with diagnose("Staging preflight", redact_exit=True):
                stage_candidate(folder, checks)
        except VerificationError as error:
            checks["failure"] = str(error)
            raise
        else:
            checks["result"] = "deployed"
        finally:
            json.dump(checks, stream, sort_keys=True)


def stage_candidate(folder: Path, checks: dict[str, str]) -> None:
    env = os.environ
    with diagnose("Staging run identity"):
        context(True, True)
    with diagnose("Dev completion trigger"):
        if env["TRIGGER_ALIAS"] != "devBuild" or env["TRIGGER_BRANCH"] != dev_build.DEV:
            raise CheckFailure("Expected TTK Dev build on protected dev")
        if env["TRIGGER_DEFINITION"] != env["DEV_DEFINITION_ID"]:
            raise CheckFailure("Check the pipeline source and DEV_DEFINITION_ID")
        if env["TRIGGER_COMMIT"] != env["BUILD_SOURCEVERSION"]:
            raise CheckFailure("Dev and staging must use the same commit")
        if env["TRIGGER_RUN"] != env["DEV_RUN"]:
            raise CheckFailure("Downloaded run differs from the triggering Dev build")
    with diagnose("Dev candidate identity"):
        tree = git_checks.git("rev-parse", "HEAD^{tree}").decode().strip()
        run = provenance.Run.configured(
            env["DEV_RUN"], env["BUILD_SOURCEVERSION"], tree
        )
        if (
            env["BUILD_BUILDID"] == run.run
            or env["STAGING_DEFINITION_ID"] == run.definition
        ):
            raise CheckFailure("Staging must be independent of dev CI")
    with diagnose("Dev candidate manifest.json"):
        pin = Pin(run, provenance.sha(folder / provenance.MANIFEST))
    with diagnose("Slot configuration"):
        pair = slots.pair_identity()
    checks.update(
        source=run.commit,
        tree=tree,
        devRun=run.run,
        stagingRun=env["BUILD_BUILDID"],
        manifestSha256=pin.manifest,
        pair=pair,
    )
    checks["zipSha256"] = slots.verify(folder, pin)
    slots.deploy(folder / "release.zip")
    checks.update(deploymentLog="passed", verification="CheckStaging")


def read_report(root: Path) -> dict[str, str]:
    data = json.loads(
        (root / "smoke/staging-smoke.json").read_bytes(),
        object_pairs_hook=unique_fields,
    )
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        raise CheckFailure("Malformed staging report")
    return data


def staged(root: Path) -> tuple[Pin, dict[str, str]]:
    data = read_report(root)
    if data.get("result") != "deployed" or data.get("deploymentLog") != "passed":
        raise CheckFailure("Staging deployment did not complete successfully")
    if data.get("verification") != "CheckStaging":
        raise CheckFailure("Expected a staging report with a VPN review step")
    run = provenance.Run.configured(data["devRun"], data["source"], data["tree"])
    pin = Pin(run, data["manifestSha256"])
    if not (
        re.fullmatch("[1-9][0-9]*", data["stagingRun"])
        and all(
            re.fullmatch("[a-f0-9]{64}", data[key])
            for key in ("zipSha256", "manifestSha256", "pair")
        )
        and git_checks.git("rev-parse", "HEAD^{tree}").decode().strip() == run.tree
    ):
        raise CheckFailure("Invalid staging evidence")
    return pin, data


def parents(pin: Pin) -> str:
    refs = git_checks.git("show", "-s", "--format=%P", "HEAD").decode().split()
    if (
        len(refs) != 2
        or refs[1] != pin.run.commit
        or refs[0] == refs[1]
        or git_checks.git("rev-parse", "HEAD^2^{tree}").decode().strip() != pin.run.tree
    ):
        raise CheckFailure("Wrong promotion parents or source tree")
    return refs[0]


def confirm_review(run: provenance.Run, staging_run: str) -> None:
    """Only Azure's completed manual task can attest to the VPN checks."""
    env = os.environ
    timeline = validate_main_pr.lookup(
        f"/{env['VALIDATOR_ORGANIZATION']}/{run.project}/_apis/build/builds/"
        f"{staging_run}/timeline?api-version=7.1",
        env["SYSTEM_ACCESSTOKEN"],
    )
    if not isinstance(timeline, dict) or not isinstance(timeline.get("records"), list):
        raise CheckFailure("Cannot read the staging timeline. Check build read access")
    reviews = [
        item
        for item in timeline["records"]
        if isinstance(item, dict)
        and item.get("type") == "Task"
        and item.get("name") == "CheckStaging"
    ]
    if len(reviews) != 1:
        raise CheckFailure("Expected one CheckStaging decision on the staging run")
    review = reviews[0]
    task = review.get("task")
    if not isinstance(task, dict) or task.get("name") != "ManualValidation":
        raise CheckFailure("CheckStaging must be an Azure ManualValidation task")
    if review.get("attempt") != 1:
        raise CheckFailure("CheckStaging must have one attempt. Do not retry the job")
    if review.get("state") != "completed":
        raise CheckFailure(
            "Wait for CheckStaging to finish before requesting promotion"
        )
    if review.get("result") != "succeeded":
        raise CheckFailure(
            "CheckStaging was rejected, skipped or expired. Stop promotion"
        )


def gate(root: Path) -> None:
    """The only PR step with a read-only Azure DevOps token."""
    env = os.environ
    pr_build = env["BUILD_REASON"] == "PullRequest"
    if pr_build:
        with diagnose("Main PR source and checkout", redact_exit=True):
            git_checks.validate()
            validate_main_pr.validate(env)
    else:
        with diagnose("Main run identity"):
            context(False, False)
    with diagnose("Staging report verification"):
        pin, data = staged(root)
    if data["stagingRun"] != env["STAGING_RUN"]:
        raise CheckFailure("Report does not belong to the downloaded run")
    target = parents(pin)
    with diagnose("Staging run lookup"):
        provenance.confirm_build(pin.run, staging_run=data["stagingRun"])
    with diagnose("Staging VPN review"):
        confirm_review(pin.run, data["stagingRun"])
    with diagnose("Dev build lookup"):
        provenance.confirm_build(pin.run)
    if pr_build:
        if env["SYSTEM_PULLREQUEST_SOURCECOMMITID"] != pin.run.commit:
            raise CheckFailure("Staged source superseded")
    else:
        with diagnose("Completed promotion PR"):
            pr = completed_pr(pin, env["BUILD_SOURCEVERSION"], target)
        print(f"Verified completed promotion PR {pr}.")
    print(f"##vso[task.setvariable variable=DEV_RUN]{pin.run.run}")


def verify_download(folder: Path, pin: Pin, data: dict[str, str]) -> None:
    ttl = timedelta(seconds=int(os.environ["EVIDENCE_TTL_SECONDS"]))
    if (
        os.environ["DEV_RUN"] != pin.run.run
        or provenance.verify(folder, pin.run, pin.manifest, ttl) != data["zipSha256"]
    ):
        raise CheckFailure("Downloaded ZIP differs from staging")


def review_data(root: Path, pin: Pin, data: dict[str, str]) -> dict[str, object]:
    merge = os.environ["BUILD_SOURCEVERSION"]
    results = root / "main-results"
    record = receipt(pin, merge, parents(pin), data["zipSha256"])
    if (
        json.loads((results / "merge.json").read_bytes()) != record
        or data["pair"] != slots.pair_identity()
    ):
        raise CheckFailure("Mismatched validation or slot pair")
    return {
        **record,
        "stagingRun": data["stagingRun"],
        "verification": "CheckStaging",
        "reportSha256": provenance.sha(root / "smoke/staging-smoke.json"),
        "testsSha256": provenance.sha(results / "tests.xml"),
        "summarySha256": provenance.sha(results / "summary.md"),
    }


def swap(folder: Path, pin: Pin, data: dict[str, str]) -> None:
    root = folder.parent
    review = root / "main-results/review.json"
    approved = review_data(root, pin, data)
    if json.loads(review.read_bytes()) != approved:
        raise CheckFailure("Staging changed after review")
    if os.environ["REVIEWED_BUILD"] != pin.run.run:
        raise CheckFailure(
            "The build shown for VPN review differs from the approved ZIP"
        )
    report = {
        **approved,
        "reviewSha256": provenance.sha(review),
        "result": "swap-uncertain",
    }
    with (root / "swap-outcome.json").open("x", encoding="ascii") as stream:
        try:
            with diagnose(
                "Slot swap outcome uncertain - stop and reconcile both slots"
            ):
                slots.azure("deployment", "slot", "swap", "--target-slot", "production")
            report["result"] = "swap-command-completed"
            report["nextCheck"] = "CheckProduction"
        finally:
            json.dump(report, stream, sort_keys=True)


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
        with diagnose("Main run identity"):
            context(False, action == "swap")
    with diagnose("Staging report verification"):
        pin, data = staged(root)
    with diagnose("Staged ZIP verification"):
        verify_download(folder, pin, data)
    if action == "validate":
        with diagnose("Main validation and ZIP retest", redact_exit=True):
            validate_merge(pin, os.environ["BUILD_SOURCEVERSION"], folder)
        with diagnose("Main validation reports and promotion review"):
            results = root / "main-results"
            promotion.validation(results)
            review = review_data(root, pin, data)
            with (results / "review.json").open("x", encoding="ascii") as stream:
                json.dump(review, stream, indent=2, sort_keys=True)
        print(
            f"##vso[task.setvariable variable=expectedBuild;isOutput=true]{pin.run.run}"
        )
    elif action == "swap":
        with diagnose("Approved promotion review"):
            swap(folder, pin, data)
    elif action != "verify":
        raise CheckFailure("Unknown release operation")


def main() -> None:
    try:
        with diagnose("Release validation", redact_exit=True):
            (operation,) = sys.argv[1:]
            run(operation)
    except VerificationError as error:
        raise SystemExit(f"Release blocked - {error}") from None


if __name__ == "__main__":
    main()
