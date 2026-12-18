"""Check the runbook's offline approval example and controlled drift."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from scripts import production_checks
from scripts.check import ROOT

GUID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
TEXT = (ROOT / "docs/operations/release-runbook.md").read_text(encoding="utf-8")
EXAMPLE = (
    TEXT.split("#### Configure swap approval (9C)")[1]
    .split("```json\n")[1]
    .split("```")[0]
)


def test_review_cli() -> None:
    with tempfile.TemporaryDirectory() as directory:
        check_cli(Path(directory) / "review.json")


def check_cli(path: Path) -> None:
    for content, expected in [
        (EXAMPLE, 0),
        (EXAMPLE.replace(GUID, "private"), 2),
        (
            EXAMPLE.replace(
                '"selfApproval": true', '"selfApproval": false, "selfApproval": true'
            ),
            2,
        ),
    ]:
        path.write_text(content)
        result = subprocess.run(  # noqa: S603
            [
                sys.executable,
                "-m",
                "scripts.production_checks",
                str(path),
                "--definition",
                "8",
                "--environment",
                "5",
                "--staging-definition",
                "9",
                "--staging-environment",
                "6",
                "--approvers",
                GUID,
                "--evidence-ttl-seconds",
                "3600",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == expected
        assert "private" not in result.stdout + result.stderr
        if not expected:
            assert "Offline" in result.stdout


def review(record: object) -> None:
    production_checks.check(
        record,
        definition=8,
        environment=5,
        staging_definition=9,
        staging_environment=6,
        approvers=GUID,
        evidence_ttl_seconds=3600,
    )


@pytest.mark.parametrize(
    "resource",
    ["ttk-production", "InsightsEngineAzureServiceConnection", "ttk-staging"],
)
@pytest.mark.parametrize(
    "key,value",
    [
        ("allowedPipelines", [8, 9, 10]),
        ("openAccess", True),
        ("branch", "refs/heads/feature"),
        ("requireProtected", False),
        ("allowUnknownProtection", True),
        ("approverGroup", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
        ("selfApproval", False),
        ("timeoutMinutes", 60),
        ("timeoutMinutes", 0),
        ("timeoutMinutes", True),
        ("exclusiveLock", False),
        ("environmentId", 7),
    ],
)
def test_reject_unsafe_permissions(resource: str, key: str, value: object) -> None:
    record = json.loads(EXAMPLE)
    record[resource][key] = value
    with pytest.raises(ValueError):
        review(record)


@pytest.mark.parametrize(
    "field,value",
    [
        ("queueDefinitions", [8, 9]),
        ("queueDefinitions", []),
        ("canModifyPipelines", True),
        ("canOverrideInputs", True),
        ("canManageOrBypassChecks", True),
        ("canViewRuns", False),
        ("groupId", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
    ],
)
def test_member_access(field: str, value: object) -> None:
    record = json.loads(EXAMPLE)
    record["ttk_contributor"][field] = value
    with pytest.raises(ValueError):
        review(record)


@pytest.mark.parametrize("legacy", ["staging", "production"])
def test_reject_shared_environment_names(legacy: str) -> None:
    record = json.loads(EXAMPLE)
    record[legacy] = record.pop(f"ttk-{legacy}")
    with pytest.raises(ValueError):
        review(record)


def test_staging_requires_separate_protected_resource() -> None:
    for drift in [
        {"allowedPipelines": [8]},
        {"environmentId": 5},
        {"branch": "refs/heads/main"},
    ]:
        record = json.loads(EXAMPLE)
        record["ttk-staging"].update(drift)
        with pytest.raises(ValueError):
            review(record)
    del record["ttk-staging"]
    with pytest.raises(ValueError):
        review(record)


@pytest.mark.parametrize(
    "drift", [{"exclusiveLock": False}, {"openAccess": True}, {"allowedPipelines": [8]}]
)
def test_shared_slot_lock(drift: dict[str, object]) -> None:
    record = json.loads(EXAMPLE)
    record["thread-slots"].update(drift)
    with pytest.raises(ValueError):
        review(record)
