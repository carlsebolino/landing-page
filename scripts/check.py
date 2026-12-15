"""Run the same read-only source checks on Windows and Linux."""

import argparse
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = {
    "format": ("ruff", "format", "--check", "."),
    "lint": ("ruff", "check", "."),
    "types": ("mypy",),
    "dependencies": ("scripts.locks", "verify"),
    "audit": ("scripts.audit",),
    "secrets": ("scripts.secret_scan", "source"),
    "maintenance": ("scripts.maintenance",),
    "test": ("pytest",),
    "coverage": ("pytest", "--cov", "--cov-report=term-missing"),
}
# Coverage includes the test suite. Runtime includes isolated startup.
ALL_CHECKS = (
    "format",
    "lint",
    "types",
    "dependencies",
    "secrets",
    "audit",
    "coverage",
    "runtime",
)


def run(*args: str, python: str = sys.executable, cwd: Path = ROOT) -> None:
    # Only fixed module commands and paths created by this runner are used.
    result = subprocess.run(  # noqa: S603
        [python, "-m", *args], cwd=cwd, check=False
    )
    if result.returncode:
        raise SystemExit(result.returncode)


def check_startup(python: str, directory: Path) -> None:
    run("flask", "--app", "main:app", "routes", python=python, cwd=directory)
    if sys.platform == "linux":
        run("gunicorn", "--check-config", "main:app", python=python, cwd=directory)


def check_runtime() -> None:
    """Exercise a clean runtime install without publishing a release artifact."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        env = root / "venv"
        venv.EnvBuilder(with_pip=False).create(env)
        python = str(
            env / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        )
        pip = ("pip", "--python", python, "--disable-pip-version-check", "--no-input")
        run("scripts.locks", "install", "runtime", python)
        run(*pip, "check")

        site = root / "site"
        shutil.copytree(
            ROOT / "app", site / "app", ignore=shutil.ignore_patterns("__pycache__")
        )
        for name in ("config.py", "main.py"):
            shutil.copy(ROOT / name, site)
        check_startup(python, site)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "check",
        choices=[*CHECKS, "startup", "runtime", "all"],
        nargs="?",
        default="all",
    )
    requested = parser.parse_args().check
    selected = ALL_CHECKS if requested == "all" else (requested,)
    for name in selected:
        print(f"Checking {name}...", flush=True)
        if name == "runtime":
            check_runtime()
        elif name == "startup":
            check_startup(sys.executable, ROOT)
        elif name == "coverage":
            run(*CHECKS[name], "--cov-report=xml")
        else:
            run(*CHECKS[name])


if __name__ == "__main__":
    main()
