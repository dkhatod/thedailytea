"""The corpus-quality stage: curation tests that need the private corpus run where it exists.

The 19 Dec audit measured 35 corpus-backed curation reds in a repo-context tree while CI and
fresh clones skipped all of them. `land-corpus` refuses exit 2 NOT MEASURED when
`harness-local/corpus/real` is absent, runs every corpus-referencing file from
`land_suite_config` when it is present, refuses any non-xfail skip, reds on any red test and
writes `evidence/corpus_quality.json` only when green.
`run_checks` delegates to `corpus_step`: absent is a loud exit 0 NOT MEASURED (the CI arm); present
runs the stage and reds on a red corpus test. Split from land_check.py for its 700-line ceiling.
"""

from __future__ import annotations

import json
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import skip_guard  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from land_rows import junit_failed, red_nodeids  # noqa: E402  # pyrefly: ignore[missing-import]
from land_suite_config import (  # noqa: E402  # pyrefly: ignore[missing-import]
    CORPUS_DIR,
    CORPUS_QUALITY_FILES,
    SuiteConfigError,
    corpus_argv,
    corpus_coverage_gaps,
    corpus_present,
    suite_workers,
)
from tools.test_visibility.land_digest import (  # noqa: E402  # pyrefly: ignore[missing-import]
    CORPUS_RECEIPT,
)

NOT_MEASURED = 2
CORPUS_JUNIT = ".cache/land_corpus_junit.xml"
# why: two corpus files exceeded 300 s under load (220.7 s / 334.1 s untimed) · audit 19 Dec
CORPUS_TIMEOUT = 1800
CORPUS_WALL_FLAG_S = 600
NOT_MEASURED_LINE = (
    "NOT MEASURED — private corpus is not in this tree;"
    " the lander runs make land-corpus on the repo-context tree"
)


def _junit_root(path: Path) -> ET.Element | None:
    try:
        return ET.parse(path).getroot()  # noqa: S314 - our own pytest wrote this junit report
    except (OSError, ET.ParseError):
        return None


def _junit_counts(root: ET.Element) -> tuple[int, int, int] | None:
    """`(passed, failed, skipped)` from the junit xml, or None when it reported no tests."""
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    failures = sum(int(s.get("failures", 0)) for s in suites)
    errors = sum(int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    if not suites or tests == 0:
        return None
    return tests - failures - errors - skipped, failures + errors, skipped


def wall_flag(seconds: float) -> bool:
    """Whether a corpus run crossed the 600 s wall budget flag."""
    return seconds > CORPUS_WALL_FLAG_S


def _measure(root: Path, run, python: str | None) -> tuple[int, str, dict[str, object] | None]:
    """Run every corpus-referencing file; `(exit code, detail, receipt or None)`."""
    gaps = corpus_coverage_gaps(root)
    if gaps:
        return (
            NOT_MEASURED,
            f"NOT MEASURED: corpus stage cannot measure {len(gaps)} corpus-referencing"
            f" file(s): {', '.join(gaps)} — add them to CORPUS_QUALITY_FILES"
            " and keep them readable and parseable",
            None,
        )
    exe = python or sys.executable
    try:
        workers = suite_workers()
        junit = root / CORPUS_JUNIT
        junit.parent.mkdir(parents=True, exist_ok=True)
        argv = corpus_argv(exe, junit, workers=workers)
    except SuiteConfigError as exc:
        return NOT_MEASURED, f"NOT MEASURED: {exc}", None
    started = time.monotonic()
    ran = run(argv, cwd=root, timeout=CORPUS_TIMEOUT)
    seconds = round(time.monotonic() - started, 1)
    junit_root = _junit_root(junit)
    counts = _junit_counts(junit_root) if junit_root is not None else None
    failed_ids = red_nodeids(ran.stdout + "\n" + ran.stderr) or junit_failed(junit)
    if ran.code != 0 or (counts is not None and counts[1] != 0):
        failed = counts[1] if counts is not None else len(failed_ids)
        detail = f"red — {failed} failed test(s) in {seconds} s; no corpus receipt written"
        for one in failed_ids:
            detail += f"\n  red: {one}"
        return (ran.code or 1), detail, None
    if junit_root is None or counts is None:
        return (
            NOT_MEASURED,
            f"NOT MEASURED: pytest wrote no readable junit report at {CORPUS_JUNIT}",
            None,
        )
    refusal = skip_guard.corpus_stage_refusal(junit_root)
    if refusal:
        return NOT_MEASURED, f"NOT MEASURED: {refusal}", None
    passed, failed = counts[0], counts[1]
    skipped, xfail = skip_guard.junit_skip_counts(junit_root)
    if failed or passed <= 0:
        return (
            NOT_MEASURED,
            "NOT MEASURED: corpus stage counts are not green"
            f" (passed {passed!r}, failed {failed!r})",
            None,
        )
    import land_check  # pyrefly: ignore[missing-import] - a sibling script

    present = corpus_present(root)
    receipt: dict[str, object] = {
        "corpus": str(CORPUS_DIR),
        "files": list(CORPUS_QUALITY_FILES),
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "xfail": xfail,
        "tests": passed + failed + skipped + xfail,
        "seconds": seconds,
        "workers": workers,
        "when": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sha": land_check.head_sha(root),
        "digest": land_check.tree_digest(root),
        "hermeticity": {
            "declared": [str(CORPUS_DIR)],
            "present": [str(CORPUS_DIR)] if present else [],
            "missing": [] if present else [str(CORPUS_DIR)],
            "values": {str(CORPUS_DIR): "present" if present else "absent"},
        },
    }
    flagged = wall_flag(seconds)
    detail = f"green — {passed} passed, {skipped} skipped in {seconds} s ({workers} workers)"
    if flagged:
        detail += f"; wall flag: over {CORPUS_WALL_FLAG_S} s budget"
    receipt["wall_flag"] = flagged
    receipt["wall_budget_s"] = CORPUS_WALL_FLAG_S
    return 0, detail, receipt


def corpus_step(root: Path = ROOT, run=proc.run, python: str | None = None) -> tuple[int, str]:
    """`run_checks`'s corpus-quality step: absent corpus is exit 0 NOT MEASURED, never silent."""
    if not corpus_present(root):
        return 0, NOT_MEASURED_LINE
    code, detail, _receipt = _measure(root, run, python)
    return code, detail


def run_corpus(root: Path = ROOT, run=proc.run, python: str | None = None) -> int:
    """The `--corpus` / `make land-corpus` stage: refusal without corpus, red-capable with it."""
    if not corpus_present(root):
        print(
            "land-corpus: exit 2 — NOT MEASURED: private corpus is not in this tree"
            f" ({CORPUS_DIR} absent); the lander runs make land-corpus on the repo-context tree"
        )
        return NOT_MEASURED
    code, detail, receipt = _measure(root, run, python)
    if code != 0 or receipt is None:
        print(f"land-corpus: {detail}")
        return code if code != 0 else NOT_MEASURED
    path = root / CORPUS_RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"land-corpus: {detail}; receipt written {CORPUS_RECEIPT}")
    return 0
