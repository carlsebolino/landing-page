"""Check a redacted 9C configuration review offline. Never authorize a release."""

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
    approvers: str,
    reservation_seconds: int,
) -> None:
    if not isinstance(record, dict) or record.keys() != {
        "production",
        "thread-production",
    }:
        raise ValueError("Require the environment and service connection")
    if min(definition, environment, reservation_seconds) <= 0:
        raise ValueError("Invalid protected settings")
    for resource, settings in record.items():
        if not isinstance(settings, dict):
            raise TypeError("Expected a resource review")
        minutes = settings.get("timeoutMinutes")
        if type(minutes) is not int or not 0 < minutes * 60 < reservation_seconds:
            raise ValueError("Check approval timeout")
        expected: dict[str, object] = {
            "allowedPipelines": [definition],
            "openAccess": False,
            "branch": "refs/heads/main",
            "requireProtected": True,
            "allowUnknownProtection": False,
            "approverGroup": guid(approvers),
            "selfApproval": False,
            "timeoutMinutes": minutes,
        }
        if resource == "production":
            expected.update(environmentId=environment, exclusiveLock=True)
        # JSON comparison also distinguishes true from 1 in nested lists.
        if json.dumps(settings, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError("Check protected resource settings")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--definition", required=True, type=int)
    parser.add_argument("--environment", required=True, type=int)
    parser.add_argument("--approvers", required=True)
    parser.add_argument("--reservation-seconds", required=True, type=int)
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
            approvers=args.approvers,
            reservation_seconds=args.reservation_seconds,
        )
    except (OSError, ValueError, TypeError, RecursionError):
        parser.error("Invalid 9C record or protected settings. Review both resources.")
    print("Offline 9C profile matched. Verify Azure enforcement separately.")


if __name__ == "__main__":
    main()
