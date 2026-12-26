"""Bounded red detail for a failed floor row: nodeids, assertions, static and derived checks.

Split from `land_rows.py` when its recorded budget was full; `land_rows` re-exports these names so
one import path stays. Every emitted line is bounded, sanitized and deduped: a red row names the
failing sub-check or child diagnostic without dumping a log or a secret-bearing payload.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from contextlib import suppress
from pathlib import Path

import tests_reds  # pyrefly: ignore[missing-import] - a sibling script

RED_TAIL = 12
ASSERT_TAIL = 6
ASSERT_WIDTH = 200
STATIC_WIDTH = 200
STATIC_LINE = 216
STATIC_TAIL = 2
OBSERVER_SUMMARY = re.compile(r"^summary=(\S+)/summary\.json$", re.M)
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
SECRET = re.compile(r"(?i)\b(secret|token|password|api[_-]?key|authorization)=\S+")
BEARER = re.compile(r"(?i)\bBearer\s+\S+")
ARROW = re.compile(r"^-->\s+(\S+)$")
MAKE_ERROR = re.compile(r"^make(?:\[\d+\])?: \*\*\*.*Error (\d+)$", re.M)
CENSUS = re.compile(
    r"^(?:FAILED|ERROR)\s+((?:scripts/tests/(?:test_tool_inventory|test_explain_targets)"
    r"|harness/tests/test_primitive_duplication)\.py::\S+)"
)
RUFF_SHORT = re.compile(r"^\S+:\d+:\d+:\s+[A-Z]+\d{3,4}\b")
RUFF_RULE = re.compile(r"^[A-Z]+\d{3,4}\b")
PYREFLY_SHORT = re.compile(r"^\S+\.py:\d+:\d+:\s+error:\s+")
CITATION_SUMMARY = re.compile(r"^\d+ citations name code that is not there\b")
FRESH_FINDING = re.compile(r"^\S+\.md: (?:EXPIRED — |governs \S+, which is no longer in this tree)")
SIZE_FILE = re.compile(r"^size: \S+\.(?:py|svelte): .*(?:lines, |outside every size scope)")
SIZE_SUMMARY = re.compile(r"^size: (?:\d+ file\(s\) over budget|refused|name a base|cannot split)")
COMMENTS_RED = re.compile(r"^comments: (?:\S+:\d+: unmarked comment added|[1-9]\d* unmarked)")
NOISE = (
    "observer:",
    "observer warning:",
    "make",
    "verify-changed:",
    "verify-static-changed:",
    "uv run ",
)


def _clean(line: str) -> str:
    return ANSI.sub("", line).replace("\r", "").strip()


def _bounded(text: str, width: int = STATIC_WIDTH) -> str:
    clean = BEARER.sub("Bearer ***", SECRET.sub(r"\1=***", _clean(text)))
    return clean[:width]


def _labeled(label: str, text: str) -> str:
    clean = _bounded(text)
    prefix = f"{label}: "
    if clean.startswith(prefix):
        clean = clean[len(prefix) :]
    return f"static: {label}: {clean}"[:STATIC_LINE]


def _location(lines: list[str], index: int) -> str:
    for step in (1, -1, 2, -2):
        at = index + step
        if 0 <= at < len(lines):
            found = ARROW.match(lines[at])
            if found:
                return found.group(1)
    return ""


def junit_failed(path: Path, limit: int = RED_TAIL) -> list[str]:
    """`classname::name` per failing or erroring testcase in a junit report, or `[]`."""
    try:
        root = ET.parse(path).getroot()  # noqa: S314 - our own pytest wrote this junit report
    except (OSError, ET.ParseError):
        return []
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    ids: list[str] = []
    for suite in suites:
        for case in suite.iter("testcase"):
            if case.find("failure") is None and case.find("error") is None:
                continue
            said = "::".join(one for one in (case.get("classname"), case.get("name")) if one)
            if said and said not in ids:
                ids.append(said)
    return ids[:limit]


def failed_nodeids(run_id: str | None, limit: int = 12) -> list[str]:
    """The failing nodeids of one observed run's `test_results` rows, or `[]`.

    The observer captures the child's output and prints a summary line, so the `FAILED ...`
    lines `_red_nodeids` reads are not in the caller's stdout when a real observed suite reds;
    the lake rows are where the nodeids actually live. Fail-soft: a missing lake or table reads
    as no rows, never a crash.
    """
    if not run_id:
        return []
    try:
        from tools.test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
    except Exception:
        return []
    try:
        rows = conn.execute(
            "SELECT nodeid FROM test_results WHERE run_id = ? AND outcome IN ('failed', 'error')"
            " ORDER BY nodeid",
            [run_id],
        ).fetchall()
    except Exception:
        return []
    finally:
        with suppress(Exception):
            conn.close()
    ids: list[str] = []
    for (nodeid,) in rows:
        said = str(nodeid or "")
        if said and said not in ids:
            ids.append(said)
    return ids[:limit]


def red_nodeids(output: str, limit: int = RED_TAIL) -> list[str]:
    """The failing nodeids pytest printed in its short summary or the observer's local junit."""
    ids: list[str] = []
    for line in output.splitlines():
        match = re.match(r"^\s*(?:FAILED|ERROR)\s+(\S+)", line)
        if match and match.group(1) not in ids:
            ids.append(match.group(1))
    if len(ids) < limit:
        for run_dir in OBSERVER_SUMMARY.findall(output):
            if len(ids) >= limit:
                break
            with suppress(Exception):
                junit = Path(run_dir) / "native" / "pytest.xml"
                for said in junit_failed(junit, limit=limit):
                    if said not in ids:
                        ids.append(said)
    return ids[:limit]


def _census(lines: list[str], output: str) -> list[tuple[str, str]]:
    for line in lines:
        if CENSUS.match(line):
            hits = [("census tests", line)]
            assertion = tests_reds.assertion_lines(output, 1, STATIC_WIDTH)
            if assertion:
                hits.append(("census tests", f"assertion: {assertion[0]}"))
            return hits
    return []


def _doc_headings(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if ": heading removed with no replacement:" in line:
            return [("doc headings", line)]
    for line in lines:
        if line.startswith("doc-headings: ") and "heading(s) removed" in line:
            return [("doc headings", line)]
    return []


def _doc_freshness(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if FRESH_FINDING.match(line):
            return [("doc freshness", line)]
    for line in lines:
        if line.startswith("doc-freshness: ") and any(
            said in line for said in ("page(s) past", "a governed path is gone")
        ):
            return [("doc freshness", line)]
    return []


def _doc_citations(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if CITATION_SUMMARY.match(line):
            return [("doc citations", line)]
    return []


def _vocab(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if re.match(r"^RED \S+:\d+\b", line):
            return [("vocab", line)]
    return []


def _reachable(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if line.startswith("derived-source: reachable: "):
            return [("reachable", line)]
        if line.startswith("reachable: ") and " — as pinned" not in line:
            return [("reachable", line)]
        if re.match(r"^reachable-source: \d+ red\b", line):
            return [("reachable", line)]
    return []


def _ruff_check(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for index, line in enumerate(lines):
        if RUFF_SHORT.match(line):
            return [("ruff check", line)]
        if RUFF_RULE.match(line):
            where = _location(lines, index)
            return [("ruff check", f"{line} -> {where}" if where else line)]
    for line in lines:
        if re.match(r"^Found \d+ errors?\.", line):
            return [("ruff check", line)]
    return []


def _ruff_format(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if line.startswith("Would reformat:"):
            return [("ruff format", line)]
        if re.match(r"^(?:---|\+\+\+)\s+\S+\.(?:py|svelte)$", line):
            return [("ruff format", line)]
    return []


def _vulture(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if line.startswith("::error title=vulture") or line.startswith("NEW "):
            return [("vulture", line)]
    for line in lines:
        if line.startswith("vulture @60 ratchet:"):
            return [("vulture", line)]
    return []


def _pyrefly(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for index, line in enumerate(lines):
        if PYREFLY_SHORT.match(line):
            return [("pyrefly", line)]
        if line.startswith("ERROR "):
            where = _location(lines, index)
            return [("pyrefly", f"{line} -> {where}" if where else line)]
    return []


def _sizes(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if SIZE_FILE.match(line) or SIZE_SUMMARY.match(line):
            return [("sizes", line)]
    return []


def _comments(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if COMMENTS_RED.match(line):
            return [("comments", line)]
        if line.startswith("comments: ") and any(
            said in line
            for said in (
                "refuses",
                "cannot read",
                "not an object",
                "has no pin row",
                "NOT MEASURED",
            )
        ):
            return [("comments", line)]
    return []


def _contracts(lines: list[str], _output: str) -> list[tuple[str, str]]:
    for line in lines:
        if line.startswith(
            ("import-contracts: FAIL", "import-contracts: RED", "import-contracts: NOT MEASURED")
        ):
            return [("contracts", line)]
    return []


_STATIC_FINDERS = (
    _census,
    _doc_headings,
    _doc_freshness,
    _doc_citations,
    _vocab,
    _reachable,
    _ruff_check,
    _ruff_format,
    _vulture,
    _pyrefly,
    _sizes,
    _comments,
    _contracts,
)


def static_red_detail(output: str, code: int | None = None) -> list[str]:
    """At most two bounded lines naming the failing `verify-static-changed` sub-check."""
    lines = [_clean(one) for one in output.splitlines()]
    for finder in _STATIC_FINDERS:
        hits = finder(lines, output)
        if hits:
            return [_labeled(label, diagnostic) for label, diagnostic in hits][:STATIC_TAIL]
    found = MAKE_ERROR.search(ANSI.sub("", output))
    exit_code: int | str = (
        code if code is not None else (int(found.group(1)) if found else "non-zero")
    )
    last = next((line for line in reversed(lines) if line and not line.startswith(NOISE)), "")
    tail = _bounded(last) if last else "no diagnostic line"
    return [f"static: verify-static-changed exited {exit_code}: {tail}"[:STATIC_LINE]]


def derived_red_detail(output: str, limit: int = 2) -> list[str]:
    """Bounded lines naming the failing derived check command(s) behind a derived red receipt."""
    lines = [_clean(one) for one in output.splitlines()]
    failed = [line for line in lines if re.match(r"^verify-changed: derived check .*\bred\b", line)]
    red = [line for line in lines if line.startswith("verify-changed: derived red")]
    picked = [*failed, *red][:limit]
    out = [
        f"derived: {_bounded(line.removeprefix('verify-changed: '))}"[:STATIC_LINE]
        for line in picked
    ]
    return list(dict.fromkeys(out))


def red_detail(output: str, limit: int = RED_TAIL) -> str:
    """The indented red nodeids, bounded assertions, static sub-check and derived checks."""
    ids = red_nodeids(output, limit)
    lines = [f"red: {one}" for one in ids]
    lines += [
        f"assertion: {one}" for one in tests_reds.assertion_lines(output, ASSERT_TAIL, ASSERT_WIDTH)
    ]
    if "verify-changed: static red" in output:
        lines += static_red_detail(output)
    if "verify-changed: derived red" in output:
        lines += derived_red_detail(output)
    return "".join(f"\n  {one}" for one in dict.fromkeys(lines))
