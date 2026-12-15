"""Install a verified Gitleaks binary and scan without printing raw findings."""

import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from scripts.locks import ROOT, system

VERSION = "8.30.1"
ARCHIVES = {
    "windows": (
        "windows_x64.zip",
        "d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e",
    ),
    "linux": (
        "linux_x64.tar.gz",
        "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb",
    ),
}


def binary() -> Path:
    name = "gitleaks.exe" if system() == "windows" else "gitleaks"
    return Path(sys.executable).parent / name


def install() -> None:
    target = binary()
    if sys.prefix == sys.base_prefix:
        raise SystemExit("Run the installer inside a project virtual environment.")
    archive, digest = ARCHIVES[system()]
    url = f"https://github.com/gitleaks/gitleaks/releases/download/v{VERSION}/gitleaks_{VERSION}_{archive}"
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit("Gitleaks archive checksum mismatch")
    if archive.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            payload = package.read(target.name)
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            member = tar.extractfile(target.name)
            if member is None:
                raise SystemExit("Gitleaks executable missing")
            payload = member.read()
    target.write_bytes(payload)
    target.chmod(0o755)
    print(f"Installed Gitleaks {VERSION} in the active environment.")


def scan(mode: str, path: Path, *options: str) -> None:
    if not binary().is_file():
        raise SystemExit("Missing Gitleaks. Run python -m scripts.secret_scan install")
    # Capture both streams. Even scanner errors must not expose a matching line.
    result = subprocess.run(  # noqa: S603
        [
            str(binary()),
            mode,
            "--redact=100",
            "--no-banner",
            "--ignore-gitleaks-allow",
            "--exit-code=10",
            *options,
            str(path),
        ],
        capture_output=True,
        check=False,
        cwd=ROOT,
    )
    if result.returncode == 10:
        raise SystemExit(
            "Gitleaks blocked a possible secret. Inspect locally with --redact=100."
        )
    if result.returncode:
        raise SystemExit(f"Gitleaks scan failed (exit {result.returncode}).")


def source() -> None:
    scan("git", ROOT, "--log-opts=--all")
    # Include uncommitted work without copying .git, ignored venv files or caches.
    git = shutil.which("git")
    if not git:
        raise SystemExit("Git is required for source scanning.")
    files = subprocess.check_output(  # noqa: S603
        [git, "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
    )
    with tempfile.TemporaryDirectory() as directory:
        for item in files.split(b"\0"):
            src = ROOT / os.fsdecode(item)
            if src.is_file() and not src.is_symlink():
                dest = Path(directory) / src.relative_to(ROOT)
                dest.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(src, dest)
        scan("dir", Path(directory))
    print("Gitleaks passed for local Git history and current source files.")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["install"]:
            install()
        case ["source"]:
            source()
        case ["artifact", path] if Path(path).exists():
            scan("dir", Path(path).resolve(), "--max-archive-depth=3")
            print("Gitleaks passed for the supplied artifact.")
        case _:
            raise SystemExit("Use install, source or artifact PATH.")
