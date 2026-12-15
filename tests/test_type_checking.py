"""Verify that mypy catches type errors and enforces the project's strict mode."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TypeCheckingTest(unittest.TestCase):
    def test_rejects_wrong_return_type_and_missing_annotations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copy(Path(__file__).resolve().parents[1] / "pyproject.toml", root)
            sample = root / "example.py"
            sample.write_text(
                "def project_name() -> str:\n"
                "    return 42\n\n"
                "def untyped(value):\n"
                "    return value\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, "-m", "mypy", "example.py"],
                cwd=root,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("[return-value]", result.stdout)
            self.assertIn("[no-untyped-def]", result.stdout)
