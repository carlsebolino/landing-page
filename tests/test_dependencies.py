"""Controlled failures for the dependency, vulnerability and secret checks."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest

from scripts import artifact, audit, locks, secret_scan


@pytest.fixture
def directory() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as folder:
        yield Path(folder)


@pytest.mark.parametrize(
    "change", ["requirements.txt", "requirements-dev.txt", "locks/windows-dev.txt"]
)
def test_rejects_stale_lock(
    directory: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    for filename in locks.INPUTS.values():
        shutil.copy(locks.ROOT / filename, directory)
    shutil.copytree(locks.ROOT / "locks", directory / "locks")
    monkeypatch.setattr(locks, "ROOT", directory)
    with (directory / change).open("a", encoding="utf-8") as file:
        file.write("# changed\n")
    with pytest.raises(SystemExit, match="Stale"):
        locks.pins("windows", "dev")


def test_pip_check_blocks_conflict(directory: Path) -> None:
    # Expose inconsistent test metadata only to this subprocess.
    info = directory / "phase3fixture-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: phase3fixture\nVersion: 1.0\nRequires-Dist: flask==0.0.0\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, "scripts/check.py", "dependencies"],
        cwd=locks.ROOT,
        env=dict(os.environ, PYTHONPATH=str(directory)),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "phase3fixture" in result.stdout.lower()


def test_known_finding_blocks_audit() -> None:
    report = {
        "dependencies": [
            {"name": "example", "version": "1", "vulns": [{"id": "TEST-001"}]}
        ]
    }
    result = subprocess.CompletedProcess(["pip-audit"], 1, json.dumps(report))
    with (
        patch.object(audit, "pins", return_value={"example": "1"}),
        patch.object(subprocess, "run", return_value=result),
        pytest.raises(SystemExit) as error,
    ):
        audit.audit()
    assert error.value.code == 1


@pytest.mark.parametrize("response", ["", "{}", '{"dependencies":[]}'])
def test_unavailable_or_partial_scan_blocks(response: str) -> None:
    with (
        patch.object(
            subprocess, "run", return_value=subprocess.CompletedProcess([], 0, response)
        ),
        pytest.raises(SystemExit),
    ):
        audit.audit()


def test_exception_is_scoped_and_expires(directory: Path) -> None:
    record = {
        "package": "example",
        "version": "1",
        "id": "TEST-001",
        "owner": "developer",
        "approver": "reviewer",
        "reason": "Temporary workaround",
        "expires": "2030-02-01",
    }
    path = directory / "exceptions.json"
    path.write_text(json.dumps([record]), encoding="utf-8")
    assert audit.exceptions(path, date(2030, 1, 31)) == {("example", "1", "TEST-001")}
    with pytest.raises(ValueError, match="Expired"):
        audit.exceptions(path, date(2030, 2, 1))
    record["owner"] = record["approver"]
    path.write_text(json.dumps([record]), encoding="utf-8")
    with pytest.raises(ValueError, match="independent"):
        audit.exceptions(path, date(2030, 1, 31))


def test_synthetic_secret_blocks_without_disclosure(directory: Path) -> None:
    marker = "gh" + "p_" + hashlib.sha256(b"artificial pytest fixture").hexdigest()[:36]
    sample = directory / "sample.txt"
    sample.write_text("token = " + marker + "\n", encoding="utf-8")
    package = directory / "fixture.zip"
    with ZipFile(package, "w") as archive:
        archive.write(sample, "sample.txt")
    for path in (sample, package):
        # Only the isolated sample and ZIP paths above are passed to the scanner.
        result = subprocess.run(  # noqa: S603
            [sys.executable, "-m", "scripts.secret_scan", "artifact", str(path)],
            cwd=locks.ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 1
        assert "blocked" in result.stderr
        assert marker not in result.stdout + result.stderr


def test_missing_secret_scanner_blocks(directory: Path) -> None:
    with (
        patch.object(secret_scan, "binary", return_value=directory / "unavailable"),
        pytest.raises(SystemExit, match="Missing"),
    ):
        secret_scan.scan("dir", directory)


def test_sbom_matches_packaged_runtime(directory: Path) -> None:
    packages = locks.pins("linux", "runtime")
    package = directory / "sample.zip"
    output = directory / "sample.cdx.json"
    with ZipFile(package, "w") as archive:
        for name, version in packages.items():
            archive.writestr(
                f"{name}-{version}.dist-info/METADATA",
                f"Name: {name}\nVersion: {version}\n",
            )
    artifact.inspect_zip(package, "build-1", output)
    bom = json.loads(output.read_text(encoding="utf-8"))
    assert bom["metadata"]["component"]["version"] == "build-1"
    assert (
        bom["metadata"]["component"]["hashes"][0]["content"]
        == hashlib.sha256(package.read_bytes()).hexdigest()
    )
    assert {c["name"]: c["version"] for c in bom["components"]} == packages
    with ZipFile(package, "a") as archive:
        archive.writestr(
            "unexpected-1.dist-info/METADATA", "Name: unexpected\nVersion: 1\n"
        )
    with pytest.raises(SystemExit, match="differs"):
        artifact.inventory(package)
