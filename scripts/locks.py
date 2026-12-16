"""Resolve wheel hashes explicitly. Normal setup and CI consume the saved locks."""

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = ("windows", "linux")
INPUTS = {"runtime": "requirements.txt", "dev": "requirements-dev.txt"}
PIN = re.compile(
    r"([a-z0-9.-]+)(?:\[[a-z0-9,.-]+\])?==([\w.+!-]+) --hash=sha256:[a-f0-9]{64}"
)


def system() -> str:
    name = platform.system().lower()
    if (
        name not in SYSTEMS
        or platform.machine().lower() not in {"amd64", "x86_64"}
        or sys.version_info[:2] != (3, 12)
        or sys.implementation.name != "cpython"
    ):
        raise SystemExit("The locks require CPython 3.12 on Windows or Linux x64.")
    return name


def lock_path(target: str, group: str) -> Path:
    return ROOT / "locks" / f"{target}-{group}.txt"


def fingerprint(target: str, group: str, body: str) -> str:
    files = ["requirements.txt"]
    if group == "dev":
        files.append("requirements-dev.txt")
    inputs = [(ROOT / file).read_text(encoding="utf-8") for file in files]
    data = "\0".join([target, group, *inputs, body])
    return "# inputs and pins SHA256: " + hashlib.sha256(data.encode()).hexdigest()


def pins(target: str, group: str) -> dict[str, str]:
    path = lock_path(target, group)
    header, _, body = path.read_text(encoding="utf-8").partition("\n")
    if header != fingerprint(target, group, body) or not body:
        raise SystemExit(f"Stale or modified {path.name}. Regenerate on {target}.")
    packages = {}
    for line in body.splitlines():
        match = PIN.fullmatch(line)
        if not match or match[1] in packages:
            raise SystemExit(f"Invalid or duplicate pin in {path.name}")
        packages[match[1]] = match[2]
    return packages


def pip(*args: str, python: str | None = None) -> None:
    # Isolate package sources from user settings and inherited extra indexes.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PIP_")}
    env["PIP_CONFIG_FILE"] = os.devnull
    source = ["--index-url", "https://pypi.org/simple"]
    if os.environ.get("PIP_NO_INDEX") == "1":
        source = ["--no-index"]
        if links := os.environ.get("PIP_FIND_LINKS"):
            if (
                urlsplit(links).scheme not in {"", "file"}
                and not Path(links).is_absolute()
            ):
                raise SystemExit("Offline installs require a local wheel directory.")
            source.extend(["--find-links", links])
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pip",
            *(["--python", python] if python else []),
            "--disable-pip-version-check",
            "--no-input",
            "install",
            "--only-binary=:all:",
            *source,
            *args,
        ],
        env=env,
        cwd=ROOT,
        check=False,
    )
    if result.returncode:
        raise SystemExit(result.returncode)


def generate() -> None:
    target = system()
    with tempfile.TemporaryDirectory() as directory:
        report = Path(directory) / "resolution.json"
        constraints = Path(directory) / "runtime.txt"
        for group, filename in INPUTS.items():
            extra = ["-c", str(constraints)] if group == "dev" else []
            pip(
                "--dry-run",
                "--ignore-installed",
                "--report",
                str(report),
                "-q",
                "-r",
                filename,
                *extra,
            )
            lines = []
            for item in json.loads(report.read_text(encoding="utf-8"))["install"]:
                info = item["download_info"]
                if urlsplit(info["url"]).hostname != "files.pythonhosted.org":
                    raise SystemExit("Regenerate locks from PyPI only.")
                name = re.sub(r"[-_.]+", "-", item["metadata"]["name"].lower())
                extras = ",".join(sorted(item.get("requested_extras", [])))
                if extras:
                    name += f"[{extras}]"
                digest = info["archive_info"]["hashes"]["sha256"]
                lines.append(
                    f"{name}=={item['metadata']['version']} --hash=sha256:{digest}\n"
                )
            body = "".join(sorted(lines))
            path = lock_path(target, group)
            path.parent.mkdir(exist_ok=True)
            path.write_text(
                fingerprint(target, group, body) + "\n" + body,
                encoding="utf-8",
                newline="\n",
            )
            resolved = pins(target, group)
            constraints.write_text(
                "".join(f"{k}=={v}\n" for k, v in resolved.items()), encoding="utf-8"
            )
            print(f"{path.name}: {len(resolved)} packages")


def verify() -> None:
    for target in SYSTEMS:
        if not pins(target, "runtime").items() <= pins(target, "dev").items():
            raise SystemExit(f"{target} runtime and development pins disagree")
    for name, expected in pins(system(), "dev").items():
        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            installed = "missing"
        if installed != expected:
            raise SystemExit(
                f"{name}: installed {installed}, expected {expected}. Run setup again."
            )
    print("Lock files and installed development pins match.")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["generate"]:
            generate()
        case ["install", group, *target] if group in INPUTS and len(target) <= 1:
            pins(system(), group)
            pip(
                "--require-hashes",
                "-q",
                "-r",
                str(lock_path(system(), group)),
                python=target[0] if target else None,
            )
        case ["verify"]:
            verify()
            raise SystemExit(subprocess.call([sys.executable, "-m", "pip", "check"]))
        case _:
            raise SystemExit("Use generate, verify, install dev or install runtime.")
