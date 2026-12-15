"""Run an independently pinned copy with python -I -S in a clean policy checkout."""

import hashlib
import os
import re
import shutil
import subprocess
import sys
from uuid import UUID


def git(*args: str) -> bytes:
    executable = shutil.which("git")
    if not executable:
        raise SystemExit("Git unavailable.")
    return subprocess.check_output(  # noqa: S603
        [executable, "--no-replace-objects", *args], stderr=subprocess.DEVNULL
    )


def fingerprint() -> str:
    """Bind paths, modes and object IDs without loading files from the PR."""
    digest = hashlib.sha256()
    for entry in git("ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        if metadata.split()[0] not in (b"100644", b"100755"):
            raise SystemExit("Links and submodules require a separate safety review.")
        # Keep new root-level tool configs and Python module shadows in scope.
        if path.startswith((b"app/", b"docs/", b".vscode/")) or path in {
            b"main.py",
            b"config.py",
            b"README.md",
            b"AGENTS.md",
        }:
            continue
        if re.fullmatch(rb"tests/test_[a-zA-Z0-9_]+\.py", path):
            continue
        digest.update(entry + b"\0")
    return digest.hexdigest()


def validate() -> None:
    env = os.environ
    pr = env["SYSTEM_PULLREQUEST_PULLREQUESTID"]
    target = env["SYSTEM_PULLREQUEST_TARGETBRANCH"]
    merge = env["BUILD_SOURCEVERSION"]
    source = env["SYSTEM_PULLREQUEST_SOURCECOMMITID"]
    repository = UUID(env["VALIDATOR_REPOSITORY_ID"])
    if not (
        env["BUILD_REASON"] == "PullRequest"
        and repository.int
        and repository == UUID(env["BUILD_REPOSITORY_ID"])
        and re.fullmatch(r"[1-9][0-9]*", pr)
        and env["BUILD_SOURCEBRANCH"] == f"refs/pull/{pr}/merge"
        and target in {"refs/heads/dev", "refs/heads/main"}
        and re.fullmatch(r"[0-9a-f]{40}", merge)
        and re.fullmatch(r"[0-9a-f]{40}", source)
    ):
        raise SystemExit("Expected an Azure Repos PR policy build.")

    head, parents = git("show", "-s", "--format=%H%n%P", "HEAD").decode().splitlines()
    if head != merge or len(parents.split()) != 2 or parents.split()[1] != source:
        raise SystemExit("Checkout does not match the proposed merge and PR source.")
    if target == "refs/heads/main" and git("rev-parse", "HEAD^{tree}") != git(
        "rev-parse", "HEAD^2^{tree}"
    ):
        raise SystemExit("Promotion changes the dev tree.")
    if fingerprint() != env["VALIDATOR_CONTROLS_SHA256"]:
        raise SystemExit("Validation controls differ from the approved fingerprint.")
    print(f"Verified validation controls for PR {pr} merge {merge}.")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--fingerprint"]:
            print(fingerprint())
        elif len(sys.argv) == 1:
            validate()
        else:
            raise SystemExit("Unexpected validator arguments.")
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError):
        raise SystemExit("Cannot verify PR context or Git objects.") from None
