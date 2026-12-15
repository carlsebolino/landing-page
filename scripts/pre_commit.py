"""Check staged blobs without changing the index or the working tree."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter

import yaml  # type: ignore[import-untyped]

from scripts import secret_scan

MAX_BYTES = 1024 * 1024
CONFLICT = re.compile(rb"^[ \t]*(?:<{7,}|={7,}|>{7,}|\|{7,})(?:\s|$)", re.MULTILINE)


def git_path() -> str:
    executable = shutil.which("git")
    if not executable:
        raise SystemExit("Git is required for staged checks.")
    return executable


def git(*args: str) -> bytes:
    return subprocess.check_output([git_path(), *args])  # noqa: S603


def copy_blob(process: subprocess.Popen[bytes], oid: bytes, path: Path) -> None:
    # One request per blob keeps memory bounded even for large changes.
    if process.stdin is None or process.stdout is None:
        raise SystemExit("Cannot read staged files.")
    process.stdin.write(oid + b"\n")
    process.stdin.flush()
    header = process.stdout.readline().split()
    if len(header) != 3 or header[:2] != [oid, b"blob"]:
        raise SystemExit(f"Cannot read staged blob for {path.name}.")
    size = int(header[2])
    if size > MAX_BYTES:
        raise SystemExit(f"{path.name} exceeds the 1 MiB limit.")
    data = process.stdout.read(size)
    if len(data) != size or process.stdout.read(1) != b"\n":
        raise SystemExit(f"Incomplete staged blob for {path.name}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as target:
        target.write(data)


def snapshot(root: Path) -> list[Path]:
    # Without rename detection each new path has its own NUL-delimited record.
    raw = git(
        "diff",
        "--cached",
        "--raw",
        "--no-abbrev",
        "--no-renames",
        "--diff-filter=d",
        "-z",
    )
    if not raw:
        return []
    records = iter(raw.removesuffix(b"\0").split(b"\0"))
    files = []
    with subprocess.Popen(  # noqa: S603
        [git_path(), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as process:
        for metadata, name in zip(records, records, strict=True):
            _, mode, _, oid, status = metadata.split()
            if status == b"U":
                raise SystemExit("Resolve merge conflicts before committing.")
            if mode == b"160000":  # Submodule reference, no staged file contents.
                continue
            path = root / os.fsdecode(name)
            # Copy link targets as plain bytes. Never follow links into the checkout.
            copy_blob(process, oid, path)
            if mode != b"120000":
                files.append(path)
    if process.returncode:
        raise SystemExit("Git failed to read the staged files.")
    return files


def reject_constant(value: str) -> None:
    raise ValueError("Invalid JSON constant")


def check_file(path: Path, root: Path) -> None:
    data = path.read_bytes()
    suffix = path.suffix.lower()
    name = path.relative_to(root)
    if b"\0" in data and suffix not in {".json", ".yaml", ".yml", ".py", ".pyi"}:
        return
    if CONFLICT.search(data):
        raise SystemExit(f"{name} contains a merge conflict marker.")
    if any(line.endswith((b" ", b"\t")) for line in data.splitlines()):
        raise SystemExit(f"{name} contains trailing whitespace.")
    if data and (not data.endswith(b"\n") or data.endswith((b"\n\n", b"\n\r\n"))):
        raise SystemExit(f"{name} must end with one newline.")
    # Parser diagnostics can include the source line. Only report the file.
    try:
        if suffix == ".json":
            json.loads(data, parse_constant=reject_constant)
        elif suffix in {".yaml", ".yml"}:
            for _ in yaml.safe_load_all(data):
                pass
    except (ValueError, yaml.YAMLError, RecursionError):
        raise SystemExit(f"{name} has invalid {suffix[1:].upper()} syntax.") from None


def check_python(root: Path, files: list[Path]) -> None:
    paths = [str(p.relative_to(root)) for p in files if p.suffix in {".py", ".pyi"}]
    if not paths:
        return
    config = root / "pyproject.toml"
    config.write_bytes(git("show", ":pyproject.toml"))
    for command in (("format", "--check"), ("check", "--no-fix")):
        # Isolate Python from staged modules and keep source excerpts out of logs.
        result = subprocess.run(  # noqa: S603
            [
                sys.executable,
                "-I",
                "-m",
                "ruff",
                *command,
                "--no-cache",
                "--config",
                str(config),
                "--",
                *paths,
            ],
            cwd=root,
            capture_output=True,
            check=False,
        )
        if result.returncode:
            raise SystemExit(
                f"Staged Python failed Ruff {' '.join(command)}. "
                "Run the same command locally, fix and restage."
            )


def main() -> None:
    start = perf_counter()
    try:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = snapshot(root)
            if any(root.iterdir()):
                secret_scan.scan("dir", root)
                for path in files:
                    check_file(path, root)
                check_python(root, files)
        print("Staged checks passed.")
    finally:
        print(f"Pre-commit took {perf_counter() - start:.2f}s.", file=sys.stderr)


if __name__ == "__main__":
    main()
