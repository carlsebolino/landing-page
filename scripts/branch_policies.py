"""Review one branch's az repos policy list JSON offline. Never contact Azure."""

import argparse
import json
from pathlib import Path
from typing import Any
from uuid import UUID

# Azure DevOps policy type IDs are independent of localized display names.
REVIEWS = "fa4e907d-c16b-4a4c-9dfa-4906e5d171dd"
REVIEWER = "fd2167ab-b0be-447a-8ec8-39368250530e"
COMMENTS = "c6a1889d-b943-4856-b76f-9e46bb6b0df2"
BUILD = "0609b952-1397-4640-95ec-e00a01b2c241"
MERGE = "fa4e907d-c16b-4a4c-9dfa-4916e5d171ab"

type Settings = dict[str, Any]


def guid(value: str) -> str:
    parsed = UUID(value)
    if not parsed.int:
        raise ValueError("Empty GUID")
    return str(parsed)


def exact_scope(scope: object, repository: str, branch: str) -> bool:
    return (
        isinstance(scope, list)
        and len(scope) == 1
        and isinstance(scope[0], dict)
        and str(scope[0].get("repositoryId")).lower() == repository
        and scope[0].get("refName") == f"refs/heads/{branch}"
        and str(scope[0].get("matchKind")).lower() == "exact"
    )


def required_settings(
    rows: object, repository: str, branch: str
) -> dict[str, list[Settings]]:
    if not isinstance(rows, list):
        raise TypeError("Expected a JSON array")
    policies: dict[str, list[Settings]] = {}
    seen: set[int] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("Invalid policy")
        key = row.get("id")
        if type(key) is not int or key <= 0 or key in seen:
            raise ValueError("Missing or duplicate policy ID")
        seen.add(key)
        if row.get("isDeleted", False) is not False:
            continue
        if row["isEnabled"] is not True or row["isBlocking"] is not True:
            continue
        kind = guid(row["type"]["id"])
        settings = row["settings"]
        if not exact_scope(settings["scope"], repository, branch):
            raise ValueError("Review shared, missing or unexpected scope")
        policies.setdefault(kind, []).append(settings)
    return policies


def matches(settings: Settings, **expected: object) -> bool:
    return all(
        type(settings.get(key)) is type(value) and settings[key] == value
        for key, value in expected.items()
    )


def unrestricted(settings: Settings) -> bool:
    return (
        settings.get("filenamePatterns") in (None, [])
        and settings.get("addedFilesOnly", False) is False
    )


def maintainer_rule(rule: Settings, maintainer: str) -> bool:
    return (
        unrestricted(rule)
        and matches(rule, creatorVoteCounts=True)
        and (
            "minimumApproverCount" not in rule or matches(rule, minimumApproverCount=1)
        )
        and rule.get("requiredReviewerIds") == [maintainer]
    )


def findings(
    rows: object, repository: str, branch: str, shared: int, maintainer: str
) -> list[str]:
    if branch not in ("dev", "main"):
        raise ValueError("Unsupported target")
    policies = required_settings(rows, repository, branch)
    issues = []
    builds = policies.get(BUILD, [])
    if (
        len(builds) != 1
        or not unrestricted(builds[0])
        or not matches(
            builds[0],
            buildDefinitionId=shared,
            manualQueueOnly=False,
            queueOnSourceUpdateOnly=False,
            validDuration=0,
        )
    ):
        issues.append(
            "Require one automatic all-path TTK PR checks build with immediate expiry"
        )
    votes = policies.get(REVIEWS, [])
    if (
        len(votes) != 1
        or not unrestricted(votes[0])
        or not matches(
            votes[0],
            minimumApproverCount=1,
            creatorVoteCounts=True,
            blockLastPusherVote=False,
            allowDownvotes=False,
            resetOnSourcePush=True,
            resetRejectionsOnSourcePush=False,
        )
    ):
        issues.append(
            "Check approval count, author and pusher votes, objections and vote reset"
        )
    reviewers = policies.get(REVIEWER, [])
    if len(reviewers) != 1 or not maintainer_rule(reviewers[0], maintainer):
        issues.append("Require TTK_Maintainers on all paths with author votes enabled")
    if not any(unrestricted(r) for r in policies.get(COMMENTS, [])):
        issues.append("Require comment resolution on all paths")
    merges = policies.get(MERGE, [])
    if (
        len(merges) != 1
        or not unrestricted(merges[0])
        or not matches(
            merges[0],
            allowNoFastForward=branch == "main",
            allowSquash=branch == "dev",
            allowRebase=False,
            allowRebaseMerge=False,
        )
    ):
        issues.append(f"Check the permitted merge strategy for {branch}")
    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branch", choices=("dev", "main"))
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--repository", required=True, type=guid)
    parser.add_argument(
        "--maintainer", required=True, type=guid, help="TTK_Maintainers group GUID"
    )
    parser.add_argument(
        "--shared", required=True, type=int, help="TTK PR checks definition ID"
    )
    args = parser.parse_args()
    if args.shared < 1:
        parser.error("Use a positive build definition ID")
    try:
        rows = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
        issues = findings(
            rows, args.repository, args.branch, args.shared, args.maintainer
        )
    except (OSError, ValueError, TypeError, AttributeError, KeyError, RecursionError):
        parser.error(
            "Check the JSON export, policy IDs and exact repository/ref scopes"
        )
    if issues:
        raise SystemExit("\n".join(issues))
    print(f"{args.branch} snapshot matches the checked policy fields.")
    print("Confirm group membership, effective access and live PR behavior separately.")


if __name__ == "__main__":
    main()
