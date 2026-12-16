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


def check_reviewers(rules: list[Settings], reviewer: str, maintainer: str) -> bool:
    """Require the project group on all paths and a separate maintainer on controls."""
    if reviewer == maintainer:
        return False
    group_required = False
    protected: set[str] = set()
    for rule in rules:
        all_paths = unrestricted(rule)
        if (
            not matches(rule, creatorVoteCounts=all_paths)
            or rule.get("addedFilesOnly", False) is not False
        ):
            return False
        if "minimumApproverCount" in rule and not matches(rule, minimumApproverCount=1):
            return False
        if all_paths:
            if rule.get("requiredReviewerIds") != [reviewer]:
                return False
            group_required = True
        else:
            paths = rule.get("filenamePatterns")
            if rule.get("requiredReviewerIds") != [maintainer] or not isinstance(
                paths, list
            ):
                return False
            # Only accept explicit positive filters. Review exclusions separately.
            if not all(isinstance(p, str) and p.startswith("/") for p in paths):
                return False
            protected.update(paths)
    return group_required and {"/pipelines/*", "/scripts/*"} <= protected


def check_builds(rules: list[Settings], expected: dict[str, int]) -> list[str]:
    issues = []
    for name, definition in expected.items():
        selected = [r for r in rules if matches(r, buildDefinitionId=definition)]
        if (
            len(selected) != 1
            or not unrestricted(selected[0])
            or not matches(
                selected[0],
                manualQueueOnly=False,
                queueOnSourceUpdateOnly=False,
                validDuration=0,
            )
        ):
            issues.append(f"Check automatic, immediate, all-path build: {name}")
    return issues


def findings(
    rows: object,
    repository: str,
    branch: str,
    reviewer: str,
    builds: dict[str, int],
    maintainer: str,
) -> list[str]:
    policies = required_settings(rows, repository, branch)
    issues = check_builds(policies.get(BUILD, []), builds)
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
    if not check_reviewers(policies.get(REVIEWER, []), reviewer, maintainer):
        issues.append(
            "Check ttk_contributor, named maintainer, protected paths and self-approval"
        )
    if not any(unrestricted(r) for r in policies.get(COMMENTS, [])):
        issues.append("Require comment resolution on all paths")
    merges = policies.get(MERGE, [])
    if branch == "main" and (
        len(merges) != 1
        or not unrestricted(merges[0])
        or not matches(
            merges[0],
            allowNoFastForward=True,
            allowSquash=False,
            allowRebase=False,
            allowRebaseMerge=False,
        )
    ):
        issues.append("Allow only basic no-fast-forward merges to main")
    if branch == "dev" and any(not matches(r, allowSquash=True) for r in merges):
        issues.append("Check that dev permits squash merges")
    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branch", choices=("dev", "main"))
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--repository", required=True, type=guid)
    parser.add_argument(
        "--reviewer", required=True, type=guid, help="ttk_contributor GUID"
    )
    parser.add_argument(
        "--maintainer", required=True, type=guid, help="Named control maintainer GUID"
    )
    parser.add_argument("--shared", required=True, type=int)
    parser.add_argument("--guard", required=True, type=int)
    parser.add_argument("--source", type=int, help="5A definition ID for main only")
    parser.add_argument("--staging", type=int, help="8E definition ID for main rollout")
    args = parser.parse_args()
    if (args.branch == "main") != (args.source is not None):
        parser.error("Supply --source for main only")
    builds = {"shared checks": args.shared, "validation guard": args.guard}
    if args.source is not None:
        builds["source check"] = args.source
    if args.staging is not None:
        if args.branch != "main":
            parser.error("The staging gate applies only to main")
        builds["staging gate"] = args.staging
    elif args.branch == "main":
        print("Phase 6 scope only. Supply --staging to check the 8E build policy.")
    if min(builds.values()) < 1 or len(set(builds.values())) != len(builds):
        parser.error("Use distinct positive build definition IDs")
    try:
        rows = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
        issues = findings(
            rows, args.repository, args.branch, args.reviewer, builds, args.maintainer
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
