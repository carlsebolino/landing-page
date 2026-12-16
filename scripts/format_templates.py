"""Check or format Flask templates from the repository root with djLint."""

import argparse
import subprocess
import sys
from pathlib import Path


def is_template(path: Path) -> bool:
    suffix = path.suffix.lower()
    return suffix in {".jinja", ".jinja2", ".j2"} or (
        suffix == ".html" and "templates" in path.parent.parts
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Format before checking")
    args = parser.parse_args()
    templates = sorted(
        path for path in Path("app").rglob("*") if is_template(path) and path.is_file()
    )
    if not templates:
        print("No Jinja templates found under app/.")
        return 0

    def djlint(*flags: str) -> int:
        # Only the current interpreter, fixed flags and paths under app/ are used.
        return subprocess.run(  # noqa: S603
            [sys.executable, "-m", "djlint", *flags, *templates], check=False
        ).returncode

    if args.write:
        # djLint returns 1 when it rewrites a file.
        result = djlint("--reformat")
        if result not in (0, 1):
            return result
    return djlint("--check", "--lint")


if __name__ == "__main__":
    sys.exit(main())
