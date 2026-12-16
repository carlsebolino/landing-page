"""Reject protected destinations and check each outgoing commit in isolation."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

PROTECTED = {b"refs/heads/dev", b"refs/heads/main"}
OID = re.compile(rb"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def outgoing(lines: Iterable[bytes]) -> list[str]:
    """Read Git's pre-push records before running any checks."""
    objects: dict[str, None] = {}
    for line in lines:
        fields = line.split()
        if len(fields) != 4:
            raise SystemExit("Malformed pre-push record.")
        source, local, destination, remote = fields
        if destination in PROTECTED:
            raise SystemExit(
                f"Direct push to {destination.decode()} blocked. Use a pull request."
            )
        if not (
            OID.fullmatch(local) and OID.fullmatch(remote) and len(local) == len(remote)
        ):
            raise SystemExit("Invalid object ID in pre-push record.")
        deletion = local == b"0" * len(local)
        if deletion != (source == b"(delete)"):
            raise SystemExit("Invalid deletion in pre-push record.")
        if not deletion:
            objects[local.decode()] = None
    return list(objects)


def check_tip(git: str, tip: str) -> None:
    print(f"Checking outgoing commit {tip}...", flush=True)
    # A hook can inherit GIT_DIR, GIT_INDEX_FILE and other checkout overrides.
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_") and key not in {"PYTHONPATH", "PYTHONHOME"}
    }
    with tempfile.TemporaryDirectory(prefix="pre-push-") as directory:

        def run(*args: str) -> None:
            subprocess.run(  # noqa: S603
                args, cwd=directory, env=env, stdin=subprocess.DEVNULL, check=True
            )

        # Fetch only the local tip and its history for Gitleaks. No remote access
        # or changes to the developer's branches, index or working files.
        algorithm = "sha256" if len(tip) == 64 else "sha1"
        run(git, "init", "-q", f"--object-format={algorithm}")
        run(
            git,
            "fetch",
            "-q",
            "--no-tags",
            "--no-recurse-submodules",
            str(Path.cwd()),
            tip,
        )
        run(git, "checkout", "-q", "--detach", tip)
        run(sys.executable, "scripts/check.py", "all")


def main() -> None:
    objects = outgoing(sys.stdin.buffer)
    git = shutil.which("git")
    if not git:
        raise SystemExit("Git is required for pre-push checks.")
    checked = set()
    try:
        for oid in objects:
            # Annotated tags and branches can point to the same commit.
            tip = subprocess.check_output(  # noqa: S603
                [
                    git,
                    "--no-replace-objects",
                    "rev-parse",
                    "--verify",
                    f"{oid}^{{commit}}",
                ],
                text=True,
            ).strip()
            if tip not in checked:
                check_tip(git, tip)
                checked.add(tip)
    except subprocess.CalledProcessError as error:
        print("Pre-push validation failed. Push blocked.", file=sys.stderr)
        raise SystemExit(error.returncode) from None


if __name__ == "__main__":
    main()
