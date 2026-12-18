"""Read the native JUnit report; it is the outcome authority."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class NativeCase:
    key: str
    outcome: str
    duration_ms: int
    file: str | None
    line: int | None


@dataclass(frozen=True)
class NativeReport:
    path: Path
    tests: int
    failures: int
    errors: int
    skipped: int
    xfail: int
    passed: int
    cases: tuple[NativeCase, ...]
    valid: bool


def junit_key(nodeid: str) -> str:
    """Mirror pytest's mangle_test_address for JUnit keys; a class segment folds into dots."""
    path, bracket, params = nodeid.partition("[")
    names = path.split("::")
    names[0] = re.sub(r"\.py$", "", names[0].replace("/", "."))
    names[-1] += bracket + params
    return "::".join([".".join(names[:-1]), names[-1]] if len(names) > 2 else names)


def parse_junit(path: Path) -> NativeReport:
    root = ET.parse(path).getroot()  # noqa: S314 - locally generated JUnit
    if root.tag == "testsuites":
        suites = list(root.iter("testsuite"))
    elif root.tag == "testsuite":
        suites = [root]
    else:
        raise ValueError("JUnit root is neither testsuite nor testsuites")
    if not suites:
        raise ValueError("JUnit has no testsuite")

    def total(name: str) -> int:
        values = [suite.attrib.get(name) for suite in suites]
        if any(value is None for value in values):
            return -1
        return sum(int(value) for value in values if value is not None)

    tests = total("tests")
    failures = total("failures")
    errors = total("errors")
    skipped = total("skipped")
    cases: list[NativeCase] = []
    xfail = 0
    for case in (case for suite in suites for case in suite.iter("testcase")):
        key = f"{case.attrib.get('classname', '')}::{case.attrib.get('name', '')}"
        child_tags = {child.tag for child in case}
        if "failure" in child_tags or "error" in child_tags:
            outcome = "failed"
        elif "skipped" in child_tags:
            kind = next(child.attrib.get("type", "") for child in case if child.tag == "skipped")
            outcome = "xfail" if "xfail" in kind else "skipped"
            xfail += outcome == "xfail"
        else:
            outcome = "passed"
        cases.append(
            NativeCase(
                key=key,
                outcome=outcome,
                duration_ms=int(float(case.attrib.get("time", "0")) * 1000),
                file=case.attrib.get("file"),
                line=int(case.attrib["line"]) if "line" in case.attrib else None,
            )
        )
    passed = sum(case.outcome == "passed" for case in cases)
    valid = (
        tests >= 0
        and failures >= 0
        and errors >= 0
        and skipped >= 0
        and len(cases) == tests
        and failures + errors == sum(case.outcome == "failed" for case in cases)
        and skipped == sum(case.outcome in {"skipped", "xfail"} for case in cases)
    )
    return NativeReport(
        path=path,
        tests=tests,
        failures=failures,
        errors=errors,
        skipped=skipped,
        xfail=xfail,
        passed=passed,
        cases=tuple(cases),
        valid=valid,
    )
