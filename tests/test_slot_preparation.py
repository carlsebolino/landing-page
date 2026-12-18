"""Exercise the documented synthetic record without Azure or credentials."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import yaml  # type: ignore[import-untyped]

from scripts import slot_preparation as review

GUIDE = Path(__file__).resolve().parents[1] / "docs/operations/slot-preparation.md"
EXAMPLE = GUIDE.read_text(encoding="utf-8").split("```json\n")[1].split("```")[0]
STAGE = "stage.example.invalid"
LIVE = "live.example.invalid"


@pytest.mark.parametrize(
    ("section", "key", "unsafe"),
    [
        ("staging", "host", LIVE),
        ("production", "host", STAGE),
        ("staging", "trafficPercent", False),
        ("staging", "trafficPercent", 1),
        ("production", "httpsOnly", 1),
        ("staging", "runtime", "PYTHON|3.11"),
        ("staging", "autoSwapSlotName", "production"),
        ("production", "SCM_DO_BUILD_DURING_DEPLOYMENT", "true"),
        ("staging", "WEBSITE_RUN_FROM_PACKAGE", "1"),
        ("staging", "WEBJOBS_STOPPED", "0"),
        ("production", "WEBJOBS_DISABLE_SCHEDULE", "0"),
        ("staging", "jobFlagsSlotSpecific", False),
        ("staging", "connectionStrings", ["production"]),
        ("staging", "dataAndJobGrants", ["production.write"]),
        ("staging", "dataAndJobGrants", ["production.jobs.start"]),
        (
            "InsightsEngineAzureServiceConnection",
            "grants",
            ["staging.deploy", "staging.logs"],
        ),
        ("InsightsEngineAzureServiceConnection", "auth", "client-secret"),
        (
            "InsightsEngineAzureServiceConnection",
            "pipelines",
            ["staging", "promotion", "pr"],
        ),
        (
            "InsightsEngineAzureServiceConnection",
            "grants",
            ["staging.deploy", "staging.logs", "pair.swap", "production.deploy"],
        ),
        ("stagingProbe", "dataWrite", "allowed"),
        ("stagingProbe", "jobStart", "timeout"),
        ("warmupProbe", "jobStart", "allowed"),
        ("warmupProbe", "dataWrite", "unverified"),
        ("warmupProbe", "sentinelsUnchanged", False),
    ],
)
def test_drift(section: str, key: str, unsafe: object) -> None:
    record = json.loads(EXAMPLE)
    record[section][key] = unsafe
    assert review.check(record, STAGE, LIVE) == [f"{section}: check {key}"]


def test_require_complete_evidence_and_separate_principals() -> None:
    record = json.loads(EXAMPLE)
    for name, fields in record.items():
        for key in fields:
            missing = fields.copy()
            del missing[key]
            if key == "principalId":
                with pytest.raises(ValueError, match="principal"):
                    review.check(record | {name: missing}, STAGE, LIVE)
            else:
                assert review.check(record | {name: missing}, STAGE, LIVE)
    record["production"]["principalId"] = record["staging"]["principalId"]
    record["InsightsEngineAzureServiceConnection"]["principalId"] = record["staging"][
        "principalId"
    ]
    assert len(review.check(record, STAGE, LIVE)) == 2
    record["InsightsEngineAzureServiceConnection"]["principalId"] = "0" * 32
    assert len(review.check(record, STAGE, LIVE)) == 2
    del record["warmupProbe"]
    with pytest.raises(ValueError, match="sections"):
        review.check(record, STAGE, LIVE)


@pytest.mark.parametrize(
    "host", [LIVE.upper(), "https://stage.invalid", "bad..host", "stage.invalid/path"]
)
def test_reject_bad_host_pins(host: str) -> None:
    with pytest.raises(ValueError):
        review.check(json.loads(EXAMPLE), host, LIVE)


def test_service_connections_match_the_reviewed_deployment_jobs() -> None:
    pipelines = GUIDE.parents[2] / "pipelines"
    connection = "InsightsEngineAzureServiceConnection"
    for name in (
        "pr",
        "dev",
        "download",
        "evidence",
        "slot-lock",
        "publish",
        "verify-sites",
        "staging",
        "main",
    ):
        definition = yaml.safe_load(
            (pipelines / f"{name}.yml").read_text(encoding="utf-8")
        )
        source = json.dumps(definition)
        staging = name == "staging"
        production = name == "main"
        assert source.count(connection) == int(staging or production)
        assert source.count('"azureSubscription"') == int(staging or production)
        if staging or production:
            stage = definition["stages"][-1]
            (job,) = [item for item in stage["jobs"] if "deployment" in item]
            assert job["deployment"] == ("StageDev" if staging else "Promote")
            assert job["environment"] == (
                "ttk-staging" if staging else "ttk-production"
            )
            steps = job["strategy"]["runOnce"]["deploy"]["steps"]
            connections = [
                step["inputs"]["azureSubscription"]
                for step in steps
                if step.get("task") == "AzureCLI@2"
            ]
            assert connections == [connection]


def run_cli(content: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "review.json"
        path.write_text(content, encoding="utf-8-sig")
        return subprocess.run(  # noqa: S603
            [
                sys.executable,
                "-m",
                "scripts.slot_preparation",
                str(path),
                "--staging-host",
                STAGE,
                "--production-host",
                LIVE,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )


def test_cli() -> None:
    result = run_cli(EXAMPLE)
    assert result.returncode == 0 and "offline" in result.stdout

    record = json.loads(EXAMPLE)
    record["staging"]["connectionStrings"] = ["private-value"]
    record["staging"]["private-field"] = True
    drift = run_cli(json.dumps(record))
    assert drift.returncode == 1 and "connectionStrings" in drift.stderr
    assert "private" not in drift.stdout + drift.stderr

    for invalid in [
        '{"private":',
        EXAMPLE.replace(
            '"trafficPercent": 0', '"trafficPercent": 99, "trafficPercent": 0'
        ),
    ]:
        error = run_cli(invalid)
        assert error.returncode == 2
        assert "private" not in error.stdout + error.stderr
