"""Exercise the protected validator with synthetic Azure data and no network."""

import json
import os
from collections.abc import Iterator
from unittest.mock import MagicMock, patch

import pytest

from scripts import validate_main_pr

PROJECT = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
REPO = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
OTHER = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
URI = "https://dev.azure.com/example/project/_git/app"
ENV = {
    "VALIDATOR_ORGANIZATION": "example",
    "VALIDATOR_PROJECT_ID": PROJECT,
    "VALIDATOR_REPOSITORY_ID": REPO,
    "SYSTEM_ACCESSTOKEN": "synthetic",
    "BUILD_REASON": "PullRequest",
    "BUILD_REPOSITORY_ID": REPO,
    "SYSTEM_PULLREQUEST_ISFORK": "False",
    "SYSTEM_PULLREQUEST_PULLREQUESTID": "17",
    "SYSTEM_PULLREQUEST_SOURCEBRANCH": "refs/heads/dev",
    "SYSTEM_PULLREQUEST_TARGETBRANCH": "refs/heads/main",
    "SYSTEM_PULLREQUEST_SOURCEREPOSITORYURI": URI,
    "SYSTEM_PULLREQUEST_SOURCECOMMITID": "a" * 40,
}
PR: dict[str, object] = {
    "pullRequestId": 17,
    "status": "active",
    "repository": {"id": REPO, "remoteUrl": URI},
    "sourceRefName": "refs/heads/dev",
    "targetRefName": "refs/heads/main",
    "lastMergeSourceCommit": {"commitId": "a" * 40},
}


@pytest.fixture
def azure() -> Iterator[MagicMock]:
    with (
        patch.object(validate_main_pr, "HTTPSConnection") as connect,
        patch.dict(os.environ, ENV, clear=True),
    ):
        response = connect.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(PR).encode()
        yield connect


def test_same_repository_promotion(azure: MagicMock) -> None:
    validate_main_pr.main()
    azure.assert_called_once_with("dev.azure.com", timeout=10)
    azure.return_value.request.assert_called_once_with(
        "GET",
        f"/example/{PROJECT}/_apis/git/repositories/{REPO}/pullrequests/17?api-version=7.1",
        headers={"Authorization": "Bearer synthetic", "Accept": "application/json"},
    )
    azure.return_value.close.assert_called_once()


@pytest.mark.parametrize("key", ENV)
def test_missing_context_blocks_before_lookup(azure: MagicMock, key: str) -> None:
    del os.environ[key]
    with pytest.raises(SystemExit, match="metadata"):
        validate_main_pr.main()
    azure.assert_not_called()


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("BUILD_REASON", "Manual"),
        ("BUILD_REPOSITORY_ID", OTHER),
        ("VALIDATOR_REPOSITORY_ID", "app"),
        ("VALIDATOR_ORGANIZATION", "../other"),
        ("SYSTEM_ACCESSTOKEN", " "),
        ("SYSTEM_PULLREQUEST_ISFORK", "True"),
        ("SYSTEM_PULLREQUEST_ISFORK", ""),
        ("SYSTEM_PULLREQUEST_PULLREQUESTID", "17?other"),
        ("SYSTEM_PULLREQUEST_SOURCEBRANCH", "refs/heads/feature/dev"),
        ("SYSTEM_PULLREQUEST_SOURCEBRANCH", "refs/heads/hotfix/urgent"),
        ("SYSTEM_PULLREQUEST_TARGETBRANCH", "main"),
        ("SYSTEM_PULLREQUEST_SOURCECOMMITID", "0" * 40),
    ],
)
def test_reject_invalid_context(azure: MagicMock, key: str, value: str) -> None:
    os.environ[key] = value
    with pytest.raises(SystemExit):
        validate_main_pr.main()
    azure.assert_not_called()


@pytest.mark.parametrize(
    "change",
    [
        {"forkSource": {"name": "refs/heads/dev", "repository": {"id": OTHER}}},
        {"forkSource": {}},
        {"sourceRefName": "refs/heads/feature"},
        {"sourceRefName": "refs/heads/hotfix/urgent"},
        {"sourceRefName": "refs/heads/Dev"},
        {"targetRefName": "refs/heads/dev"},
        {"repository": {"id": OTHER, "remoteUrl": URI}},
        {"repository": {"id": REPO}},
        {"repository": {"remoteUrl": URI}},
        {"pullRequestId": 18},
        {"pullRequestId": 17.0},
        {"status": "abandoned"},
        {"lastMergeSourceCommit": {"commitId": "b" * 40}},
    ],
)
def test_reject_conflicting_lookup(azure: MagicMock, change: dict[str, object]) -> None:
    response = azure.return_value.getresponse.return_value
    response.read.return_value = json.dumps(PR | change).encode()
    with pytest.raises(SystemExit, match="does not confirm"):
        validate_main_pr.main()


def test_foreign_source_even_without_fork_marker(azure: MagicMock) -> None:
    os.environ["SYSTEM_PULLREQUEST_SOURCEREPOSITORYURI"] = URI + "-fork"
    with pytest.raises(SystemExit, match="does not confirm"):
        validate_main_pr.main()


@pytest.mark.parametrize("key", PR)
def test_missing_pr_metadata(azure: MagicMock, key: str) -> None:
    incomplete = PR.copy()
    del incomplete[key]
    response = azure.return_value.getresponse.return_value
    response.read.return_value = json.dumps(incomplete).encode()
    with pytest.raises(SystemExit, match="does not confirm"):
        validate_main_pr.main()


@pytest.mark.parametrize("status", [200, 302, 401, 404, 503])
def test_bad_json_or_http_error(azure: MagicMock, status: int) -> None:
    response = azure.return_value.getresponse.return_value
    response.status = status
    if status == 200:
        response.read.return_value = b"invalid JSON"
    with pytest.raises(SystemExit, match="lookup failed"):
        validate_main_pr.main()
    azure.return_value.request.assert_called_once()
    azure.return_value.close.assert_called_once()


def test_lookup_timeout_is_redacted(azure: MagicMock) -> None:
    azure.return_value.getresponse.side_effect = TimeoutError("synthetic")
    with pytest.raises(SystemExit, match="lookup failed") as failure:
        validate_main_pr.main()
    assert "synthetic" not in str(failure.value)
    azure.return_value.close.assert_called_once()
