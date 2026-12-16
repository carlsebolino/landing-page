"""Verify the local formatting commands against a disposable project."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class FormattingTest(unittest.TestCase):
    def test_check_preserves_input_until_explicit_format(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copy(Path(__file__).resolve().parents[1] / "pyproject.toml", root)
            source = root / "example.py"
            original = b"answer=42\n"
            source.write_bytes(original)

            def run_format(*args: str, expected: int = 0) -> str:
                # Only the current interpreter and fixed Ruff arguments run here.
                result = subprocess.run(  # noqa: S603
                    [sys.executable, "-m", "ruff", "format", *args, "."],
                    cwd=root,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, expected, output)
                return output

            output = run_format("--check", expected=1)
            self.assertEqual(source.read_bytes(), original)
            self.assertIn(source.name, output)

            run_format()
            self.assertEqual(source.read_text(encoding="utf-8"), "answer = 42\n")
            run_format("--check")
