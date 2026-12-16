"""Check the active dev to main PR against Azure Repos metadata."""

import json
import os
import re
from collections.abc import Mapping
from http.client import HTTPException, HTTPSConnection
from uuid import UUID

SOURCE = "refs/heads/dev"
TARGET = "refs/heads/main"


class LookupStatusError(HTTPException):
    """Preserve only the numeric status, never response text or headers."""

    def __init__(self, status: int) -> None:
        super().__init__("Azure lookup failed")
        self.status = status


def identifier(value: str) -> str:
    parsed = UUID(value)
    if not parsed.int or str(parsed) != value.lower():
        raise ValueError("Invalid identifier")
    return str(parsed)


def lookup(path: str, token: str) -> object:
    # Never follow redirects or send the job token to a PR-supplied URL.
    connection = HTTPSConnection("dev.azure.com", timeout=10)
    try:
        connection.request(
            "GET",
            path,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise LookupStatusError(response.status)
        return json.loads(response.read())
    finally:
        connection.close()


def validate(env: Mapping[str, str]) -> None:
    organization = env["VALIDATOR_ORGANIZATION"]
    project = identifier(env["VALIDATOR_PROJECT_ID"])
    repository = identifier(env["VALIDATOR_REPOSITORY_ID"])
    token = env["SYSTEM_ACCESSTOKEN"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", organization) or not token.strip():
        raise SystemExit("Invalid validator configuration.")

    pr_id = env["SYSTEM_PULLREQUEST_PULLREQUESTID"]
    commit = env["SYSTEM_PULLREQUEST_SOURCECOMMITID"]
    source_uri = env["SYSTEM_PULLREQUEST_SOURCEREPOSITORYURI"]
    if not (
        env["BUILD_REASON"] == "PullRequest"
        and identifier(env["BUILD_REPOSITORY_ID"]) == repository
        and env["SYSTEM_PULLREQUEST_ISFORK"].lower() == "false"
        and env["SYSTEM_PULLREQUEST_SOURCEBRANCH"] == SOURCE
        and env["SYSTEM_PULLREQUEST_TARGETBRANCH"] == TARGET
        and source_uri.startswith("https://")
        and re.fullmatch(r"[1-9][0-9]*", pr_id)
        and re.fullmatch(r"[0-9a-f]{40}", commit)
        and commit != "0" * 40
    ):
        raise SystemExit("Unauthorized or incomplete PR build context.")

    pr = lookup(
        f"/{organization}/{project}/_apis/git/repositories/{repository}"
        f"/pullrequests/{pr_id}?api-version=7.1",
        token,
    )
    # Azure's repository field identifies the target. Require independent
    # source evidence from the policy run as well as checking forkSource.
    if not (
        isinstance(pr, dict)
        and type(pr.get("pullRequestId")) is int
        and pr["pullRequestId"] == int(pr_id)
        and pr.get("status") == "active"
        and pr.get("sourceRefName") == SOURCE
        and pr.get("targetRefName") == TARGET
        and "forkSource" not in pr
        and isinstance(pr.get("repository"), dict)
        and pr["repository"].get("id") == repository
        and pr["repository"].get("remoteUrl") == source_uri
        and isinstance(pr.get("lastMergeSourceCommit"), dict)
        and pr["lastMergeSourceCommit"].get("commitId") == commit
    ):
        raise SystemExit("PR metadata does not confirm this dev to main promotion.")


def main() -> None:
    try:
        validate(os.environ)
    except (KeyError, ValueError, OSError, HTTPException, RecursionError):
        # Do not echo credentials, PR content, server responses or exception text.
        raise SystemExit("Missing or invalid metadata, or PR lookup failed.") from None
    print("Verified same-repository dev to main PR source.")


if __name__ == "__main__":
    main()
