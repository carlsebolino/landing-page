"""Offline release rehearsal. Only Azure responses and slot operations are simulated."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock, patch
from unittest.mock import call as probe_call
from zipfile import ZipFile

import pytest
import yaml  # type: ignore[import-untyped]

from scripts import (
    dev_build,
    git_checks,
    locks,
    package,
    pr_checks,
    promotion,
    provenance,
    release,
    reservation,
    slots,
    validate_main_pr,
)
from scripts.check import ALL_CHECKS
from scripts.provenance import Run, sha
from scripts.reservation import Pin

PROJECT = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
GROUP = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
REPO = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
RUN = Run(PROJECT, REPO, "7", "701", "a" * 40, "b" * 40)
MERGE = "c" * 40
TARGET = "d" * 40
BUILD = {
    "id": 701,
    "repository": {"id": REPO},
    "project": {"id": PROJECT},
    "definition": {"id": 7},
    "reason": "individualCI",
    "result": "succeeded",
    "status": "completed",
    "sourceBranch": "refs/heads/dev",
    "sourceVersion": RUN.commit,
}
STAGED = BUILD | {"id": 801, "definition": {"id": 9}, "reason": "resourceTrigger"}


DECISION = {
    "name": "CheckStaging",
    "type": "Task",
    "task": {"name": "ManualValidation"},
    "result": "succeeded",
    "state": "completed",
    "attempt": 1,
}


def lookup(path: str, token: str) -> object:
    assert token == os.environ["SYSTEM_ACCESSTOKEN"]
    if "/builds/801/timeline?" in path:
        return {"records": [DECISION]}
    if "/builds/801?" in path:
        return STAGED
    assert "/builds/701?" in path
    return BUILD


@pytest.fixture
def candidate(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Path, Pin]]:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        folder = root / "dev-candidate"
        folder.mkdir()
        reservation.initialize(root / "journal")
        for key, value in {
            "VALIDATOR_PROJECT_ID": PROJECT,
            "TTK_MAINTAINERS_ID": GROUP,
            "VALIDATOR_REPOSITORY_ID": REPO,
            "DEV_DEFINITION_ID": "7",
            "EVIDENCE_TTL_SECONDS": "3600",
            "VALIDATOR_ORGANIZATION": "example",
            "SYSTEM_ACCESSTOKEN": "fixture",
            "AGENT_TEMPDIRECTORY": directory,
            "RELEASE_JOURNAL": str(root / "journal"),
            "STAGING_HOST": "stage.example.invalid",
            "PRODUCTION_HOST": "live.example.invalid",
            "APP_SERVICE_NAME": "fixture",
            "APP_RESOURCE_GROUP": "sandbox",
            "STAGING_DEFINITION_ID": "9",
            "BUILD_BUILDID": "901",
        }.items():
            monkeypatch.setenv(key, value)
        for name in provenance.FILES:
            (folder / name).write_bytes(b"fixture")
        component = {
            "version": "701",
            "name": "release.zip",
            "hashes": [{"alg": "SHA-256", "content": sha(folder / "release.zip")}],
        }
        (folder / "runtime.cdx.json").write_text(
            json.dumps({"metadata": {"component": component}})
        )
        with patch.object(git_checks, "git", return_value=RUN.tree.encode()):
            provenance.write(folder, RUN.run, RUN.commit)
        pin = Pin(RUN, sha(folder / "manifest.json"))
        with patch.object(validate_main_pr, "lookup", side_effect=lookup):
            yield folder, pin


@pytest.mark.parametrize("name", [*provenance.FILES, "manifest.json"])
def test_modified_or_missing_file(candidate: tuple[Path, Pin], name: str) -> None:
    folder, pin = candidate
    (folder / name).write_bytes(b"changed")
    with pytest.raises(ValueError):
        slots.verify(folder, pin)
    (folder / name).unlink()
    with pytest.raises(ValueError):
        slots.verify(folder, pin)


@pytest.mark.parametrize(
    "change",
    [
        {"id": 702},
        {"reason": "pullRequest"},
        {"sourceBranch": "refs/heads/main"},
        {"sourceVersion": MERGE},
        {"status": "inProgress"},
        {"deleted": True},
        {"definition": {"id": 8}},
        {"repository": {"id": PROJECT}},
        {"result": "partiallySucceeded"},
        {"result": "failed"},
    ],
)
def test_require_exact_successful_run(
    candidate: tuple[Path, Pin], change: dict[str, object]
) -> None:
    folder, pin = candidate
    with (
        patch.object(validate_main_pr, "lookup", return_value=BUILD | change) as lookup,
        pytest.raises(ValueError),
    ):
        slots.verify(folder, pin)
    assert "/builds/701?" in lookup.call_args.args[0]


def test_untrusted_or_expired_manifest(candidate: tuple[Path, Pin]) -> None:
    folder, pin = candidate
    with pytest.raises(ValueError):
        slots.verify(folder, replace(pin, manifest="0" * 64))
    with pytest.raises(ValueError):
        slots.verify(folder, replace(pin, run=replace(RUN, tree=MERGE)))
    with (
        patch.object(locks, "lock_path", return_value=folder / "tests.xml"),
        pytest.raises(ValueError),
    ):
        slots.verify(folder, pin)
    path = folder / "manifest.json"
    data = json.loads(path.read_bytes())
    for days in (-1, 1):
        data["created"] = (datetime.now(UTC) + timedelta(days=days)).isoformat()
        path.write_text(json.dumps(data))
        with pytest.raises(ValueError, match="Expired"):
            slots.verify(folder, Pin(RUN, sha(path)))


def main_reports(results: Path) -> None:
    results.mkdir(exist_ok=True)
    (results / "tests.xml").write_text(
        '<testsuite tests="2" failures="0" errors="0" skipped="1">'
        '<testcase name="private"/><testcase><skipped/></testcase></testsuite>'
    )
    (results / "summary.md").write_text(
        "# Shared validation\n\n| Check | Result |\n| --- | --- |\n"
        + "".join(f"| {name} | Passed |\n" for name in ALL_CHECKS)
        + "\nCoverage **95.45%** (37/38 statements, 5/6 branches)\n"
    )


class Pair:
    def __init__(self, candidate: tuple[Path, Pin]) -> None:
        self.folder, self.pin = candidate
        self.db = self.folder.parent / "journal"
        self.results = self.folder.parent / "main-results"
        self.live = {"production": "700", "staging": "699"}
        self.unhealthy = ""
        self.failed_production_build = ""
        self.writes: list[str] = []

    def probe(self, slot: str, expected: str, *, marker_only: bool = False) -> None:
        unhealthy = self.unhealthy == slot or (
            slot == "production" and self.failed_production_build == expected
        )
        if self.live[slot] != expected or (unhealthy and not marker_only):
            raise ValueError("unhealthy or wrong build")

    def azure(self, *args: str, query: str = "") -> object:
        if args[0] == "log":
            assert args[-2:] == ("--deployment-id", "deployment-801")
            assert query == "map(&type, @)"
            return [0, 1]
        if args[0] == "deploy":
            assert sha(Path(args[args.index("--src-path") + 1])) == sha(
                self.folder / "release.zip"
            )
            self.live["staging"] = RUN.run
        else:
            assert args == ("deployment", "slot", "swap", "--target-slot", "production")
            self.live["staging"], self.live["production"] = (
                self.live["production"],
                self.live["staging"],
            )
        self.writes.append(args[0])
        return "deployment-801"

    @property
    def digest(self) -> str:
        return sha(self.folder / "release.zip")

    def stage(self) -> None:
        slots.stage(
            self.db, self.pin, self.folder, "700", int(time.time()) + 600, "801", {}
        )

    def qualify(self) -> None:
        slots.gate(self.db, self.pin, 17, RUN.commit, RUN.tree)
        main_reports(self.results)
        slots.qualify(self.db, self.pin, 17, MERGE, "901", self.digest, self.results)

    def swap(self) -> None:
        slots.swap(self.db, self.pin, self.folder, MERGE, "901", "700")

    def restore(self, folder: Path, old: Pin) -> None:
        slots.restore(
            self.db,
            self.pin,
            previous=old,
            retained=folder,
            compatible=True,
            authorized=True,
        )


@pytest.fixture
def pair(candidate: tuple[Path, Pin], monkeypatch: pytest.MonkeyPatch) -> Pair:
    pair = Pair(candidate)
    monkeypatch.setattr(slots, "probe", pair.probe)
    monkeypatch.setattr(slots, "azure", pair.azure)
    return pair


def test_cross_run_ownership_and_exact_swap(pair: Pair) -> None:
    pair.stage()
    other = replace(pair.pin, run=replace(RUN, run="702"))
    with pytest.raises(sqlite3.IntegrityError):
        reservation.reserve(
            pair.db,
            other,
            reservation.Record(
                "deploying",
                int(time.time()) + 60,
                "700",
                "other",
                "802",
                slots.pair_identity(),
            ),
        )
    with pytest.raises(ValueError):
        slots.gate(pair.db, other, 17, RUN.commit, RUN.tree)
    with pytest.raises(ValueError):
        pair.swap()
    pair.qualify()
    with pytest.raises(ValueError):
        slots.swap(pair.db, pair.pin, pair.folder, MERGE, "902", "700")
    pair.swap()
    assert pair.live == {"production": "701", "staging": "700"}
    with pytest.raises(ValueError):
        pair.swap()
    assert pair.writes == ["deploy", "deployment"]


def test_failure_before_deploy_or_on_staging(pair: Pair) -> None:
    archive = pair.folder / "release.zip"
    original = archive.read_bytes()
    archive.write_bytes(b"other")
    with pytest.raises(ValueError):
        pair.stage()
    assert not pair.writes
    archive.write_bytes(original)
    pair.unhealthy = "staging"
    with pytest.raises(ValueError):
        pair.stage()
    with pytest.raises(ValueError):
        pair.qualify()
    assert pair.live["production"] == "700"


def test_pr_must_match_live_staged_identity(pair: Pair) -> None:
    pair.stage()
    for commit, tree in [(MERGE, RUN.tree), (RUN.commit, MERGE)]:
        with pytest.raises(ValueError):
            slots.gate(pair.db, pair.pin, 17, commit, tree)
    with pytest.raises(ValueError):
        slots.qualify(pair.db, pair.pin, 17, MERGE, "901", pair.digest, pair.results)
    pair.live["staging"] = "702"
    with pytest.raises(ValueError):
        pair.qualify()


@pytest.mark.parametrize("phase", ["waiting", "approval"])
def test_expiry_cancellation_and_no_replay(pair: Pair, phase: str) -> None:
    pair.stage()
    if phase == "approval":
        pair.qualify()
    with (
        patch.object(time, "time", return_value=time.time() + 700),
        pytest.raises(ValueError),
    ):
        pair.swap() if phase == "approval" else pair.qualify()
    for drained, previous in [(False, "700"), (True, "other")]:
        with pytest.raises(ValueError):
            reservation.reconcile(
                pair.db, pair.pin, drained=drained, production=previous
            )
    reservation.reconcile(pair.db, pair.pin, drained=True, production="700")
    with pytest.raises(ValueError):
        pair.swap()
    with pytest.raises(sqlite3.IntegrityError):
        pair.stage()
    assert pair.writes == ["deploy"]


@pytest.mark.parametrize("change", ["production", "staging", "digest", "lost-journal"])
def test_preflight_stops_wrong_swap(pair: Pair, change: str) -> None:
    pair.stage()
    pair.qualify()
    if change == "digest":
        (pair.folder / "release.zip").write_bytes(b"replaced")
    elif change == "lost-journal":
        pair.db.unlink()
    else:
        pair.live[change] = "999"
    with pytest.raises((ValueError, sqlite3.Error)):
        pair.swap()
    assert pair.writes == ["deploy"]


def retained_release(pair: Pair, marker: str = "700") -> tuple[Path, Pin]:
    """Archive a distinct, older release before staging the new one."""
    run = replace(RUN, run="700", commit="e" * 40, tree="f" * 40)
    folder = pair.folder.parent / "previous"
    folder.mkdir()
    with ZipFile(folder / "release.zip", "x") as archive:
        archive.writestr(package.MARKER, marker + "\n")
    component = {
        "version": run.run,
        "name": "release.zip",
        "hashes": [{"alg": "SHA-256", "content": sha(folder / "release.zip")}],
    }
    (folder / "runtime.cdx.json").write_text(
        json.dumps({"metadata": {"component": component}})
    )
    for name in ("tests.xml", "summary.md"):
        (folder / name).write_text("previous results")
    data = provenance.evidence(folder, run)
    data["locks"] = {"runtime": "a" * 64, "dev": "b" * 64}
    data["created"] = (datetime.now(UTC) - timedelta(days=7)).isoformat()
    manifest = folder / provenance.MANIFEST
    manifest.write_text(json.dumps(data))
    return folder, Pin(run, sha(manifest))


def assert_journal(pair: Pair, phase: str, *, active: bool = True) -> None:
    with reservation.transaction(pair.db) as db:
        data, held = db.execute(
            "SELECT data,active FROM runs WHERE id='701'"
        ).fetchone()
    state = json.loads(data)
    assert (state["phase"], state["previous"], held) == (phase, "700", active)


def test_recovery_failed_staging_drains_before_release(pair: Pair) -> None:
    folder, old = retained_release(pair)
    pair.unhealthy = "staging"
    with pytest.raises(ValueError, match="unhealthy"):
        pair.stage()
    reservation.invalidate(pair.db, pair.pin)
    with pytest.raises(ValueError):
        pair.qualify()
    with pytest.raises(ValueError):
        pair.restore(folder, old)
    with pytest.raises(ValueError):
        reservation.reconcile(pair.db, pair.pin, drained=False, production="700")
    assert_journal(pair, "invalidated")
    provenance.verify_retained(folder, old.run, old.manifest)
    pair.probe("production", old.run.run)
    reservation.reconcile(pair.db, pair.pin, drained=True, production=old.run.run)
    assert_journal(pair, "aborted", active=False)
    assert pair.writes == ["deploy"]


def fail_production_health(pair: Pair) -> None:
    pair.stage()
    pair.qualify()
    pair.failed_production_build = "701"
    with pytest.raises(ValueError, match="Post-swap"):
        pair.swap()
    assert pair.live == {"production": "701", "staging": "700"}
    assert_journal(pair, "health_failed")
    with pytest.raises(ValueError):
        pair.swap()


def test_failed_production_health_requires_authorized_recovery(pair: Pair) -> None:
    folder, old = retained_release(pair)
    fail_production_health(pair)
    report = json.loads((pair.folder.parent / "swap-outcome.json").read_bytes())
    assert report["result"] == "production-health-failed"
    assert "productionAfter" not in report
    with patch.object(slots, "probe", wraps=pair.probe) as probe:
        pair.restore(folder, old)
    assert probe.call_args_list == [
        probe_call("staging", "700"),
        probe_call("production", "701", marker_only=True),
        probe_call("production", "700"),
        probe_call("staging", "701", marker_only=True),
    ]
    assert pair.live == {"production": "700", "staging": "701"}
    assert_journal(pair, "restored", active=False)
    with pytest.raises(ValueError):
        pair.restore(folder, old)
    assert pair.writes == ["deploy", "deployment", "deployment"]


@pytest.mark.parametrize(
    "compatible,authorized",
    [(False, True), (True, False), ("false", True), (True, "denied"), (True, 1)],
)
def test_recovery_requires_explicit_decisions(
    pair: Pair, compatible: object, authorized: object
) -> None:
    folder, old = retained_release(pair)
    fail_production_health(pair)
    with pytest.raises(ValueError, match="approval"):
        slots.restore(
            pair.db,
            pair.pin,
            previous=old,
            retained=folder,
            compatible=cast(bool, compatible),
            authorized=cast(bool, authorized),
        )
    assert_journal(pair, "health_failed")
    assert pair.writes == ["deploy", "deployment"]


@pytest.mark.parametrize(
    "fault",
    [
        *provenance.FILES,
        "manifest.json",
        "missing",
        "marker",
        "run",
        "repository",
        "commit",
    ],
)
def test_recovery_rejects_wrong_archive(pair: Pair, fault: str) -> None:
    folder, old = retained_release(pair, "999" if fault == "marker" else "700")
    fail_production_health(pair)
    if fault == "missing":
        (folder / "release.zip").unlink()
    elif fault == "run":
        old = pair.pin
    elif fault == "repository":
        old = replace(old, run=replace(old.run, repository=PROJECT))
    elif fault == "commit":
        old = replace(old, run=replace(old.run, commit=RUN.commit))
    elif fault != "marker":
        (folder / fault).write_bytes(b"changed")
    with pytest.raises(ValueError):
        pair.restore(folder, old)
    assert_journal(pair, "health_failed")
    assert pair.writes == ["deploy", "deployment"]


@pytest.mark.parametrize("lost", ["forward", "swap-back"])
def test_recovery_lost_swap_response_freezes_both_slots(pair: Pair, lost: str) -> None:
    folder, old = retained_release(pair)
    if lost == "forward":
        pair.stage()
        pair.qualify()
    else:
        fail_production_health(pair)

    def lost_response(*args: str) -> None:
        pair.azure(*args)
        raise TimeoutError

    with (
        patch.object(slots, "azure", side_effect=lost_response),
        pytest.raises(TimeoutError),
    ):
        if lost == "forward":
            pair.swap()
        else:
            pair.restore(folder, old)
    after_timeout = list(pair.writes)
    with pytest.raises(ValueError):
        pair.swap()
    with pytest.raises(ValueError):
        pair.restore(folder, old)
    assert pair.writes == after_timeout
    if lost == "forward":
        assert pair.live == {"production": "701", "staging": "700"}
        assert_journal(pair, "swapping")
        report = json.loads((pair.folder.parent / "swap-outcome.json").read_bytes())
        assert report["result"] == "swap-uncertain"
        assert "productionAfter" not in report
    else:
        assert pair.live == {"production": "700", "staging": "701"}
        assert_journal(pair, "recovering")


@pytest.mark.parametrize("fault", ["production", "staging", "unhealthy", "restored"])
def test_recovery_probe_failure_stays_frozen(pair: Pair, fault: str) -> None:
    folder, old = retained_release(pair)
    fail_production_health(pair)
    if fault in pair.live:
        pair.live[fault] = "999"
    else:
        pair.unhealthy = "production" if fault == "restored" else "staging"
    for _ in range(2):
        with pytest.raises(ValueError):
            pair.restore(folder, old)
        assert_journal(pair, "recovering")
    assert pair.writes == ["deploy", "deployment"] + (
        ["deployment"] if fault == "restored" else []
    )


def http_reply(body: bytes, mime: str, status: int = 200) -> MagicMock:
    response = MagicMock(status=status)
    response.headers.get_content_type.return_value = mime
    response.getheader.return_value = "no-store"
    response.read.side_effect = lambda limit: body[:limit]
    return response


HOME = b'<body><main data-page="home">Welcome</main></body>'


@pytest.mark.parametrize(
    ("body", "mime", "status"),
    [
        (HOME, "text/html", 302),
        (HOME, "text/plain", 200),
        (b'{"name":"The Thread to Knowledge"}', "application/json", 200),
        (b"<body><main>Unrelated site</main></body>", "text/html", 200),
        (b"<body><form><input type=password></form></body>", "text/html", 200),
        (HOME.replace(b"Welcome", b"<form>Log in</form>"), "text/html", 200),
        (HOME.replace(b"home", b"story"), "text/html", 200),
        (b"<!--" + HOME + b"-->", "text/html", 200),
        (b"<script>" + HOME + b"</script>", "text/html", 200),
        (b"<template>" + HOME + b"</template>", "text/html", 200),
        (HOME.split(b"</main>")[0], "text/html", 200),
        (HOME + b" " * (1024 * 1024), "text/html", 200),
    ],
)
def test_reject_invalid_home(body: bytes, mime: str, status: int) -> None:
    client = MagicMock()
    client.getresponse.return_value = http_reply(body, mime, status)
    with pytest.raises(ValueError):
        package.probe(client, "701")
    client.request.assert_called_once_with("GET", "/")
    client.close.assert_called_once()


@pytest.mark.parametrize(
    ("body", "mime", "cache"),
    [
        (b'{"build":"700"}', "application/json", "no-store"),
        (b'{"build":"701","extra":1}', "application/json", "no-store"),
        (b'{"build":"701"}', "text/html", "no-store"),
        (b'{"build":"701"}', "application/json", "public"),
        (b'{"build":"701"}' + b" " * 4096, "application/json", "no-store"),
    ],
)
def test_reject_invalid_marker(body: bytes, mime: str, cache: str) -> None:
    client = MagicMock()
    health = http_reply(body, mime)
    health.getheader.return_value = cache
    client.getresponse.side_effect = [http_reply(HOME, "text/html"), health]
    with pytest.raises(ValueError):
        package.probe(client, "701")
    client.request.assert_called_with("GET", "/healthz")


@pytest.mark.parametrize("failure", [False, True])
def test_html_slot_checks_and_recovery(
    candidate: tuple[Path, Pin], failure: bool
) -> None:
    pair = Pair(candidate)
    folder, previous = retained_release(pair)
    requests: list[tuple[str, str, str]] = []
    page = b"<html><head>" + b" " * 8192 + b"</head>" + HOME + b"</html>"

    def connect(host: str, timeout: int) -> MagicMock:
        slot = {
            "stage.example.invalid": "staging",
            "live.example.invalid": "production",
        }[host]
        client = MagicMock()

        def reply() -> MagicMock:
            method, path = client.request.call_args.args
            assert method == "GET"
            build = pair.live[slot]
            requests.append((slot, build, path))
            if path == "/healthz":
                return http_reply(
                    json.dumps({"build": build}).encode(), "application/json"
                )
            assert path == "/"
            if failure and slot == "production" and build == "701":
                return http_reply(b"<body>Sign in</body>", "text/html")
            return http_reply(page, "text/html")

        client.getresponse.side_effect = reply
        return client

    def full(slot: str, build: str) -> list[tuple[str, str, str]]:
        return [(slot, build, "/"), (slot, build, "/healthz")]

    with (
        patch.object(slots, "azure", side_effect=pair.azure),
        patch.object(slots, "HTTPSConnection", side_effect=connect),
        patch.object(time, "sleep"),
    ):
        pair.stage()
        pair.qualify()
        requests.clear()
        before = full("staging", "701") + full("production", "700")
        if not failure:
            pair.swap()
            assert requests == before + full("production", "701") + full(
                "staging", "700"
            )
            assert_journal(pair, "verified", active=False)
            return
        with pytest.raises(ValueError, match="Post-swap production health failed"):
            pair.swap()
        assert requests == before + [("production", "701", "/")] * 3
        requests.clear()
        pair.restore(folder, previous)
        assert requests == (
            full("staging", "700")
            + [("production", "701", "/healthz")]
            + full("production", "700")
            + [("staging", "701", "/healthz")]
        )
        assert_journal(pair, "restored", active=False)


def test_bounded_probes(candidate: tuple[Path, Pin]) -> None:
    with (
        patch.object(slots, "HTTPSConnection"),
        patch.object(time, "sleep"),
        patch.object(package, "probe", side_effect=TimeoutError) as client,
        pytest.raises(ValueError),
    ):
        slots.probe("staging", "701")
    assert client.call_count == 3


@pytest.mark.parametrize("fault", ["", "source", "tree", "parents", "quality"])
def test_main_retests_without_rebuilding(
    candidate: tuple[Path, Pin], fault: str
) -> None:
    folder, pin = candidate
    parents = TARGET + " " + (MERGE if fault == "source" else RUN.commit)
    if fault == "parents":
        parents = RUN.commit

    def git(*args: str) -> bytes:
        if args[0] == "show":
            return parents.encode()
        return (MERGE if fault == "tree" else RUN.tree).encode()

    def checks(output: Path) -> int:
        output.mkdir()
        return int(fault == "quality")

    with (
        patch.object(git_checks, "git", side_effect=git),
        patch.object(dev_build, "check_checkout") as checkout,
        patch.object(pr_checks, "run", side_effect=checks),
        patch.object(package, "verify") as verify,
        patch.object(package, "build") as build,
    ):
        if fault:
            with pytest.raises(ValueError):
                release.validate_merge(pin, MERGE, folder)
            verify.assert_not_called()
        else:
            release.validate_merge(pin, MERGE, folder)
            verify.assert_called_once_with(folder / "release.zip", "701")
            assert json.loads(
                (folder.parent / "main-results/merge.json").read_bytes()
            ) == release.receipt(pin, MERGE, TARGET, sha(folder / "release.zip"))
        checkout.assert_called_with(MERGE)
        build.assert_not_called()


def test_pipeline_run_form_compatibility() -> None:
    # Check definitions and shared templates, including PR-only template arguments.
    pipelines = locks.ROOT / "pipelines"
    files = [*pipelines.rglob("*.yml"), *pipelines.rglob("*.yaml")]
    assert {"pr", "dev", "staging", "main"} <= {path.stem for path in files}
    for path in files:
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert "settableVariables" not in str(config), path


def test_pipelines_pin_download_and_protected_swap() -> None:
    def pipeline(name: str) -> dict[str, object]:
        value = yaml.safe_load((locks.ROOT / "pipelines" / (name + ".yml")).read_text())
        assert isinstance(value, dict)
        return value

    download = pipeline("download")["steps"]
    assert isinstance(download, list)
    inputs = download[0]["inputs"]
    assert inputs["buildVersionToDownload"] == "specific"
    assert (
        inputs["pipelineId"] == "$(DEV_RUN)"
        and inputs["definition"] == "$(DEV_DEFINITION_ID)"
    )
    assert (
        not inputs["allowFailedBuilds"] and not inputs["allowPartiallySucceededBuilds"]
    )
    evidence = pipeline("evidence")["steps"]
    assert isinstance(evidence, list)
    smoke, gate, download = evidence
    assert smoke["inputs"]["definition"] == "$(STAGING_DEFINITION_ID)"
    assert smoke["inputs"]["branchName"] == "refs/heads/dev"
    assert gate["env"] == {
        "STAGING_RUN": "$(smoke.BuildNumber)",
        "SYSTEM_ACCESSTOKEN": "$(System.AccessToken)",
    }
    assert gate["target"] == {"commands": "restricted"}
    assert download == {"template": "download.yml"}
    staging = pipeline("staging")
    main = pipeline("main")
    assert staging["trigger"] == "none"
    assert "InsightsEngineServiceConnection" not in str(staging)
    assert main["trigger"] == {"batch": False, "branches": {"include": ["main"]}}
    assert "scripts.dev_build" not in str(main)
    for name in ["staging", "main", "pr", "dev"]:
        assert pipeline(name)["pool"] == {"vmImage": "ubuntu-24.04"}
    assert "thread-slots" in str(pipeline("slot-lock"))
    for config, env, group, connection in [
        (staging, "staging", "TTK-Staging", "InsightsEngineAzureServiceConnection"),
        (main, "production", "TTK-Production", "InsightsEngineServiceConnection"),
    ]:
        variables = config["variables"]
        assert isinstance(variables, list)
        assert variables[:2] == [{"group": "TTK-Shared"}, {"group": group}]
        stages = config["stages"]
        assert isinstance(stages, list)
        stage = stages[-1]
        assert stage["lockBehavior"] == "sequential"
        lock, *before, job, after = stage["jobs"]
        assert after["template"] == "verify-sites.yml"
        assert after["parameters"]["after"] == job["deployment"]
        assert after["parameters"]["job"] == (
            "CheckStaging" if env == "staging" else "CheckProduction"
        )
        if env == "production":
            assert before[0]["parameters"]["after"] == "LockSlots"
            assert before[0]["parameters"]["job"] == "BeforeSwap"
            assert "dependencies.BeforeSwap.result" in job["condition"]
        assert lock == {"template": "slot-lock.yml"}
        assert job["environment"] == f"ttk-{env}" and job["dependsOn"] == (
            "LockSlots" if env == "staging" else "BeforeSwap"
        )
        steps = job["strategy"]["runOnce"]["deploy"]["steps"]
        assert steps[0] == {"download": "none"}
        assert steps[1]["checkout"] == "self" and not steps[1]["persistCredentials"]
        deploy = steps[-2]
        assert deploy["task"] == "AzureCLI@2"
        assert deploy["inputs"]["azureSubscription"] == connection
        assert deploy["target"] == {"commands": "restricted"}
        assert deploy["inputs"]["visibleAzLogin"] is False
        assert "target" not in deploy["inputs"] and "target" not in deploy.get(
            "env", {}
        )
        assert steps[-1]["template"] == "publish.yml"
        artifact = "staging-smoke" if env == "staging" else "swap-outcome"
        assert steps[-1]["parameters"] == {
            "artifact": artifact,
            "path": artifact + ".json",
        }
        if env == "production":
            validation = stages[0]["jobs"][0]["steps"]
            assert {"template": "evidence.yml"} in validation
            review = next(step for step in validation if step.get("name") == "review")
            assert review["target"] == {"commands": "restricted"}
            assert stage["variables"]["REVIEWED_BUILD"] == (
                "$[ stageDependencies.Validate.CheckMerge.outputs['review.expectedBuild'] ]"
            )
            assert deploy["env"]["REVIEWED_BUILD"] == "$(REVIEWED_BUILD)"
            assert "eq(dependencies.Validate.result, 'Succeeded')" in stage["condition"]
            assert stage["dependsOn"] == "Validate"
            assert "InsightsEngineServiceConnection" not in str(stages[0])
            assert "scripts.release validate" in str(stages[0])
            assert {"template": "evidence.yml"} in steps
            assert steps[-3]["inputs"]["buildType"] == "current"
            assert "scripts.release swap" in str(steps)
        else:
            assert (
                "ResourceTrigger" in stage["condition"]
                and "refs/heads/dev" in stage["condition"]
            )
            assert {"template": "download.yml"} in steps
            script = deploy["inputs"]["inlineScript"]
            assert "set -euo pipefail" in script
            assert "python -B -m scripts.release stage 2>&1 |" in script
            assert "parameters" not in staging
            assert "$(resources.pipeline.devBuild.runID)" in str(variables)
            assert staging["resources"] == {
                "pipelines": [
                    {
                        "pipeline": "devBuild",
                        "source": "TTK_Dev_Build",
                        "trigger": {"branches": {"include": ["refs/heads/dev"]}},
                    }
                ]
            }
            assert "/^Release blocked - " in script
            assert "Staging failed." not in script
    publish = pipeline("publish")["steps"]
    assert isinstance(publish, list)
    guard, task = publish
    assert guard["condition"] == "failed()" and guard["name"] == "reportCheck"
    assert "variable=available;isOutput=true" in guard["bash"]
    assert task["task"] == "PublishPipelineArtifact@1"
    assert task["condition"] == (
        "or(succeeded(), and(failed(), eq(variables['reportCheck.available'], 'true')))"
    )


@pytest.mark.parametrize(
    "fault",
    [
        "",
        "fork",
        "bypass",
        "source",
        "target",
        "pr",
        "author",
        "first-parent",
        "strategy",
    ],
)
def test_completed_pr_evidence(pair: Pair, fault: str) -> None:
    author = "12345678-1234-4234-9234-123456789012"
    pr: dict[str, object] = {
        "pullRequestId": 18 if fault == "pr" else 17,
        "status": "completed",
        "mergeStatus": "succeeded",
        "sourceRefName": "refs/heads/dev",
        "targetRefName": "refs/heads/main" if fault != "target" else "refs/heads/other",
        "repository": {"id": REPO},
        "lastMergeCommit": {"commitId": MERGE},
        "lastMergeSourceCommit": {
            "commitId": RUN.commit if fault != "source" else MERGE
        },
        "lastMergeTargetCommit": {
            "commitId": MERGE if fault == "first-parent" else TARGET
        },
        "completionOptions": {
            "bypassPolicy": fault == "bypass",
            "mergeStrategy": "squash" if fault == "strategy" else "noFastForward",
        },
        "createdBy": {"id": author},
        "reviewers": [
            {
                "id": author,
                "vote": 10,
                "votedFor": [{"id": PROJECT if fault == "author" else GROUP}],
            }
        ],
    }
    if fault == "fork":
        pr["forkSource"] = {}
    pair.stage()
    slots.gate(pair.db, pair.pin, 17, RUN.commit, RUN.tree)
    with (
        patch.object(dev_build, "merged_pr", return_value=pr),
        patch.object(dev_build, "approved_policy", return_value=True),
    ):
        if fault:
            with pytest.raises(ValueError):
                slots.qualify(
                    pair.db,
                    pair.pin,
                    release.completed_pr(pair.pin, MERGE, TARGET),
                    MERGE,
                    "901",
                    pair.digest,
                    pair.results,
                )
        else:
            assert release.completed_pr(pair.pin, MERGE, TARGET) == 17


@pytest.mark.parametrize(
    "bad",
    [
        "ENVIRONMENT_ID",
        "SYSTEM_DEFINITIONID",
        "BUILD_REASON",
        "SYSTEM_JOBATTEMPT",
        "SYSTEM_STAGEATTEMPT",
        "BUILD_SOURCEBRANCH",
        "BUILD_BUILDID",
        "BUILD_REPOSITORY_ID",
        "SYSTEM_TEAMPROJECTID",
        "SYSTEM_PULLREQUEST_PULLREQUESTID",
    ],
)
def test_unauthorized_production_job_leaves_slots_unchanged(
    pair: Pair, bad: str
) -> None:
    pair.stage()
    pair.qualify()
    env = {
        "DEV_RUN": RUN.run,
        "BUILD_REPOSITORY_ID": REPO,
        "BUILD_REPOSITORY_PROVIDER": "TfsGit",
        "SYSTEM_TEAMPROJECTID": PROJECT,
        "SYSTEM_PULLREQUEST_PULLREQUESTID": "",
        "BUILD_SOURCEBRANCH": "refs/heads/main",
        "BUILD_REASON": "IndividualCI",
        "BUILD_SOURCEVERSION": MERGE,
        "BUILD_BUILDID": "901",
        "SYSTEM_STAGEATTEMPT": "1",
        "SYSTEM_JOBATTEMPT": "1",
        "SYSTEM_DEFINITIONID": "8",
        "PROMOTION_DEFINITION_ID": "8",
        "ENVIRONMENT_ID": "5",
        "PRODUCTION_ENVIRONMENT_ID": "5",
    }
    env[bad] = "0"
    with patch.dict(os.environ, env), pytest.raises(ValueError):
        release.run("swap")
    assert pair.writes == ["deploy"] and pair.live["production"] == "700"


def test_other_connection_cannot_release_during_write(pair: Pair) -> None:
    pair.stage()
    with (
        reservation.hold(pair.db, pair.pin, "staged"),
        pytest.raises(sqlite3.OperationalError),
    ):
        reservation.reconcile(pair.db, pair.pin, drained=True, production="700")


@pytest.mark.parametrize("decision", ["rejected", "expired"])
def test_external_approval_failure_keeps_production_unchanged(
    pair: Pair, decision: str
) -> None:
    pair.stage()
    pair.qualify()
    # The external check never dispatches the job. Simulate operator invalidation
    # on rejection and a delayed attempt after the reservation expires.
    if decision == "expired":
        with (
            patch.object(time, "time", return_value=time.time() + 700),
            pytest.raises(ValueError),
        ):
            pair.swap()
    reservation.invalidate(pair.db, pair.pin)
    assert_journal(pair, "invalidated")
    with pytest.raises(ValueError):
        pair.swap()
    reservation.reconcile(pair.db, pair.pin, drained=True, production="700")
    with pytest.raises(ValueError):
        pair.swap()
    assert pair.live["production"] == "700"
    assert pair.writes == ["deploy"]
    assert not (pair.folder.parent / "swap-outcome.json").exists()


@pytest.fixture
def checkout(pair: Pair) -> Iterator[Pair]:
    with pytest.MonkeyPatch.context() as monkeypatch:
        for key in list(os.environ):
            if key.startswith("GIT_"):
                monkeypatch.delenv(key)
        repo = pair.folder.parent / "checkout"
        repo.mkdir()
        monkeypatch.chdir(repo)
        yield pair


def test_real_merge_uses_recorded_source_when_dev_advances(checkout: Pair) -> None:
    pair = checkout

    def git(*args: str) -> str:
        return git_checks.git(*args).decode().strip()

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Offline fixture")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "commit.gpgSign", "false")
    target = git("commit-tree", git("write-tree"), "-m", "target")
    for name in ("main.py", "config.py", "app/__init__.py"):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture\n")
    git("add", "main.py", "config.py", "app")
    tree = git("write-tree")
    source = git("commit-tree", tree, "-p", target, "-m", "dev")
    merge = git("commit-tree", tree, "-p", target, "-p", source, "-m", "promotion")
    git("update-ref", "HEAD", merge)
    git("update-ref", "refs/heads/dev", source)
    run = replace(RUN, commit=source, tree=tree)
    (pair.folder / provenance.MANIFEST).unlink()
    provenance.write(pair.folder, run.run, source)
    pair.pin = Pin(run, sha(pair.folder / provenance.MANIFEST))
    uri = "https://dev.azure.com/example/project/_git/app"
    active = {
        "pullRequestId": 17,
        "status": "active",
        "repository": {"id": REPO, "remoteUrl": uri},
        "sourceRefName": "refs/heads/dev",
        "targetRefName": "refs/heads/main",
        "lastMergeSourceCommit": {"commitId": source},
    }
    completed = active | {
        "status": "completed",
        "mergeStatus": "succeeded",
        "lastMergeTargetCommit": {"commitId": target},
        "lastMergeCommit": {"commitId": merge},
        "completionOptions": {"mergeStrategy": "noFastForward"},
        "createdBy": {"id": PROJECT},
        "reviewers": [{"id": PROJECT, "vote": 10, "votedFor": [{"id": GROUP}]}],
    }

    def metadata(path: str, token: str) -> object:
        if "/pullrequests/17?" in path:
            return active
        build = lookup(path, token)
        assert isinstance(build, dict)
        return build | {"sourceVersion": source}

    def checks(output: Path) -> int:
        main_reports(output)
        return 0

    env = release_env() | {
        "BUILD_SOURCEVERSION": source,
        "TRIGGER_COMMIT": source,
        "STAGING_RUN": "801",
    }
    with (
        patch.object(validate_main_pr, "lookup", side_effect=metadata),
        patch.object(dev_build, "merged_pr", return_value=completed),
        patch.object(pr_checks, "run", side_effect=checks),
        patch.object(package, "verify") as verify,
        patch.object(package, "build") as build,
        patch.object(dev_build, "approved_policy", return_value=True),
        patch.object(slots, "production_build", side_effect=AssertionError),
        patch.object(slots, "probe", side_effect=AssertionError),
        patch.dict(os.environ, env),
    ):
        git("update-ref", "HEAD", source)
        release.run("stage")
        root = pair.folder.parent
        (root / "smoke").mkdir()
        shutil.copy(root / "staging-smoke.json", root / "smoke")
        git("update-ref", "HEAD", merge)
        os.environ.update(
            {
                "SYSTEM_DEFINITIONID": "11",
                "SYSTEM_PULLREQUEST_PULLREQUESTID": "17",
                "BUILD_REASON": "PullRequest",
                "SYSTEM_PULLREQUEST_SOURCECOMMITID": source,
                "SYSTEM_PULLREQUEST_ISFORK": "False",
                "SYSTEM_PULLREQUEST_SOURCEBRANCH": "refs/heads/dev",
                "SYSTEM_PULLREQUEST_TARGETBRANCH": "refs/heads/main",
                "SYSTEM_PULLREQUEST_SOURCEREPOSITORYURI": uri,
                "BUILD_SOURCEVERSION": merge,
                "BUILD_SOURCEBRANCH": "refs/pull/17/merge",
                "BUILD_BUILDID": "850",
            }
        )
        release.run("gate")
        release.run("verify")
        advanced = git("commit-tree", tree, "-p", source, "-m", "later dev")
        git("update-ref", "refs/heads/dev", advanced)
        assert git("rev-parse", "dev") != source
        os.environ.update(
            {
                "SYSTEM_DEFINITIONID": "8",
                "PROMOTION_DEFINITION_ID": "8",
                "BUILD_SOURCEBRANCH": "refs/heads/main",
                "BUILD_BUILDID": "901",
                "SYSTEM_PULLREQUEST_PULLREQUESTID": "",
                "BUILD_REASON": "IndividualCI",
            }
        )
        release.run("gate")
        with patch.dict(os.environ):
            del os.environ["SYSTEM_ACCESSTOKEN"]
            release.run("validate")
        verify.assert_called_once_with(pair.folder / "release.zip", RUN.run)
        build.assert_not_called()
        assert pair.writes == ["deploy"]
        review = pair.results / "review.json"
        packet = json.loads(review.read_bytes())
        assert packet["source"] == source and packet["merge"] == merge
        assert (
            packet["zipSha256"] == pair.digest
            and packet["manifestSha256"] == pair.pin.manifest
        )
        assert packet["stagingRun"] == "801" and packet["promotion"] == "901"
        assert packet["verification"] == "CheckStaging"
        assert packet["reportSha256"] == sha(root / "smoke/staging-smoke.json")
        # Simulate dispatch by the protected environment after explicit swap approval.
        os.environ.update({"PRODUCTION_ENVIRONMENT_ID": "5", "ENVIRONMENT_ID": "5"})
        with patch.object(slots, "deploy") as deploy, patch.object(locks, "pip") as pip:
            release.run("swap")
            deploy.assert_not_called()
            pip.assert_not_called()
        build.assert_not_called()

        assert pair.writes == ["deploy", "deployment"]
        raw = (pair.folder.parent / "swap-outcome.json").read_text()
        report = json.loads(raw)
        assert report["result"] == "swap-command-completed"
        assert report["nextCheck"] == "CheckProduction"
        assert report["reviewSha256"] == sha(review)
        assert report["zipSha256"] == pair.digest
        assert pair.live == {"production": "701", "staging": "700"}
        assert "productionAfter" not in report
        for word in ("fixture", "private", "example.invalid"):
            assert word not in raw and word not in review.read_text()


@pytest.mark.parametrize(
    "file,old,new",
    [
        ("summary.md", "| audit | Passed |", "| audit | Failed |"),
        ("summary.md", "| secrets | Passed |", ""),
        ("summary.md", "95.45%", "99.99%"),
        ("summary.md", "95.45%** (37", "86.36%** (33"),
        ("tests.xml", 'failures="0"', 'failures="1"'),
        ("tests.xml", 'tests="2"', 'tests="3"'),
        ("tests.xml", '<testcase name="private"/>', "<testcase><error/></testcase>"),
        ("tests.xml", "</testsuite>", ""),
    ],
)
def test_review_rejects_incomplete_main_evidence(
    pair: Pair, file: str, old: str, new: str
) -> None:
    pair.stage()
    slots.gate(pair.db, pair.pin, 17, RUN.commit, RUN.tree)
    main_reports(pair.results)
    path = pair.results / file
    path.write_text(path.read_text().replace(old, new))
    with pytest.raises(ValueError):
        slots.qualify(pair.db, pair.pin, 17, MERGE, "901", pair.digest, pair.results)
    assert_journal(pair, "staged")
    assert not (pair.folder.parent / promotion.REVIEW).exists()
    assert pair.writes == ["deploy"]


@pytest.mark.parametrize("fault", ["missing", "changed", "dev-run", "stage-run", "zip"])
def test_swap_rechecks_eligibility_and_review(pair: Pair, fault: str) -> None:
    pair.stage()
    pair.qualify()
    path = pair.folder.parent / promotion.REVIEW
    if fault == "missing":
        path.unlink()
    elif fault == "changed":
        path.write_text("private")
    elif fault == "zip":
        (pair.folder / "release.zip").write_bytes(b"replaced")
    stage = STAGED | {"result": "failed"} if fault == "stage-run" else STAGED
    dev = BUILD | {"deleted": True} if fault == "dev-run" else BUILD
    with (
        patch.object(validate_main_pr, "lookup", side_effect=[stage, dev]),
        pytest.raises(ValueError),
    ):
        pair.swap()
    assert pair.writes == ["deploy"]
    assert pair.live["production"] == "700"
    assert_journal(pair, "swapping")
    raw = (pair.folder.parent / "swap-outcome.json").read_text()
    assert json.loads(raw)["result"] == "preflight-failed" and "private" not in raw


def test_swap_wrong_retained_slot_freezes_without_retry(pair: Pair) -> None:
    pair.stage()
    pair.qualify()

    def changed(*args: str) -> None:
        pair.azure(*args)
        pair.live["staging"] = "999"

    with patch.object(slots, "azure", side_effect=changed), pytest.raises(ValueError):
        pair.swap()
    assert_journal(pair, "swapping")
    with pytest.raises(ValueError):
        pair.swap()
    assert pair.writes == ["deploy", "deployment"]
    report = json.loads((pair.folder.parent / "swap-outcome.json").read_bytes())
    assert report["result"] == "retained-health-failed"
    assert report["productionAfter"] == "701" and "stagingAfter" not in report


def test_process_cancellation_keeps_exclusive_ownership_until_drained(
    pair: Pair,
) -> None:
    pair.stage()
    pair.qualify()
    # Bind to the same durable record from a separate operator process.
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            (
                "from pathlib import Path; import sys; "
                "from scripts.reservation import Pin, Run, invalidate; "
                "invalidate(Path(sys.argv[1]), Pin(Run(*sys.argv[2:8]), sys.argv[8]))"
            ),
            str(pair.db),
            PROJECT,
            REPO,
            RUN.definition,
            RUN.run,
            RUN.commit,
            RUN.tree,
            pair.pin.manifest,
        ],
        check=True,
        timeout=15,
    )
    with pytest.raises(ValueError):
        pair.swap()
    with pytest.raises(ValueError):
        reservation.reconcile(pair.db, pair.pin, drained=False, production="700")
    other = replace(pair.pin, run=replace(RUN, run="702"))
    next_record = reservation.Record(
        "deploying", int(time.time()) + 60, "700", "other", "802", slots.pair_identity()
    )
    with pytest.raises(sqlite3.IntegrityError):
        reservation.reserve(pair.db, other, next_record)
    reservation.reconcile(pair.db, pair.pin, drained=True, production="700")
    reservation.reserve(pair.db, other, next_record)
    with pytest.raises(ValueError):
        pair.swap()
    assert pair.writes == ["deploy"]


@pytest.mark.parametrize(
    "key",
    [
        "STAGING_HOST",
        "PRODUCTION_HOST",
        "APP_SERVICE_NAME",
        "APP_RESOURCE_GROUP",
        "STAGING_DEFINITION_ID",
    ],
)
def test_changed_pair_cannot_continue(
    pair: Pair, key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    pair.stage()
    monkeypatch.setenv(key, "other.example.invalid")
    with pytest.raises(ValueError, match="pair"):
        pair.qualify()
    assert pair.writes == ["deploy"]


def test_writer_checks_integrity_again_under_reservation(pair: Pair) -> None:
    with (
        patch.object(
            slots,
            "probe",
            side_effect=lambda *args: (pair.folder / "release.zip").write_bytes(
                b"changed"
            ),
        ),
        pytest.raises(ValueError),
    ):
        pair.stage()
    assert not pair.writes
    with reservation.hold(pair.db, pair.pin, "deploying") as state:
        assert state.stage_run == "801"


def release_env() -> dict[str, str]:
    return {
        "DEV_RUN": RUN.run,
        "BUILD_REPOSITORY_ID": REPO,
        "BUILD_REPOSITORY_PROVIDER": "TfsGit",
        "SYSTEM_TEAMPROJECTID": PROJECT,
        "SYSTEM_PULLREQUEST_PULLREQUESTID": "",
        "BUILD_SOURCEBRANCH": "refs/heads/dev",
        "BUILD_REASON": "ResourceTrigger",
        "TRIGGER_DEFINITION": RUN.definition,
        "TRIGGER_ALIAS": "devBuild",
        "TRIGGER_COMMIT": RUN.commit,
        "TRIGGER_RUN": RUN.run,
        "TRIGGER_BRANCH": dev_build.DEV,
        "REVIEWED_BUILD": RUN.run,
        "BUILD_SOURCEVERSION": RUN.commit,
        "BUILD_BUILDID": "801",
        "SYSTEM_STAGEATTEMPT": "1",
        "SYSTEM_JOBATTEMPT": "1",
        "SYSTEM_DEFINITIONID": "9",
        "STAGING_ENVIRONMENT_ID": "6",
        "ENVIRONMENT_ID": "6",
    }


@pytest.mark.parametrize(
    "field",
    [
        "BUILD_SOURCEVERSION",
        "BUILD_SOURCEBRANCH",
        "BUILD_REASON",
        "SYSTEM_DEFINITIONID",
        "ENVIRONMENT_ID",
        "SYSTEM_JOBATTEMPT",
        "SYSTEM_PULLREQUEST_PULLREQUESTID",
    ],
)
def test_stage_job_rejects_foreign_context(pair: Pair, field: str) -> None:
    with (
        patch.dict(os.environ, release_env() | {field: "123"}),
        pytest.raises(ValueError),
    ):
        release.run("stage")
    assert not pair.writes


def test_redacted_smoke_artifact(pair: Pair) -> None:
    with (
        patch.object(slots, "probe") as probe,
        patch.object(slots, "HTTPSConnection") as http,
    ):
        report = json.loads(make_report(pair).read_bytes())
    http.assert_not_called()
    probe.assert_not_called()
    assert report["result"] == "deployed"
    assert report["deploymentLog"] == "passed"
    assert report["verification"] == "CheckStaging"
    assert report["zipSha256"] == pair.digest
    assert "rootAndHealth" not in report and "productionBefore" not in report
    assert pair.writes == ["deploy"]


@pytest.mark.parametrize(
    "records",
    [
        [],
        [DECISION, DECISION],
        [DECISION | {"attempt": 2}],
        [DECISION | {"result": "failed"}],
        [DECISION | {"result": "skipped"}],
        [DECISION | {"state": "inProgress"}],
        [DECISION | {"task": {"name": "Bash"}}],
    ],
)
def test_reject_missing_or_unsuccessful_review(
    pair: Pair, records: list[object]
) -> None:
    with (
        patch.object(validate_main_pr, "lookup", return_value={"records": records}),
        pytest.raises(ValueError, match="CheckStaging"),
    ):
        release.confirm_review(RUN, "801")
    assert not pair.writes


def test_manual_job() -> None:
    template = yaml.safe_load((locks.ROOT / "pipelines/verify-sites.yml").read_text())
    job = template["jobs"][0]
    (task,) = job["steps"]
    assert job["pool"] == "server"
    assert task["task"] == "ManualValidation@1"
    assert "ttk_contributor" in task["inputs"]["approvers"]
    assert task["inputs"]["onTimeout"] == "reject"
    assert job["timeoutInMinutes"] > task["timeoutInMinutes"] == 60
    assert "Succeeded" in job["condition"]


@pytest.mark.parametrize("levels", [[], [0, 2], [None], [True], [3], None])
def test_require_deployment_log_without_errors(levels: object) -> None:
    with (
        patch.object(slots, "azure", side_effect=["deployment-801", levels]),
        pytest.raises(ValueError, match="log"),
    ):
        slots.deploy(Path("release.zip"))


def test_cli_only_targets_staging_and_filters_log_output(
    candidate: tuple[Path, Pin],
) -> None:
    with (
        patch.object(shutil, "which", return_value="az"),
        patch.object(subprocess, "run") as run,
    ):
        run.side_effect = [
            subprocess.CompletedProcess([], 0, b'"deploy-801"'),
            subprocess.CompletedProcess([], 0, b"[0]"),
        ]
        slots.deploy(candidate[0] / "release.zip")
        assert run.call_count == 2
        for call in run.call_args_list:
            args = call.args[0]
            assert args[args.index("--slot") + 1] == "staging"
            assert "SYSTEM_ACCESSTOKEN" not in call.kwargs["env"]
            assert call.kwargs["check"] and call.kwargs["stderr"] == subprocess.DEVNULL


@pytest.mark.parametrize(
    "change",
    [
        {"result": "failed"},
        {"status": "inProgress"},
        {"result": "canceled"},
        {"definition": {"id": 7}},
        {"sourceVersion": MERGE},
        {"reason": "individualCI"},
        {"id": 802},
    ],
)
def test_require_successful_matching_staging_run(
    pair: Pair, change: dict[str, object]
) -> None:
    pair.stage()
    with (
        patch.object(validate_main_pr, "lookup", side_effect=[BUILD, STAGED | change]),
        pytest.raises(ValueError),
    ):
        pair.qualify()
    with pytest.raises(ValueError):
        pair.swap()
    assert pair.writes == ["deploy"]


def make_report(pair: Pair) -> Path:
    root = pair.folder.parent
    with (
        patch.dict(os.environ, release_env()),
        patch.object(dev_build, "check_checkout"),
        patch.object(git_checks, "git", return_value=RUN.tree.encode()),
    ):
        release.run("stage")
    (root / "smoke").mkdir()
    shutil.copy(root / "staging-smoke.json", root / "smoke")
    return root / "smoke/staging-smoke.json"


@pytest.mark.parametrize(
    "field",
    [
        "source",
        "tree",
        "devRun",
        "stagingRun",
        "verification",
        "result",
        "manifestSha256",
        "zipSha256",
        "deploymentLog",
    ],
)
def test_wrong_staging_report_blocks_pr(pair: Pair, field: str) -> None:
    report = make_report(pair)
    data = json.loads(report.read_bytes())
    data[field] = "9" * len(data[field])
    report.write_text(json.dumps(data))
    with (
        patch.dict(
            os.environ,
            {
                "BUILD_REASON": "PullRequest",
                "STAGING_RUN": "801",
                "DEV_RUN": "701",
                "SYSTEM_PULLREQUEST_SOURCECOMMITID": RUN.commit,
            },
        ),
        patch.object(git_checks, "validate"),
        patch.object(validate_main_pr, "validate"),
        patch.object(git_checks, "git", return_value=RUN.tree.encode()),
        patch.object(release, "parents", return_value=TARGET),
        pytest.raises(ValueError),
    ):
        release.run("gate")
        release.run("verify")
    assert pair.writes == ["deploy"]


@pytest.mark.parametrize(
    "fault",
    [
        "reviewed-build",
        "lost-response",
        "zip",
        "promotion",
        "report",
        "tests",
        "summary",
        "slot-pair",
    ],
)
def test_hosted_swap_blocks_replacement(pair: Pair, fault: str) -> None:
    report = make_report(pair)
    env = release_env() | {
        "BUILD_SOURCEBRANCH": release.MAIN,
        "BUILD_REASON": "IndividualCI",
        "BUILD_SOURCEVERSION": MERGE,
        "BUILD_BUILDID": "901",
        "SYSTEM_DEFINITIONID": "8",
        "PROMOTION_DEFINITION_ID": "8",
        "PRODUCTION_ENVIRONMENT_ID": "5",
        "ENVIRONMENT_ID": "5",
    }
    with (
        patch.dict(os.environ, env),
        patch.object(dev_build, "check_checkout"),
        patch.object(git_checks, "git", return_value=RUN.tree.encode()),
        patch.object(release, "parents", return_value=TARGET),
    ):
        main_reports(pair.results)
        (pair.results / "merge.json").write_text(
            json.dumps(release.receipt(pair.pin, MERGE, TARGET, pair.digest))
        )
        data = release.read_report(pair.folder.parent)
        review = release.review_data(pair.folder.parent, pair.pin, data)
        (pair.results / "review.json").write_text(json.dumps(review))
        if fault == "lost-response":
            with (
                patch.object(
                    slots, "azure", side_effect=TimeoutError("private")
                ) as command,
                pytest.raises(ValueError, match="stop and reconcile"),
            ):
                release.run("swap")
            command.assert_called_once()
            outcome = json.loads(
                (pair.folder.parent / "swap-outcome.json").read_bytes()
            )
            assert outcome["result"] == "swap-uncertain"
            assert "nextCheck" not in outcome
            return
        if fault == "reviewed-build":
            os.environ["REVIEWED_BUILD"] = "777"
        elif fault == "zip":
            (pair.folder / "release.zip").write_text("changed")
        elif fault == "promotion":
            os.environ["BUILD_BUILDID"] = "902"
        elif fault == "report":
            report.write_text(json.dumps(data | {"stagingRun": "802"}))
        elif fault == "slot-pair":
            os.environ["STAGING_HOST"] = "other.example.invalid"
        else:
            (
                pair.results / ("tests.xml" if fault == "tests" else "summary.md")
            ).write_text("changed")
        with pytest.raises(ValueError):
            release.run("swap")
        assert pair.writes == ["deploy"]


@pytest.mark.parametrize("build", ["700", "", "0", "other"])
def test_observe_baseline(build: str, candidate: tuple[Path, Pin]) -> None:
    with (
        patch.object(slots, "HTTPSConnection"),
        patch.object(
            package, "read_response", return_value=json.dumps({"build": build})
        ),
    ):
        if build == "700":
            assert slots.production_build() == build
        else:
            with pytest.raises(ValueError):
                slots.production_build()


@pytest.mark.parametrize(
    ("fault", "expected"),
    [
        ("missing", "Staging run identity failed (missing STAGING_ENVIRONMENT_ID)"),
        ("environment", "ENVIRONMENT_ID does not match a valid STAGING_ENVIRONMENT_ID"),
        ("retry", "Unexpected SYSTEM_JOBATTEMPT"),
        ("build", "Invalid BUILD_BUILDID"),
        ("commit", "Invalid BUILD_SOURCEVERSION"),
        ("checkout", "Release checkout failed"),
        ("manifest", "Dev candidate manifest.json failed"),
        ("host", "STAGING_HOST validation failed"),
        ("alias", "Expected TTK_Dev_Build"),
        ("definition", "Check the pipeline source"),
        ("different", "Dev and staging must use the same commit"),
        ("run", "Downloaded run differs"),
        ("manual", "Unexpected BUILD_REASON"),
        ("lookup", "Dev build lookup failed (HTTP 401)"),
        ("ttl", "Dev candidate verification failed (Expired or future evidence)"),
        ("zip", "Staging ZIP deployment failed (command exited with code 7)"),
        ("log", "Staging deployment log failed"),
    ],
)
def test_stage_failure_diagnostics(pair: Pair, fault: str, expected: str) -> None:
    private = "private-url\n##vso[task.setvariable variable=unsafe]secret"

    overrides = {
        "alias": {"TRIGGER_ALIAS": private},
        "definition": {"TRIGGER_DEFINITION": "11"},
        "different": {"TRIGGER_COMMIT": MERGE},
        "run": {"TRIGGER_RUN": "702"},
        "manual": {"BUILD_REASON": "Manual"},
        "environment": {"ENVIRONMENT_ID": private},
        "retry": {"SYSTEM_JOBATTEMPT": "2"},
        "build": {"BUILD_BUILDID": private},
        "commit": {"BUILD_SOURCEVERSION": private},
        "host": {"STAGING_HOST": private},
        "ttl": {"EVIDENCE_TTL_SECONDS": "0"},
    }
    with (
        patch.dict(os.environ, release_env() | overrides.get(fault, {})),
        patch.object(sys, "argv", ["release", "stage"]),
        patch.object(dev_build, "check_checkout") as checkout,
        patch.object(git_checks, "git", return_value=RUN.tree.encode()),
        patch.object(slots, "azure", side_effect=pair.azure) as azure,
        patch.object(validate_main_pr, "lookup", side_effect=lookup) as query,
        pytest.raises(SystemExit) as error,
    ):
        if fault == "missing":
            del os.environ["STAGING_ENVIRONMENT_ID"]
        if fault == "manifest":
            (pair.folder / "manifest.json").unlink()
        checkout.side_effect = SystemExit(private) if fault == "checkout" else None
        query.side_effect = (
            validate_main_pr.LookupStatusError(401) if fault == "lookup" else lookup
        )
        azure.side_effect = {
            "zip": subprocess.CalledProcessError(7, private),
            "log": ["deployment-801", [private]],
        }.get(fault, pair.azure)
        release.main()
    message = str(error.value)
    raw = (pair.folder.parent / "staging-smoke.json").read_text()
    report = json.loads(raw)
    assert report["result"] == "failed"
    assert message == "Release blocked - " + report["failure"]
    assert expected in message
    assert all(
        word not in message + raw for word in ("private", "##vso", "fixture", "secret")
    )
    with (
        patch.object(release, "read_report", return_value=report),
        pytest.raises(ValueError, match="Staging deployment did not complete"),
    ):
        release.staged(pair.folder.parent)
    if fault not in {"zip", "log"}:
        azure.assert_not_called()


@pytest.fixture
def release_bash() -> Path:
    git = shutil.which("git")
    assert git
    bash = Path("/bin/bash")
    if os.name == "nt":
        # Git hooks can put mingw64/libexec/git-core ahead of cmd on PATH.
        root = Path(git).parents[1]
        if root.name.lower() == "libexec":
            root = root.parent
        if root.name.lower() in {"mingw64", "mingw32", "usr"}:
            root = root.parent
        bash = root / "bin/bash.exe"
    if not bash.is_file():
        pytest.skip("Requires Bash or Git for Windows")
    return bash


def test_ci_shell_diagnostics(release_bash: Path) -> None:
    pipelines = locks.ROOT / "pipelines"
    quality, evidence = yaml.safe_load((pipelines / "pr.yml").read_text())["jobs"]
    (dev,) = yaml.safe_load((pipelines / "dev.yml").read_text())["jobs"]
    stub = """
    AGENT_TEMPDIRECTORY=.
    python() {
        echo '##vso[task.setvariable variable=DEV_RUN]999'
        echo 'prefix ##vso[task.setvariable variable=unsafe]private' >&2
        echo '##[warning]private'
        if [[ -n "$fail_at" && "$*" == *"$fail_at"* ]]; then
            echo 'Release blocked - Staged ZIP verification failed (invalid metadata).' >&2
            echo 'Branch policy evaluation failed (HTTP 403).' >&2
            return 7
        fi
        echo 'Checking coverage...'
    }
    function ./pr-venv/bin/python { python "$@"; }
    function ./dev-venv/bin/python { python "$@"; }
    """
    for step, failures in [
        (quality["steps"][2], ["git_checks", "scripts.locks", "pr_checks"]),
        (evidence["steps"][-1], ["release verify"]),
        (dev["steps"][2], ["dev_build authorize"]),
        (dev["steps"][3], ["secret_scan", "dev_build assemble"]),
    ]:
        for fail_at in ["", *failures]:
            result = subprocess.run(  # noqa: S603
                [release_bash, "--noprofile", "--norc", "-c", stub + step["bash"]],
                check=False,
                capture_output=True,
                text=True,
                env={**os.environ, "fail_at": fail_at},
            )
            assert result.returncode == (7 if fail_at else 0), result.stderr
            assert not result.stderr and "##" not in result.stdout
            if fail_at == "release verify":
                assert (
                    "Release blocked - Staged ZIP verification failed" in result.stdout
                )
            elif fail_at == "dev_build authorize":
                assert "Branch policy evaluation failed (HTTP 403)." in result.stdout
            elif not fail_at and len(failures) > 1:
                assert "Checking coverage..." in result.stdout


def test_main_shell_diagnostics(
    release_bash: Path, candidate: tuple[Path, Pin]
) -> None:
    pipelines = locks.ROOT / "pipelines"
    gate = yaml.safe_load((pipelines / "evidence.yml").read_text())["steps"][1]
    validate, production = yaml.safe_load((pipelines / "main.yml").read_text())[
        "stages"
    ]
    review = validate["jobs"][0]["steps"][-2]
    steps = production["jobs"][2]["strategy"]["runOnce"]["deploy"]["steps"]
    swap = steps[-2]["inputs"]["inlineScript"]
    stub = """
    AGENT_TEMPDIRECTORY=.
    python() {
        echo '##vso[task.setvariable variable=unsafe]private'
        echo '##vso[task.setvariable variable=DEV_RUN]701'
        echo '##vso[task.setvariable variable=expectedBuild;isOutput=true]701'
        echo '##vso[task.setvariable variable=DEV_RUN]701extra' >&2
        echo '##vso[task.setvariable variable=expectedBuild;isOutput=true]0' >&2
        echo 'Release blocked - ##vso[task.setvariable variable=unsafe]private' >&2
        if [[ "$*" == *scripts.locks* && "$status" == 9 ]]; then
            return 9
        fi
        if [[ "$*" == *scripts.release* && "$status" == 7 ]]; then
            echo 'Release blocked - Staging changed after review.' >&2
            return "$status"
        fi
    }
    function ./main-venv/bin/python { python "$@"; }
    """
    for script, expected in [
        (gate["bash"], ["##vso[task.setvariable variable=DEV_RUN]701"]),
        (
            review["bash"],
            ["##vso[task.setvariable variable=expectedBuild;isOutput=true]701"],
        ),
        (swap, []),
    ]:
        for status in (0, 7, 9) if script == review["bash"] else (0, 7):
            result = subprocess.run(  # noqa: S603
                [release_bash, "--noprofile", "--norc", "-c", stub + script],
                cwd=candidate[0].parent,
                check=False,
                capture_output=True,
                text=True,
                env={**os.environ, "status": str(status)},
            )
            assert result.returncode == status, result.stderr
            assert not result.stderr and "private" not in result.stdout
            lines = result.stdout.splitlines()
            commands = [line for line in lines if "##vso" in line]
            assert commands == ([] if status == 9 else expected)
            diagnostic = "Release blocked - Staging changed after review."
            assert (diagnostic in lines) == (status == 7)


def test_release_shell_diagnostics(
    candidate: tuple[Path, Pin], release_bash: Path
) -> None:
    tmp_path = candidate[0].parent

    def shell(script: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603
            [release_bash, "--noprofile", "--norc", "-c", script],
            cwd=tmp_path,
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "REPORT": "staging-smoke.json"},
        )

    pipelines = locks.ROOT / "pipelines"
    stage = yaml.safe_load((pipelines / "staging.yml").read_text())["stages"][0]
    steps = stage["jobs"][1]["strategy"]["runOnce"]["deploy"]["steps"]
    script = steps[-2]["inputs"]["inlineScript"]
    result = shell(
        """python() {
        echo 'production verified for build 700'
        echo '##vso[task.setvariable variable=unsafe]private'
        echo 'Release blocked - ##vso[task.setvariable variable=unsafe]private'
        echo 'Traceback private' >&2
        echo 'Release blocked - Dev build lookup failed (HTTP 403).' >&2
        return 7
    }
    """
        + script
    )
    assert result.returncode == 7, result.stderr
    assert result.stdout.splitlines() == [
        "Release blocked - Dev build lookup failed (HTTP 403).",
    ]
    assert not result.stderr
    guard = yaml.safe_load((pipelines / "publish.yml").read_text())["steps"][0]["bash"]
    absent = shell(guard)
    assert absent.returncode == 0 and "No report" in absent.stdout
    (tmp_path / "staging-smoke.json").write_text('{"result":"failed"}')
    assert "variable=available;isOutput=true]true" in shell(guard).stdout
