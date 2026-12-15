"""Build or exercise a trusted, extracted Linux ZIP locally. Never publish it."""

import argparse
import json
import re
import socket
import subprocess
import sys
import tempfile
from http.client import HTTPConnection
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from scripts import artifact, locks

PACKAGES = Path(".python_packages/lib/site-packages")
MARKER = "build-id.txt"


def build(output: Path, build_id: str) -> None:
    """Install only during assembly, into a new directory on every invocation."""
    locks.pins("linux", "runtime")
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / PACKAGES
        locks.pip(
            "--require-hashes",
            "--ignore-installed",
            "--no-compile",
            "--target",
            str(target),
            "-q",
            "-r",
            str(locks.lock_path("linux", "runtime")),
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
            root = locks.ROOT
            for path in (
                root / "main.py",
                root / "config.py",
                *(root / "app").rglob("*.py"),
            ):
                if path.is_symlink() or not path.is_file():
                    raise SystemExit("Expected regular application source files")
                archive.write(path, path.relative_to(root))
            for path in target.rglob("*"):
                # Console scripts contain build-machine paths. Launch via -m instead.
                if path.is_file() and path.relative_to(target).parts[0] != "bin":
                    archive.write(path, path.relative_to(directory))
            archive.writestr(MARKER, build_id + "\n")
    print(f"Built {output} for local verification.")


def check_response(client: HTTPConnection, path: str, expected: dict[str, str]) -> None:
    try:
        client.request("GET", path)
        response = client.getresponse()
        if (
            response.status != 200
            or response.headers.get_content_type() != "application/json"
            or json.loads(response.read(4096)) != expected
        ):
            raise ValueError(f"Unexpected response from GET {path}")
    finally:
        client.close()


def probe(client: HTTPConnection, build_id: str) -> None:
    check_response(client, "/", {"name": "The Thread to Knowledge"})
    check_response(client, "/healthz", {"build": build_id})


def smoke_test(site: Path) -> None:
    # No site processing, inherited settings, developer packages or checkout on sys.path.
    python = [sys.executable, "-B", "-S"]
    env = {"PYTHONPATH": str(PACKAGES), "HOME": str(site)}
    # MarkupSafe normally falls back silently if its compiled extension fails.
    subprocess.run(  # noqa: S603
        [*python, "-c", "import dotenv, markupsafe._speedups"],
        cwd=site,
        env=env,
        check=True,
        timeout=10,
    )
    # Pass a bound socket to Gunicorn so the request can queue while it starts,
    # without racing another service for a free port.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        fd = listener.fileno()
        with subprocess.Popen(  # noqa: S603
            [
                *python,
                "-m",
                "gunicorn",
                "--no-control-socket",
                "--bind",
                f"fd://{fd}",
                "main:app",
            ],
            cwd=site,
            env=env,
            pass_fds=(fd,),
        ) as server:
            port = listener.getsockname()[1]
            listener.close()
            try:
                probe(
                    HTTPConnection("127.0.0.1", port, timeout=10),
                    (site / MARKER).read_text().strip(),
                )
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()


def verify(package: Path, build_id: str) -> None:
    packages = artifact.inventory(package)
    with tempfile.TemporaryDirectory() as directory:
        site = Path(directory)
        with ZipFile(package) as archive:
            expected = (build_id + "\n").encode()
            if (
                archive.namelist().count(MARKER) != 1
                or archive.read(MARKER) != expected
            ):
                raise SystemExit("Missing or incorrect build marker")
            archive.extractall(site)
        smoke_test(site)
    print(
        f"Verified {build_id}, {len(packages)} distributions and Gunicorn GET / (200)."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify"))
    parser.add_argument("zip", type=Path)
    parser.add_argument("--build-id", required=True)
    args = parser.parse_args()
    if locks.system() != "linux":
        parser.error("Use Linux x64 with CPython 3.12.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", args.build_id):
        parser.error("Supply a short non-sensitive build ID.")
    action = build if args.action == "build" else verify
    action(args.zip, args.build_id)


if __name__ == "__main__":
    main()
