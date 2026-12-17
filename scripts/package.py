"""Build or exercise a trusted, extracted Linux ZIP locally. Never publish it."""

import argparse
import csv
import json
import re
import socket
import stat
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from http.client import HTTPConnection
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from scripts import artifact, git_checks, locks
from scripts.diagnostics import CheckFailure

PACKAGES = Path(".python_packages/lib/site-packages")
MARKER = "build-id.txt"


def regular_file(root: Path, name: str) -> Path:
    path = root
    for part in PurePosixPath(name).parts:
        path /= part
        if path.is_symlink() or path.is_junction():
            raise SystemExit(f"Linked package input: {name}")
    if not path.is_file():
        raise SystemExit(f"Missing regular package input: {name}")
    return path


def application_files(root: Path) -> dict[str, Path]:
    """Use the same Git input boundary for CI, local assembly and retesting."""

    def git(*args: str) -> bytes:
        return git_checks.git(
            "-C", str(root), *args, "--", "main.py", "config.py", "app"
        )

    # Deliberately omit --exclude-standard so ignored sources cannot mask omissions.
    if git("ls-files", "--others", "--exclude=**/__pycache__/*.pyc", "-z"):
        raise SystemExit("Untracked or ignored application inputs.")
    files = {}
    for entry in git("ls-files", "--stage", "-z").split(b"\0"):
        if not entry:
            continue
        metadata, raw = entry.split(b"\t", 1)
        mode, _, stage = metadata.split()
        name = raw.decode()
        if mode not in {b"100644", b"100755"} or stage != b"0":
            raise SystemExit(f"Expected a regular tracked file: {name}")
        path = PurePosixPath(name)
        if (
            any(part.startswith(".") for part in path.parts)
            or "__pycache__" in path.parts
            or path.suffix in {".pyc", ".pyo"}
            or "\\" in name
            or ":" in name
        ):
            raise SystemExit(f"Unsafe application input: {name}")
        files[name] = regular_file(root, name)
    for entrypoint in ("main.py", "config.py", "app/__init__.py"):
        if entrypoint not in files:
            raise SystemExit(f"Missing startup file: {entrypoint}")
    if git("diff", "--name-only", "-z"):
        raise SystemExit("Application inputs differ from the index.")
    return files


def build(output: Path, build_id: str) -> None:
    """Install only during assembly, into a new directory on every invocation."""
    sources = application_files(locks.ROOT)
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
            for name, path in sources.items():
                archive.write(path, name)
            for path in target.rglob("*"):
                # Console scripts contain build-machine paths. Launch via -m instead.
                if path.is_symlink() or path.is_junction():
                    raise SystemExit("Linked runtime dependency")
                if path.is_file() and path.relative_to(target).parts[0] != "bin":
                    archive.write(path, path.relative_to(directory))
            archive.writestr(MARKER, build_id + "\n")
    print(f"Built {output} for local verification.")


class HomeParser(HTMLParser):
    """Require the rendered Home element, ignoring comments and script text."""

    def __init__(self) -> None:
        super().__init__()
        self.in_body = False
        self.home = False
        self.closed_main = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "body":
            self.in_body = True
        elif tag == "main":
            pages = [value for key, value in attrs if key == "data-page"]
            if not self.in_body or self.home or pages != ["home"]:
                raise ValueError("Unexpected main element")
            self.home = True
        elif tag in {"form", "input", "template", "textarea", "noscript"}:
            raise ValueError("Unexpected Home content")

    def handle_endtag(self, tag: str) -> None:
        if tag == "body":
            self.in_body = False
        elif tag == "main" and self.home and self.in_body:
            self.closed_main = True


def read_response(client: HTTPConnection, path: str, mime: str, limit: int) -> bytes:
    try:
        client.request("GET", path)
        response = client.getresponse()
        endpoint = "healthz" if path == "/healthz" else "Home"
        if response.status != 200:
            raise CheckFailure(f"{endpoint} HTTP {response.status:d}")
        if response.headers.get_content_type() != mime:
            raise CheckFailure(f"{endpoint} unexpected Content-Type")
        if path == "/healthz" and response.getheader("Cache-Control") != "no-store":
            raise CheckFailure("healthz requires Cache-Control no-store")
        data = response.read(limit + 1)
        if len(data) > limit:
            raise CheckFailure(f"{endpoint} response too large")
        return data
    finally:
        client.close()


def check_health(client: HTTPConnection, build_id: str) -> None:
    data = read_response(client, "/healthz", "application/json", 4096)
    if json.loads(data) != {"build": build_id}:
        raise CheckFailure("healthz build mismatch or unexpected fields")


def probe(client: HTTPConnection, build_id: str) -> None:
    parser = HomeParser()
    parser.feed(read_response(client, "/", "text/html", 1024 * 1024).decode())
    parser.close()
    if not parser.closed_main:
        raise CheckFailure("Missing Home marker")
    check_health(client, build_id)


def check_static(client: HTTPConnection, site: Path) -> None:
    """Check delivery from the extracted package, including a bounded video seek."""
    for path in sorted((site / "app/static").rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(site / "app").as_posix()
        size = path.stat().st_size
        video = path.suffix.lower() == ".mp4" and size >= 32
        headers = {"Range": "bytes=0-31"} if video else {}
        try:
            client.request("GET", "/" + quote(name), headers=headers)
            response = client.getresponse()
            if video and response.getheader("Content-Range") != f"bytes 0-31/{size}":
                raise ValueError("Unexpected video range")
            with path.open("rb") as source:
                expected = source.read(32 if video else size)
            if (
                response.status != (206 if video else 200)
                or response.read(len(expected) + 1) != expected
            ):
                raise ValueError(f"Unexpected static response for {name}")
        finally:
            client.close()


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
                client = HTTPConnection("127.0.0.1", port, timeout=10)
                probe(client, (site / MARKER).read_text().strip())
                check_static(client, site)
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()


def runtime_files(archive: ZipFile) -> set[str]:
    """Account for installed wheel files, excluding the omitted console launchers."""
    prefix = PACKAGES.as_posix() + "/"
    files = set()
    names = set(archive.namelist())
    for name in names:
        if not name.startswith(prefix) or not name.endswith(".dist-info/METADATA"):
            continue
        record = name.removesuffix("METADATA") + "RECORD"
        if record not in names:
            raise SystemExit("Missing runtime RECORD")
        for row in csv.reader(archive.read(record).decode().splitlines()):
            if not row or not row[0]:
                raise SystemExit("Invalid runtime RECORD")
            if not row[0].startswith("../../bin/"):
                files.add(prefix + row[0])
    return files


def check_content(archive: ZipFile, member: ZipInfo, path: Path) -> None:
    with archive.open(member) as data, path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            if data.read(len(chunk)) != chunk:
                raise SystemExit(f"Changed ZIP entry: {member.filename}")
        if data.read(1):
            raise SystemExit(f"Changed ZIP entry: {member.filename}")


def check_members(archive: ZipFile, sources: dict[str, Path]) -> None:
    expected = {MARKER, *sources, *runtime_files(archive)}
    for member in archive.infolist():
        name = member.filename
        path = PurePosixPath(name)
        kind = stat.S_IFMT(member.external_attr >> 16)
        if (
            kind not in {0, stat.S_IFREG}
            or path.as_posix() != name
            or ".." in path.parts
            or "\\" in name
            or ":" in name
            or name not in expected
        ):
            raise SystemExit(f"Unexpected ZIP entry: {name}")
        expected.remove(name)
        if name in sources:
            check_content(archive, member, sources[name])
    if expected:
        raise SystemExit(f"Missing ZIP entry: {min(expected)}")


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
            check_members(archive, application_files(locks.ROOT))
            archive.extractall(site)
        smoke_test(site)
    print(
        f"Verified {build_id}, {len(packages)} distributions, Gunicorn Home (200), "
        "health marker (200, no-store), static files and MP4 byte range (206)."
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
