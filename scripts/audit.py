"""Block incomplete audits and findings without a reviewed, current exception."""

import json
import subprocess
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from scripts.locks import INPUTS, ROOT, lock_path, pins, system

type Finding = tuple[str, str, str]


def exceptions(path: Path, today: date) -> set[Finding]:
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise TypeError("Expected an exception list")
    allowed: set[Finding] = set()
    fields = ("package", "version", "id", "owner", "approver", "reason", "expires")
    for row in entries:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(k), str) and row[k].strip() for k in fields
        ):
            raise ValueError("Incomplete exception record")
        if row["owner"].strip().casefold() == row["approver"].strip().casefold():
            raise ValueError("Exceptions require an independent approver")
        if date.fromisoformat(row["expires"]) <= today:
            raise ValueError("Expired dependency exception")
        key = (row["package"], row["version"], row["id"])
        if key in allowed:
            raise ValueError("Duplicate dependency exception")
        allowed.add(key)
    return allowed


def scan(group: str) -> set[Finding]:
    target = system()
    expected = pins(target, group)
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pip_audit",
            "--disable-pip",
            "--require-hashes",
            "--strict",
            "--progress-spinner",
            "off",
            "-f",
            "json",
            "-r",
            str(lock_path(target, group)),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=240,
    )
    if result.returncode not in (0, 1):
        raise ValueError("Scanner failed")
    rows = json.loads(result.stdout)["dependencies"]
    found: set[Finding] = set()
    seen = {}
    for row in rows:
        name, version = row["name"], row["version"]
        if name in seen or "skip_reason" in row or not isinstance(row["vulns"], list):
            raise ValueError("Incomplete scan")
        seen[name] = version
        for item in row["vulns"]:
            found.add((name, version, item["id"]))
    if seen != expected or bool(result.returncode) != bool(found):
        raise ValueError("Scanner result does not match the lock or exit status")
    print(f"Audited {len(seen)} {group} packages.")
    return found


def audit() -> None:
    try:
        allowed = exceptions(ROOT / "audit-exceptions.json", datetime.now(UTC).date())
    except (ValueError, TypeError, OSError) as error:
        raise SystemExit(f"Invalid audit exceptions: {error}") from None
    blocked = False
    for group in INPUTS:
        try:
            findings = scan(group)
        except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired):
            print(
                f"{group}: audit incomplete. Check pip-audit and PyPI access.",
                file=sys.stderr,
            )
            blocked = True
            continue
        for key in sorted(findings):
            waived = key in allowed
            print(group, *key, "approved exception" if waived else "blocked")
            blocked |= not waived
    if blocked:
        raise SystemExit(1)


if __name__ == "__main__":
    audit()
