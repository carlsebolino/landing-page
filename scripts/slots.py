"""Operations for one protected App Service pair. No application imports."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

from scripts import package, provenance, reservation
from scripts.promotion import REVIEW, outcome, review
from scripts.reservation import Pin, Record, reserve
from scripts.slot_preparation import hostname


def pair_identity() -> str:
    env = os.environ
    hosts = [hostname(env[key]) for key in ("STAGING_HOST", "PRODUCTION_HOST")]
    target = [
        env[key]
        for key in ("APP_RESOURCE_GROUP", "APP_SERVICE_NAME", "STAGING_DEFINITION_ID")
    ]
    if hosts[0] == hosts[1] or not all(value.strip() for value in target):
        raise ValueError("Require one protected slot pair")
    return hashlib.sha256(json.dumps(hosts + target).encode()).hexdigest()


@contextmanager
def hold(db: Path, pin: Pin, phase: str, *, recovery: bool = False) -> Iterator[Record]:
    with reservation.hold(db, pin, phase, recovery=recovery) as state:
        if state.pair != pair_identity():
            raise ValueError("Reserved slot pair changed")
        yield state


def production_build() -> str:
    client = HTTPSConnection(hostname(os.environ["PRODUCTION_HOST"]), timeout=8)
    data = json.loads(
        package.read_response(client, "/healthz", "application/json", 4096)
    )
    if not isinstance(data, dict) or not re.fullmatch(
        "[1-9][0-9]*", data.get("build", "")
    ):
        raise ValueError("Require a known production baseline")
    return str(data["build"])


def probe(slot: str, expected: str, *, marker_only: bool = False) -> None:
    host = hostname(os.environ[f"{slot.upper()}_HOST"])
    for attempt in range(3):
        client = HTTPSConnection(host, timeout=8)
        try:
            if marker_only:
                package.check_health(client, expected)
            else:
                package.probe(client, expected)
            print(f"{slot} verified for build {expected}", flush=True)
            return
        except (OSError, HTTPException, ValueError):
            if attempt < 2:
                time.sleep(2)
    raise ValueError(f"{slot} health or identity failed")


def azure(*args: str, query: str = "") -> object:
    cli = shutil.which("az")
    if not cli:
        raise ValueError("Azure CLI missing")
    result = subprocess.run(  # noqa: S603
        [
            cli,
            "webapp",
            *args,
            "--name",
            os.environ["APP_SERVICE_NAME"],
            "--resource-group",
            os.environ["APP_RESOURCE_GROUP"],
            "--slot",
            "staging",
            *(
                ["--query", query, "--output", "json"]
                if query
                else ["--output", "none"]
            ),
            "--only-show-errors",
        ],
        env={k: v for k, v in os.environ.items() if k != "SYSTEM_ACCESSTOKEN"},
        stdout=subprocess.PIPE if query else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=900,
        check=True,
    )
    return json.loads(result.stdout) if query else None


def deploy(archive: Path) -> None:
    deployment = azure(
        "deploy",
        "--type",
        "zip",
        "--src-path",
        str(archive),
        "--clean",
        "true",
        "--track-status",
        "true",
        query="deploymentId || name || id",
    )
    if not isinstance(deployment, str) or not re.fullmatch(
        "[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}", deployment
    ):
        raise ValueError("Missing staging deployment identity")
    # Preserve nulls in the projection. Never log deployment messages.
    levels = azure(
        "log",
        "deployment",
        "show",
        "--deployment-id",
        deployment,
        query="map(&type, @)",
    )
    if (
        not isinstance(levels, list)
        or not levels
        or any(type(level) is not int or level not in (0, 1) for level in levels)
    ):
        raise ValueError("Missing, invalid or failed staging deployment log")


def verify(folder: Path, pin: Pin) -> str:
    provenance.confirm_build(pin.run)
    max_age = timedelta(seconds=int(os.environ["EVIDENCE_TTL_SECONDS"]))
    return provenance.verify(folder, pin.run, pin.manifest, max_age)


def stage(
    db: Path,
    pin: Pin,
    folder: Path,
    previous: str,
    deadline: int,
    stage_run: str,
    checks: dict[str, str],
) -> None:
    if not re.fullmatch("[1-9][0-9]*", previous) or previous == pin.run.run:
        raise ValueError("Require a distinct known-good production build")
    if not re.fullmatch("[1-9][0-9]*", stage_run) or stage_run == pin.run.run:
        raise ValueError("Require independent staging run")
    digest = verify(folder, pin)
    created = datetime.fromisoformat(
        json.loads((folder / provenance.MANIFEST).read_bytes())["created"]
    )
    deadline = min(
        deadline, int(created.timestamp()) + int(os.environ["EVIDENCE_TTL_SECONDS"])
    )
    reserve(
        db,
        pin,
        Record("deploying", deadline, previous, digest, stage_run, pair_identity()),
    )
    with hold(db, pin, "deploying") as state:
        probe("production", previous)
        checks["productionBefore"] = previous
        if verify(folder, pin) != state.digest or time.time() >= deadline:
            raise ValueError("Stale candidate")
        checks["zipSha256"] = digest
        try:
            deploy(folder / "release.zip")
            checks["deploymentLog"] = "passed"
            probe("staging", pin.run.run)
            checks["rootAndHealth"] = "passed"
            checks["stagingBuild"] = pin.run.run
        finally:
            probe("production", previous)
            checks["productionAfter"] = previous
        state.phase = "staged"


def gate(db: Path, pin: Pin, pr: int, source: str, tree: str) -> None:
    with hold(db, pin, "staged") as state:
        if pr <= 0 or state.pr not in (0, pr):
            raise ValueError("Different promotion PR")
        if source == pin.run.commit and tree == pin.run.tree:
            provenance.confirm_build(pin.run)
            provenance.confirm_build(pin.run, staging_run=state.stage_run)
            probe("staging", pin.run.run)
            state.pr = pr
            return
        if state.pr == pr:
            state.phase = "invalidated"
    # Raise after committing the invalidation, keeping the reservation active.
    raise ValueError("PR no longer matches staged source")


def qualify(
    db: Path, pin: Pin, pr: int, merge: str, promotion: str, digest: str, results: Path
) -> None:
    with hold(db, pin, "staged") as state:
        if pr <= 0 or state.pr != pr or digest != state.digest:
            raise ValueError("This PR did not pass the staging gate")
        provenance.confirm_build(pin.run)
        provenance.confirm_build(pin.run, staging_run=state.stage_run)
        probe("staging", pin.run.run)
        probe("production", state.previous)
        state.merge, state.promotion, state.phase = merge, promotion, "qualified"
        state.review = review(results, pin, state)
        print(
            f"Run {pin.run.run} source {pin.run.commit} main {merge} ZIP {state.digest} "
            f"review SHA-256 {state.review}"
        )


def swap(
    db: Path, pin: Pin, folder: Path, merge: str, promotion: str, previous: str
) -> None:
    # Record intent first. A crash or ambiguous response cannot trigger a second swap.
    with hold(db, pin, "qualified") as state:
        if (state.merge, state.promotion, state.previous) != (
            merge,
            promotion,
            previous,
        ):
            raise ValueError("Wrong approved promotion")
        state.phase = "swapping"
    with outcome(folder.parent, pin, state) as report:
        with hold(db, pin, "swapping") as state:
            provenance.confirm_build(pin.run, staging_run=state.stage_run)
            probe("staging", pin.run.run)
            report["stagingBefore"] = pin.run.run
            probe("production", state.previous)
            report["productionBefore"] = state.previous
            if verify(folder, pin) != state.digest:
                raise ValueError("Changed ZIP digest")
            if provenance.sha(folder.parent / REVIEW) != state.review:
                raise ValueError("Missing or changed promotion review")
            if time.time() >= state.deadline:
                raise ValueError("Stale approval")
            report["result"] = "swap-uncertain"
            azure("deployment", "slot", "swap", "--target-slot", "production")
            report["result"] = "production-health-failed"
            try:
                probe("production", pin.run.run)
            except ValueError:
                # Commit this distinction before reporting failure. A lost swap
                # response leaves "swapping" and cannot enable a blind reversal.
                state.phase = "health_failed"
            else:
                report["productionAfter"] = pin.run.run
                report["result"] = "retained-health-failed"
                probe("staging", state.previous)
                report["stagingAfter"] = state.previous
                report["result"] = "journal-uncertain"
                state.phase = "verified"
                return
        raise ValueError("Post-swap production health failed")


def restore(
    db: Path,
    pin: Pin,
    *,
    previous: Pin,
    retained: Path,
    compatible: bool,
    authorized: bool,
) -> None:
    """Separate operator action after a confirmed swap. Never roll back a database."""
    if compatible is not True or authorized is not True:
        raise ValueError("Independent recovery approval and compatibility required")
    with hold(db, pin, "health_failed", recovery=True) as state:
        old = previous.run
        if (
            old.run != state.previous
            or old.project != pin.run.project
            or old.repository != pin.run.repository
            or old.definition != pin.run.definition
        ):
            raise ValueError("Wrong previous release")
        provenance.verify_retained(retained, old, previous.manifest)
        state.phase = "recovering"
    with hold(db, pin, "recovering", recovery=True) as state:
        probe("staging", state.previous)
        probe("production", pin.run.run, marker_only=True)
        azure("deployment", "slot", "swap", "--target-slot", "production")
        probe("production", state.previous)
        probe("staging", pin.run.run, marker_only=True)
        state.phase = "restored"
