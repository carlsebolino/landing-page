"""Validate pipeline wiring, failure propagation and restricted reporting."""

import tempfile
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml  # type: ignore[import-untyped]

from scripts import pr_checks
from scripts.check import ALL_CHECKS, ROOT


@pytest.fixture
def output() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as directory:
        yield Path(directory) / "reports"


def test_pr_pipeline() -> None:
    pipeline = yaml.safe_load((ROOT / "pipelines/pr.yml").read_text(encoding="utf-8"))
    assert pipeline["trigger"] == pipeline["pr"] == "none"
    assert pipeline["variables"] == [{"group": "TTK-Shared"}]
    quality, gate = pipeline["jobs"]
    assert "SYSTEM_ACCESSTOKEN" not in str(quality)
    assert "refs/heads/main" in gate["condition"]
    assert {"template": "evidence.yml"} in gate["steps"]
    assert "scripts.release verify" in gate["steps"][-1]["bash"]
    assert "azureSubscription" not in str(pipeline)
    checkout, python, checks, tests, summary = quality["steps"]
    assert checkout["checkout"] == "self" and checkout["fetchDepth"] == 0
    assert checkout["clean"] and not checkout["persistCredentials"]
    assert python["inputs"]["versionSpec"] == "3.12"
    for step in (checks, gate["steps"][-1]):
        assert step["target"] == {"commands": "restricted"}
        assert not step.get("continueOnError")
    script = checks["bash"]
    commands = [
        "set -euo pipefail",
        "python -B -m scripts.git_checks",
        "python -m venv",
        "-m scripts.locks install dev",
        "-m scripts.secret_scan install",
        "-m scripts.pr_checks",
    ]
    offsets = [script.index(command) for command in commands]
    assert offsets == sorted(offsets)
    assert tests["condition"] == summary["condition"] == "succeededOrFailed()"
    assert tests["task"] == "PublishTestResults@2"
    assert not tests["inputs"]["publishRunAttachments"]
    assert tests["inputs"]["failTaskOnMissingResultsFile"]
    assert "task.uploadsummary" in summary["bash"]


@pytest.mark.parametrize("failure", ["", "format", "secrets", "audit", "coverage"])
def test_reports_survive_failure(output: Path, failure: str) -> None:
    def execute(name: str, raw: Path) -> int:
        if name == "coverage":
            detail = (
                '<failure message="private">private</failure>'
                if name == failure
                else ""
            )
            (raw / "tests.xml").write_text(
                '<testsuite><testcase name="test_route[private]">'
                f"{detail}<system-out>private</system-out></testcase></testsuite>",
                encoding="utf-8",
            )
            (raw / "coverage.xml").write_text(
                '<coverage lines-covered="24" lines-valid="25" branches-covered="3" '
                'branches-valid="4"><source>private</source></coverage>',
                encoding="utf-8",
            )
        return 7 if failure == name else 0

    with patch.object(pr_checks, "execute", side_effect=execute) as runner:
        assert pr_checks.run(output) == int(bool(failure))
        assert [call.args[0] for call in runner.call_args_list] == list(ALL_CHECKS)
    summary = (output / "summary.md").read_text(encoding="utf-8")
    junit = (output / "tests.xml").read_text(encoding="utf-8")
    assert "private" not in summary + junit
    assert "93.10%" in summary and "test_route" in junit
    assert ("<failure" in junit) == (failure == "coverage")
    if failure:
        assert f"| {failure} | Failed |" in summary


@pytest.mark.parametrize("data", ["", "<broken", "<!DOCTYPE testsuite><testsuite/>"])
def test_missing_or_unsafe_reports_block(output: Path, data: str) -> None:
    def execute(name: str, raw: Path) -> int:
        if name == "coverage" and data:
            (raw / "tests.xml").write_text(data, encoding="utf-8")
        return 0

    with patch.object(pr_checks, "execute", side_effect=execute):
        assert pr_checks.run(output) == 1
    assert not (output / "tests.xml").exists()
    summary = (output / "summary.md").read_text(encoding="utf-8")
    assert "Test report unavailable" in summary
    assert "Coverage report unavailable" in summary
