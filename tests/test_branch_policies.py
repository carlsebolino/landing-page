"""Offline Azure policy export checks with synthetic identities."""

import json
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from scripts import branch_policies as policy

REPO = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
OWNER = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
MAINTAINER = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
BUILD = 10


def snapshot(branch: str = "main") -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def add(kind: str, **settings: object) -> None:
        scope = {
            "repositoryId": REPO,
            "refName": f"refs/heads/{branch}",
            "matchKind": "Exact",
        }
        rows.append(
            {
                "id": len(rows) + 1,
                "isEnabled": True,
                "isBlocking": True,
                "type": {"id": kind},
                "settings": {"scope": [scope], **settings},
            }
        )

    add(
        policy.REVIEWS,
        minimumApproverCount=1,
        creatorVoteCounts=True,
        blockLastPusherVote=False,
        resetOnSourcePush=True,
        allowDownvotes=False,
        resetRejectionsOnSourcePush=False,
    )
    add(policy.REVIEWER, requiredReviewerIds=[MAINTAINER], creatorVoteCounts=True)
    add(policy.COMMENTS)
    add(
        policy.BUILD,
        buildDefinitionId=BUILD,
        manualQueueOnly=False,
        queueOnSourceUpdateOnly=False,
        validDuration=0,
        filenamePatterns=[],
    )
    add(
        policy.MERGE,
        allowNoFastForward=branch == "main",
        allowSquash=branch == "dev",
        allowRebase=False,
        allowRebaseMerge=False,
    )
    return rows


@pytest.fixture
def export_file() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as folder:
        yield Path(folder) / "policies.json"


@pytest.mark.parametrize("branch", ["dev", "main"])
def test_cli(export_file: Path, monkeypatch: pytest.MonkeyPatch, branch: str) -> None:
    path = export_file
    args = [
        "branch_policies",
        branch,
        str(path),
        "--repository",
        REPO,
        "--maintainer",
        MAINTAINER,
        "--shared",
        "10",
    ]
    monkeypatch.setattr(sys, "argv", args)
    rows = snapshot(branch)
    path.write_text(json.dumps(rows), encoding="utf-8-sig")
    policy.main()
    with monkeypatch.context() as invalid:
        invalid.setattr(sys, "argv", [*args[:-1], "0"])
        with pytest.raises(SystemExit) as duplicate:
            policy.main()
        assert duplicate.value.code == 2
    rows[3]["settings"]["queueOnSourceUpdateOnly"] = True
    path.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(SystemExit, match="TTK_PR_Checks"):
        policy.main()
    path.write_text("invalid", encoding="utf-8")
    with pytest.raises(SystemExit) as failure:
        policy.main()
    assert failure.value.code == 2


@pytest.mark.parametrize(
    ("index", "setting", "value"),
    [
        (0, "minimumApproverCount", 2),
        (0, "minimumApproverCount", True),
        (0, "allowDownvotes", True),
        (0, "creatorVoteCounts", False),
        (0, "blockLastPusherVote", True),
        (0, "resetOnSourcePush", False),
        (0, "resetRejectionsOnSourcePush", True),
        (1, "requiredReviewerIds", [OWNER, REPO]),
        (1, "creatorVoteCounts", False),
        (1, "addedFilesOnly", True),
        (1, "filenamePatterns", ["/app/*"]),
        (3, "manualQueueOnly", True),
        (4, "filenamePatterns", ["*.py"]),
        (3, "validDuration", 60),
        (3, "buildDefinitionId", 20),
        (4, "allowSquash", True),
        (4, "allowRebase", True),
        (4, "allowRebaseMerge", True),
        (4, "allowNoFastForward", False),
    ],
)
def test_drift(index: int, setting: str, value: object) -> None:
    rows = snapshot()
    rows[index]["settings"][setting] = value
    assert policy.findings(rows, REPO, "main", BUILD, MAINTAINER)


@pytest.mark.parametrize("flag", ["isEnabled", "isBlocking", "isDeleted"])
def test_every_policy_required(flag: str) -> None:
    for index in range(len(snapshot())):
        rows = snapshot()
        rows[index][flag] = flag == "isDeleted"
        assert policy.findings(rows, REPO, "main", BUILD, MAINTAINER)


@pytest.mark.parametrize(
    "change",
    [
        {"refName": "refs/heads/dev-gf"},
        {"repositoryId": OWNER},
        {"matchKind": "Prefix"},
    ],
)
def test_wrong_scope(change: dict[str, str]) -> None:
    rows = snapshot()
    rows[0]["settings"]["scope"][0].update(change)
    with pytest.raises(ValueError, match="scope"):
        policy.findings(rows, REPO, "main", BUILD, MAINTAINER)


@pytest.mark.parametrize("branch", ["dev", "main"])
def test_group_merge_and_single_build(branch: str) -> None:
    for index, changes in [
        (1, {"requiredReviewerIds": [OWNER]}),
        (1, {"minimumApproverCount": 2}),
        (1, {"creatorVoteCounts": False}),
        (4, {"allowSquash": branch != "dev"}),
        (4, {"allowNoFastForward": branch != "main"}),
        (4, {"allowRebase": True}),
    ]:
        rows = snapshot(branch)
        rows[index]["settings"].update(changes)
        assert policy.findings(rows, REPO, branch, BUILD, MAINTAINER)
    rows = snapshot(branch)
    rows.append(rows[3] | {"id": 99})
    assert policy.findings(rows, REPO, branch, BUILD, MAINTAINER)
