"""Check a redacted Phase 8A review record offline. No Azure access."""

import argparse
import json
import re
from pathlib import Path
from uuid import UUID

type Section = dict[str, object]


def unique_fields(pairs: list[tuple[str, object]]) -> Section:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate field")
    return fields


def hostname(value: str) -> str:
    labels = value.lower().split(".")
    if (
        len(value) > 253
        or len(labels) < 2
        or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in labels
        )
    ):
        raise ValueError("Invalid host")
    return value.lower()


def expected_sections(staging: str, production: str) -> dict[str, Section]:
    # This profile applies to the current Flask ZIP, with no data stores or jobs.
    slot: Section = {
        "runtime": "PYTHON|3.12",
        "httpsOnly": True,
        "autoSwapSlotName": None,
        "SCM_DO_BUILD_DURING_DEPLOYMENT": "false",
        "WEBSITE_RUN_FROM_PACKAGE": None,
        "WEBJOBS_STOPPED": "1",
        "WEBJOBS_DISABLE_SCHEDULE": "1",
        "jobFlagsSlotSpecific": True,
        "connectionStrings": [],
        "dataAndJobGrants": [],
    }
    connection: Section = {"auth": "workload-identity-federation"}
    denials: Section = {
        "dataWrite": "denied",
        "jobStart": "denied",
        "sentinelsUnchanged": True,
    }
    return {
        "staging": slot | {"host": staging, "trafficPercent": 0},
        "production": slot | {"host": production},
        "thread-staging": connection
        | {"pipelines": ["staging"], "grants": ["staging.deploy", "staging.logs"]},
        "InsightsEngineServiceConnection": connection
        | {"pipelines": ["promotion"], "grants": ["pair.swap"]},
        "stagingProbe": denials,
        "warmupProbe": denials,
    }


def check(record: object, staging: str, production: str) -> list[str]:
    staging, production = hostname(staging), hostname(production)
    expected = expected_sections(staging, production)
    if (
        staging == production
        or not isinstance(record, dict)
        or record.keys() != expected.keys()
    ):
        raise ValueError("Check hosts and review sections")
    principals: set[UUID] = set()
    issues = []
    for name, fields in expected.items():
        section = record[name]
        if not isinstance(section, dict):
            raise TypeError("Invalid section")
        if name in {
            "staging",
            "production",
            "thread-staging",
            "InsightsEngineServiceConnection",
        }:
            identity = section.get("principalId")
            if not isinstance(identity, str):
                raise ValueError("Missing principal")
            principal = UUID(identity)
            if not principal.int or principal in principals:
                issues.append(f"{name}: require a distinct nonzero principal")
            principals.add(principal)
            fields["principalId"] = identity
        if section.keys() != fields.keys():
            issues.append(f"{name}: missing or unexpected fields")
        for key, value in fields.items():
            actual = section.get(key)
            if type(actual) is not type(value) or actual != value:
                issues.append(f"{name}: check {key}")
    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--staging-host", required=True)
    parser.add_argument("--production-host", required=True)
    args = parser.parse_args()
    try:
        record = json.loads(
            args.snapshot.read_text(encoding="utf-8-sig"),
            object_pairs_hook=unique_fields,
        )
        issues = check(record, args.staging_host, args.production_host)
    except (OSError, ValueError, TypeError, RecursionError):
        parser.error("Check JSON structure, distinct DNS hosts and principal IDs")
    if issues:
        raise SystemExit("\n".join(issues))
    print(
        "8A record matches the offline profile. Azure isolation requires independent verification."
    )


if __name__ == "__main__":
    main()
