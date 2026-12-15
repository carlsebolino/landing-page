"""Redacted evidence for the external release approver and recovery operator."""

import json
import re
import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from scripts.check import ALL_CHECKS, ROOT
from scripts.provenance import sha
from scripts.reservation import Pin, Record

REVIEW = Path("promotion-review/review.json")


def coverage(summary: Path) -> str:
    lines = summary.read_text(encoding="utf-8").splitlines()
    expected = [
        "# Shared validation",
        "",
        "| Check | Result |",
        "| --- | --- |",
        *(f"| {name} | Passed |" for name in ALL_CHECKS),
        "",
    ]
    if lines[:-1] != expected:
        raise ValueError("Incomplete or failed main checks")
    match = re.fullmatch(
        r"Coverage \*\*([0-9]{1,3}\.[0-9]{2}%)\*\* "
        r"\(([0-9]+)/([0-9]+) statements, ([0-9]+)/([0-9]+) branches\)",
        lines[-1],
    )
    if not match:
        raise ValueError("Missing coverage evidence")
    covered, total, branches, paths = map(int, match.groups()[1:])
    with (ROOT / "pyproject.toml").open("rb") as stream:
        floor = tomllib.load(stream)["tool"]["coverage"]["report"]["fail_under"]
    if (
        not total
        or covered > total
        or branches > paths
        or match[1] != f"{(covered + branches) / (total + paths):.2%}"
        or not 0 < floor <= float(match[1][:-1])
    ):
        raise ValueError("Inconsistent coverage evidence")
    return match[1]


def validation(results: Path) -> dict[str, object]:
    # Keep the isolated, standard-library-only PR gate independent of XML tooling.
    from defusedxml.ElementTree import parse  # type: ignore[import-untyped]

    summary = results / "summary.md"
    tests = results / "tests.xml"
    try:
        suite = parse(tests, forbid_dtd=True).getroot()
    except ET.ParseError as exc:
        raise ValueError("Malformed test evidence") from exc
    cases = suite.findall("testcase")
    skipped = len(suite.findall("testcase/skipped"))
    if (
        suite.tag != "testsuite"
        or len(cases) <= skipped
        or suite.get("tests") != str(len(cases))
        or suite.get("skipped") != str(skipped)
        or suite.get("failures") != "0"
        or suite.get("errors") != "0"
        or suite.findall(".//failure")
        or suite.findall(".//error")
    ):
        raise ValueError("Missing or failing test evidence")
    return {
        "passed": len(cases) - skipped,
        "skipped": skipped,
        "coverage": coverage(summary),
        "checksPassed": list(ALL_CHECKS),
        "summarySha256": sha(summary),
        "testsSha256": sha(tests),
    }


def identity(pin: Pin, state: Record) -> dict[str, str]:
    return {
        "source": pin.run.commit,
        "merge": state.merge,
        "tree": pin.run.tree,
        "devRun": pin.run.run,
        "promotion": state.promotion,
        "stagingRun": state.stage_run,
        "manifestSha256": pin.manifest,
        "zipSha256": state.digest,
        "previousProduction": state.previous,
    }


def review(results: Path, pin: Pin, state: Record) -> str:
    """Bind the protected job's evidence to the reservation before approval."""
    data = {
        **identity(pin, state),
        "pr": state.pr,
        "deadline": datetime.fromtimestamp(state.deadline, UTC).isoformat(),
        "mainValidation": validation(results),
        "staging": {"rootAndHealth": "passed", "build": pin.run.run},
    }
    path = results.parent / REVIEW
    path.parent.mkdir()
    with path.open("x", encoding="ascii") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
    return sha(path)


@contextmanager
def outcome(root: Path, pin: Pin, state: Record) -> Iterator[dict[str, str]]:
    """Keep only confirmed observations. The durable journal owns recovery."""
    report = identity(pin, state)
    report["reviewSha256"] = state.review
    report["result"] = "preflight-failed"
    with (root / "swap-outcome.json").open("x", encoding="ascii") as stream:
        try:
            yield report
            report["result"] = "verified"
        finally:
            report["finished"] = datetime.now(UTC).isoformat()
            json.dump(report, stream, indent=2, sort_keys=True)
