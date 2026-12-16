"""Run all gates and publish only limited test, coverage and scan information."""

import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from defusedxml.ElementTree import parse  # type: ignore[import-untyped]

from scripts.check import ALL_CHECKS, CHECKS, ROOT


def execute(name: str, raw: Path) -> int:
    args = ["scripts/check.py", name]
    if name == "coverage":
        args = [
            "-m",
            *CHECKS[name],
            f"--cov-report=xml:{raw / 'coverage.xml'}",
            f"--junitxml={raw / 'tests.xml'}",
        ]
    # Child output may contain matched secrets, assertion data or agent commands.
    return subprocess.run(  # noqa: S603
        [sys.executable, *args],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    ).returncode


def write_tests(raw: Path, output: Path) -> bool:
    cases = parse(raw / "tests.xml", forbid_dtd=True).findall(".//testcase")
    if not cases:
        raise ValueError("Missing test results")
    suite = ET.Element("testsuite", name="pytest", tests=str(len(cases)))
    counts = {"failure": 0, "error": 0, "skipped": 0}
    for index, case in enumerate(cases, 1):
        # Drop parameter values, messages, attachments, properties and all streams.
        name = case.get("name", "").partition("[")[0]
        if not re.fullmatch(r"test_\w{1,100}", name):
            name = "case"
        clean = ET.SubElement(
            suite, "testcase", classname="pytest", name=f"{name}_{index}"
        )
        for kind in counts:
            if case.find(kind) is not None:
                counts[kind] += 1
                ET.SubElement(
                    clean, kind, message=f"Run pytest locally (case {index})."
                )
    suite.set("failures", str(counts["failure"]))
    suite.set("errors", str(counts["error"]))
    suite.set("skipped", str(counts["skipped"]))
    ET.ElementTree(suite).write(output / "tests.xml", encoding="utf-8")
    return counts["failure"] == counts["error"] == 0


def coverage_summary(raw: Path) -> str:
    coverage = parse(raw / "coverage.xml", forbid_dtd=True).getroot()
    lines = int(coverage.attrib["lines-covered"])
    total = int(coverage.attrib["lines-valid"])
    branches = int(coverage.attrib["branches-covered"])
    paths = int(coverage.attrib["branches-valid"])
    if not (0 <= lines <= total and 0 <= branches <= paths and total > 0):
        raise ValueError("Invalid coverage totals")
    rate = (lines + branches) / (total + paths)
    return f"Coverage **{rate:.2%}** ({lines}/{total} statements, {branches}/{paths} branches)"


def run(output: Path) -> int:
    output.mkdir()
    summary = ["# Shared validation", "", "| Check | Result |", "| --- | --- |"]
    failed = False
    with tempfile.TemporaryDirectory() as directory:
        raw = Path(directory)
        for name in ALL_CHECKS:
            print(f"Checking {name}...", flush=True)
            try:
                status = execute(name, raw)
            except OSError:
                status = 1
            failed |= status != 0
            result = "Failed" if status else "Passed"
            print(name, result, flush=True)
            summary.append(f"| {name} | {result} |")
        summary.append("")
        try:
            failed |= not write_tests(raw, output)
        except (ET.ParseError, OSError, ValueError):
            summary.append("Test report unavailable.")
            failed = True
        try:
            summary.append(coverage_summary(raw))
        except (ET.ParseError, OSError, KeyError, ValueError):
            summary.append("Coverage report unavailable.")
            failed = True
    (output / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(run(Path(sys.argv[1])))
