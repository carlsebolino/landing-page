"""Verify the local formatting commands against a disposable project."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class FormattingTest(unittest.TestCase):
    def test_jinja_check_and_write_only_target_templates(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copy(project / "pyproject.toml", root)
            folder = root / "app/templates/nested"
            folder.mkdir(parents=True)
            templates = [
                folder / f"example.{ext}" for ext in ("html", "j2", "jinja", "jinja2")
            ]
            plain = root / "app/plain.html"
            original = "{% if title %}\n<div>{{ title }}</div>\n{% endif %}\n"
            for path in [*templates, plain]:
                path.write_text(original, encoding="utf-8")

            def run_templates(*args: str, expected: int = 0) -> None:
                script = project / "scripts/format_templates.py"
                result = subprocess.run(  # noqa: S603
                    [sys.executable, str(script), *args],
                    cwd=root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(
                    result.returncode, expected, result.stdout + result.stderr
                )

            run_templates(expected=1)
            for path in templates:
                self.assertEqual(path.read_text(encoding="utf-8"), original)
            run_templates("--write")
            for path in templates:
                self.assertEqual(
                    path.read_text(encoding="utf-8"),
                    original.replace("<div>", "  <div>"),
                )
            self.assertEqual(plain.read_text(encoding="utf-8"), original)
            run_templates()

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
