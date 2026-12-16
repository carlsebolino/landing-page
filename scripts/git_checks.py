"""Git operations and Azure Repos proposed-merge checks."""

import os
import re
import shutil
import subprocess
from uuid import UUID


def git(*args: str) -> bytes:
    executable = shutil.which("git")
    if not executable:
        raise SystemExit("Git unavailable.")
    return subprocess.check_output(  # noqa: S603
        [executable, "--no-replace-objects", *args], stderr=subprocess.DEVNULL
    )


def validate() -> None:
    env = os.environ
    pr = env["SYSTEM_PULLREQUEST_PULLREQUESTID"]
    target = env["SYSTEM_PULLREQUEST_TARGETBRANCH"]
    merge = env["BUILD_SOURCEVERSION"]
    source = env["SYSTEM_PULLREQUEST_SOURCECOMMITID"]
    repository = UUID(env["VALIDATOR_REPOSITORY_ID"])
    if not (
        env["BUILD_REASON"] == "PullRequest"
        and env["BUILD_REPOSITORY_PROVIDER"] == "TfsGit"
        and UUID(env["SYSTEM_TEAMPROJECTID"]) == UUID(env["VALIDATOR_PROJECT_ID"])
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
    print(f"Verified PR {pr} merge {merge}.")


if __name__ == "__main__":
    try:
        validate()
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError):
        raise SystemExit("Cannot verify PR context or Git objects.") from None
