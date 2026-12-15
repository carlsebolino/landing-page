"""Exercise the command line in an isolated copy of the check runner."""

import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture
def project() -> Iterator[Path]:
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory)
        (target / "scripts").mkdir()
        shutil.copy(root / "scripts/check.py", target / "scripts")
        shutil.copy(root / "pyproject.toml", target)
        (target / "tests").mkdir()
        yield target


def test_failed_assertion_reaches_caller(project: Path) -> None:
    (project / "tests/test_sample.py").write_text(
        "def test_example() -> None:\n    assert 1 == 2\n", encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, "scripts/check.py", "test"],
        cwd=project,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "assert 1 == 2" in result.stdout


def test_full_check_stops_at_formatting_error(project: Path) -> None:
    source = project / "example.py"
    source.write_bytes(b"answer=42\n")
    result = subprocess.run(
        [sys.executable, "scripts/check.py", "all"],
        cwd=project,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "example.py" in result.stdout + result.stderr
    assert "Checking lint" not in result.stdout
    assert source.read_bytes() == b"answer=42\n"
