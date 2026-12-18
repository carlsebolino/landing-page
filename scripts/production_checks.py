"""Check a redacted staging and swap access review offline. Never authorize a release."""

import argparse
import json
from pathlib import Path

from scripts.branch_policies import guid
from scripts.slot_preparation import unique_fields


def check(
    record: object,
    *,
    definition: int,
    environment: int,
    staging_definition: int,
    staging_environment: int,
    approvers: str,
    evidence_ttl_seconds: int,
) -> None:
    if not isinstance(record, dict) or record.keys() != {
        "thread-slots",
        "ttk_contributor",
        "ttk-staging",
        "ttk-production",
        "InsightsEngineAzureServiceConnection",
    }:
        raise ValueError("Require the member review and all three approval checks")
    if (
        min(
            definition,
            environment,
            staging_definition,
            staging_environment,
            evidence_ttl_seconds,
        )
        <= 0
        or definition == staging_definition
        or environment == staging_environment
    ):
        raise ValueError("Invalid protected settings")
    require_match(
        record["thread-slots"],
        {
            "allowedPipelines": sorted([definition, staging_definition]),
            "openAccess": False,
            "exclusiveLock": True,
        },
    )
    group = guid(approvers)
    require_match(
        record["ttk_contributor"],
        {
            "groupId": group,
            "canViewRuns": True,
            "queueDefinitions": [staging_definition],
            "canModifyPipelines": False,
            "canOverrideInputs": False,
            "canManageOrBypassChecks": False,
        },
    )
    for resource in (
        "ttk-staging",
        "ttk-production",
        "InsightsEngineAzureServiceConnection",
    ):
        settings = record[resource]
        staging = resource == "ttk-staging"
        if not isinstance(settings, dict):
            raise TypeError("Expected a resource review")
        minutes = settings.get("timeoutMinutes")
        if type(minutes) is not int or not 0 < minutes * 60 < evidence_ttl_seconds:
            raise ValueError("Check approval timeout")
        expected: dict[str, object] = {
            "allowedPipelines": [staging_definition if staging else definition],
            "openAccess": False,
            "branch": "refs/heads/dev" if staging else "refs/heads/main",
            "requireProtected": True,
            "allowUnknownProtection": False,
            "approverGroup": group,
            "selfApproval": True,
            "timeoutMinutes": minutes,
        }
        if staging:
            expected["environmentId"] = staging_environment
        elif resource == "ttk-production":
            expected.update(environmentId=environment, exclusiveLock=True)
        else:
            expected["allowedPipelines"] = sorted([definition, staging_definition])
            del expected["branch"]
            expected["branches"] = ["refs/heads/dev", "refs/heads/main"]
        require_match(settings, expected)


def require_match(actual: object, expected: dict[str, object]) -> None:
    # JSON comparison also distinguishes true from 1 in nested lists.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("Check effective permissions and protected resource settings")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--definition", required=True, type=int)
    parser.add_argument("--environment", required=True, type=int)
    parser.add_argument("--staging-definition", required=True, type=int)
    parser.add_argument("--staging-environment", required=True, type=int)
    parser.add_argument("--approvers", required=True, help="ttk_contributor GUID")
    parser.add_argument("--evidence-ttl-seconds", required=True, type=int)
    args = parser.parse_args()
    try:
        record = json.loads(
            args.snapshot.read_text(encoding="utf-8-sig"),
            object_pairs_hook=unique_fields,
        )
        check(
            record,
            definition=args.definition,
            environment=args.environment,
            staging_definition=args.staging_definition,
            staging_environment=args.staging_environment,
            approvers=args.approvers,
            evidence_ttl_seconds=args.evidence_ttl_seconds,
        )
    except (OSError, ValueError, TypeError, RecursionError):
        parser.error(
            "Invalid access review. Check ttk_contributor and the deployment resources."
        )
    print(
        "Offline staging and swap profile matched. Verify Azure enforcement separately."
    )


if __name__ == "__main__":
    main()
