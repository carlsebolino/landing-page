"""Exercise the project's Ruff rules without executing the sample programs."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class LintingTest(unittest.TestCase):
    def test_lint_reports_violations_without_editing_files(self) -> None:
        samples = {
            "E402": "value = 1\nimport os\n\nprint(os.name)\n",
            "F401": "import os\n",
            "F841": "def example():\n    unused = 42\n",
            "F821": "print(missing)\n",
            "I001": "import sys\nimport os\n\nprint(os.name, sys.version)\n",
            "B006": "def example(items=[]):\n    return items\n",
            "UP004": "class Example(object):\n    pass\n",
            "C901": "def example(x):\n"
            + "".join(f"    if x == {i}:\n        return {i}\n" for i in range(10)),
            "S201": "from flask import Flask\n\napp = Flask(__name__)\napp.run(debug=True)\n",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copy(Path(__file__).resolve().parents[1] / "pyproject.toml", root)
            for code, source in samples.items():
                (root / f"{code}.py").write_bytes(source.encode())

            result = subprocess.run(
                [sys.executable, "-m", "ruff", "check", "--output-format=json", "."],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            findings = {
                (Path(item["filename"]).name, item["code"])
                for item in json.loads(result.stdout)
            }
            for code, source in samples.items():
                with self.subTest(code=code):
                    filename = f"{code}.py"
                    self.assertIn((filename, code), findings)
                    self.assertEqual((root / filename).read_bytes(), source.encode())
