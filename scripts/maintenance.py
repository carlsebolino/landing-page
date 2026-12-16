"""Report dependency maintenance signals for review, without changing packages."""

import ast
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from importlib import metadata
from pathlib import Path

from scripts.locks import INPUTS, ROOT, pins, system


def imports(paths: list[Path]) -> set[str]:
    names: set[str] = set()
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(item.name.split(".")[0] for item in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names.add(node.module.split(".")[0])
    return names - sys.stdlib_module_names - {"app", "main", "config", "scripts"}


def declarations() -> dict[str, list[str]]:
    direct = {}
    for group, filename in INPUTS.items():
        direct[group] = {
            re.split(r"[\[=]", line)[0].lower()
            for line in (ROOT / filename).read_text().splitlines()
            if line and not line.startswith(("#", "-r"))
        }
    runtime = imports(
        [ROOT / "main.py", ROOT / "config.py", *(ROOT / "app").rglob("*.py")]
    )
    dev = imports([*(ROOT / "tests").rglob("*.py"), *(ROOT / "scripts").rglob("*.py")])
    if "yaml" in dev:
        dev.remove("yaml")
        dev.add("pyyaml")
    # CLI tools, the coverage plugin and the WSGI server have no direct Python import.
    tools = {"gunicorn", "djlint", "mypy", "pytest-cov", "ruff", "pip-audit"}
    declared = direct["runtime"] | direct["dev"]
    return {
        "missing_runtime": sorted(runtime - direct["runtime"]),
        "missing_dev": sorted(dev - declared),
        "possibly_unused": sorted(declared - runtime - dev - tools),
    }


def review(item: tuple[str, str]) -> dict[str, object]:
    name, version = item
    meta = metadata.metadata(name)
    license_id = (
        meta.get("License-Expression") or meta.get("License") or "manual review"
    )
    result: dict[str, object] = {
        "package": name,
        "version": version,
        "license": license_id.splitlines()[0][:100],
        "requires_python": meta.get("Requires-Python"),
    }
    try:
        with urllib.request.urlopen(
            f"https://pypi.org/pypi/{name}/json", timeout=12
        ) as response:
            data = json.load(response)
        info = data["info"]
        latest = info["version"]
        uploads = [file["upload_time_iso_8601"][:10] for file in data["urls"]]
        files = data["releases"].get(version, [])
        result.update(
            latest=latest,
            different_release=version != latest,
            inactive="Development Status :: 7 - Inactive" in info["classifiers"],
            yanked=all(f["yanked"] for f in files) if files else None,
            last_release=max(uploads, default=None),
        )
    except (OSError, ValueError, KeyError, TypeError):
        result["lookup"] = "unavailable"
    return result


def main() -> None:
    today = datetime.now(UTC).date()
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(review, pins(system(), "dev").items()))
    report = {
        "as_of": today.isoformat(),
        "python": sys.version.split()[0],
        "runtime_review": "review support now"
        if today >= date(2028, 10, 1)
        else "3.12 security support through October 2028",
        "declarations": declarations(),
        "packages": rows,
        "manual_review": [
            "license obligations and policy",
            "deprecation and maintainer activity",
            "dynamic imports, plugin and CLI use",
            "Python patch level and hosting support",
        ],
    }
    path = ROOT / "build" / "maintenance.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Advisory report:", path)
    print("Declaration review:", report["declarations"])
    for row in rows:
        if (
            row.get("different_release")
            or row.get("inactive")
            or row.get("yanked")
            or row.get("lookup")
        ):
            print(
                row["package"],
                row["version"],
                "latest:",
                row.get("latest", "lookup unavailable"),
            )


if __name__ == "__main__":
    main()
