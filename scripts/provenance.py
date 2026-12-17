"""Bind release bytes to an independently pinned, successful dev pipeline run."""

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zipfile import ZipFile

from scripts import git_checks, locks, package, validate_main_pr
from scripts.diagnostics import CheckFailure

FILES = ("release.zip", "runtime.cdx.json", "tests.xml", "summary.md")
MANIFEST = "manifest.json"


def sha(path: Path) -> str:
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise CheckFailure("Missing or unsafe release file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class Run:
    project: str
    repository: str
    definition: str
    run: str
    commit: str
    tree: str

    def __post_init__(self) -> None:
        for value in (self.project, self.repository):
            validate_main_pr.identifier(value)
        for value in (self.definition, self.run):
            if not re.fullmatch("[1-9][0-9]*", value):
                raise CheckFailure("Expected an explicit pipeline and run ID")
        for value in (self.commit, self.tree):
            if not re.fullmatch("[0-9a-f]{40}", value) or value == "0" * 40:
                raise CheckFailure("Missing Git identity")

    @classmethod
    def configured(cls, run: str, commit: str, tree: str) -> "Run":
        return cls(
            os.environ["VALIDATOR_PROJECT_ID"],
            os.environ["VALIDATOR_REPOSITORY_ID"],
            os.environ["DEV_DEFINITION_ID"],
            run,
            commit,
            tree,
        )


def _release_files(folder: Path, run: Run) -> dict[str, object]:
    hashes = {name: sha(folder / name) for name in FILES}
    component = json.loads((folder / "runtime.cdx.json").read_bytes())["metadata"][
        "component"
    ]
    if (
        component["version"] != run.run
        or component["name"] != "release.zip"
        or component["hashes"] != [{"alg": "SHA-256", "content": hashes["release.zip"]}]
    ):
        raise CheckFailure("Inventory does not describe the pinned ZIP")
    return {
        **asdict(run),
        "version": f"dev-{run.run}",
        "ref": "refs/heads/dev",
        "artifact": "dev-candidate",
        "files": hashes,
    }


def evidence(folder: Path, run: Run) -> dict[str, object]:
    return _release_files(folder, run) | {
        "locks": {
            group: sha(locks.lock_path("linux", group)) for group in ("runtime", "dev")
        },
    }


def write(folder: Path, run_id: str, commit: str) -> None:
    tree = git_checks.git("rev-parse", "HEAD^{tree}").decode().strip()
    run = Run.configured(run_id, commit, tree)
    data = evidence(folder, run)
    data["created"] = datetime.now(UTC).isoformat()
    path = folder / MANIFEST
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(f"Run {run_id} commit {commit} tree {tree} manifest SHA-256 {sha(path)}")


def _manifest(folder: Path, expected: str) -> tuple[dict[str, object], datetime]:
    path = folder / MANIFEST
    if (
        folder.is_symlink()
        or {p.name for p in folder.iterdir()} != {*FILES, MANIFEST}
        or path.is_symlink()
        or not path.is_file()
    ):
        raise CheckFailure("Untrusted candidate or manifest")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise CheckFailure("Untrusted candidate or manifest")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TypeError("Invalid manifest")
    value = data.pop("created", None)
    if not isinstance(value, str):
        raise TypeError("Missing manifest timestamp")
    return data, datetime.fromisoformat(value)


def verify(folder: Path, run: Run, expected: str, max_age: timedelta) -> str:
    """Expected digest and identity must come from protected records outside the ZIP."""
    data, created = _manifest(folder, expected)
    if not timedelta(0) <= datetime.now(UTC) - created < max_age:
        raise CheckFailure("Expired or future evidence")
    if data != evidence(folder, run):
        raise CheckFailure("Run, lock or release evidence mismatch")
    return sha(folder / "release.zip")


def verify_retained(folder: Path, run: Run, expected: str) -> None:
    """Check an archived release against its original protected pin, never for CI."""
    data, created = _manifest(folder, expected)
    if created > datetime.now(UTC):
        raise CheckFailure("Future release evidence")
    # Its pinned manifest records the old locks. Today's locks and CI TTL apply
    # only to new candidates, not to the previous production release.
    archived = data.pop("locks", None)
    if (
        not isinstance(archived, dict)
        or archived.keys() != {"runtime", "dev"}
        or not all(
            isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)
            for v in archived.values()
        )
        or data != _release_files(folder, run)
    ):
        raise CheckFailure("Retained release evidence mismatch")
    with ZipFile(folder / "release.zip") as archive:
        if (
            archive.namelist().count(package.MARKER) != 1
            or archive.read(package.MARKER) != (run.run + "\n").encode()
        ):
            raise CheckFailure("Wrong retained build marker")


def confirm_build(run: Run, *, staging_run: str | None = None) -> None:
    number, definition, reason = run.run, run.definition, "individualCI"
    if staging_run is not None:
        number, definition, reason = (
            staging_run,
            os.environ["STAGING_DEFINITION_ID"],
            "resourceTrigger",
        )
        if number == run.run or definition == run.definition:
            raise CheckFailure("Staging must be independent of dev CI")
    if not all(re.fullmatch("[1-9][0-9]*", value) for value in (number, definition)):
        raise CheckFailure("Invalid pipeline or run ID")
    org = os.environ["VALIDATOR_ORGANIZATION"]
    token = os.environ["SYSTEM_ACCESSTOKEN"]
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9-]*", org) or not token.strip():
        raise CheckFailure("Invalid build lookup settings")
    build = validate_main_pr.lookup(
        f"/{org}/{run.project}/_apis/build/builds/{number}?api-version=7.1", token
    )
    if not (
        isinstance(build, dict)
        and type(build["id"]) is int
        and build["id"] == int(number)
        and build["project"]["id"] == run.project
        and build["repository"]["id"] == run.repository
        and type(build["definition"]["id"]) is int
        and build["definition"]["id"] == int(definition)
        and build["status"] == "completed"
        and build["result"] == "succeeded"
        and build["sourceBranch"] == "refs/heads/dev"
        and not build.get("deleted")
    ):
        raise CheckFailure(
            "Expected a successful run for the approved dev branch and pipeline"
        )
    if build["reason"] != reason:
        if staging_run is not None:
            raise CheckFailure("Staging must start automatically from TTK Dev build")
        raise CheckFailure("Dev build must start automatically after merge into dev")
    if build["sourceVersion"] != run.commit:
        raise CheckFailure("Run source commit differs from the expected dev commit")
