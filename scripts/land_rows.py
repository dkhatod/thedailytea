"""The landing floor's read of the observed truth run: its id, its counts, its tree.

`land_check.py::run_suite` runs `observe run land-suite` and must certify the receipt from what
the observer recorded, never from a parsed log: the run id the observer publishes to the
caller's private file (`published_run_id`), and the `runs` row joined to its `git_snapshots`
row (`run_row`). Both are read-only, fail-soft (`None` when a row is missing, never a crash),
and re-exported from `land_check.py` where `run_suite` and its tests read them.
"""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from contextlib import suppress
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from land_suite_config import CORPUS_DIR, CORPUS_RECEIPT  # noqa: E402  # pyrefly: ignore[missing-import]


def _count(value: object) -> int:
    """An informational count column as an int: NULL (no count recorded) reads as zero.

    `skipped` and `xfail` do not decide the verdict, so a run recorded before the column, or
    without one, reads as zero the way `xfail` always has; the receipt writes an integer.
    `passed`/`failed` stay raw: `run_suite`'s green-truth-run guard refuses a row with no
    integer there rather than reading a missing failure count as zero.
    """
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def run_row(run_id: str | None) -> dict[str, object] | None:
    """The observed run row the receipt's counts come from, or ``None`` when there is none.

    One read-only lake question (fail-soft: a missing lake or table reads as no row, never a
    crash): the counts are the observer's own for the truth run, not a parsed log or junit file.
    The row's `git_snapshots` join (`sha`, `dirty`; both ``None`` without a snapshot row) lets
    `run_suite` refuse a receipt for a tree other than the one the run measured.
    """
    if not run_id:
        return None
    try:
        from harness.bin.tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
    except Exception:
        return None
    try:
        row = conn.execute(
            "SELECT r.stage, r.exit_code, r.verdict, r.passed, r.failed, r.skipped, r.xfail,"
            " g.sha, g.dirty FROM runs r LEFT JOIN git_snapshots g ON g.run_id = r.run_id"
            " WHERE r.run_id = ?",
            [run_id],
        ).fetchone()
    except Exception:
        return None
    finally:
        with suppress(Exception):
            conn.close()
    if not row:
        return None
    stage, exit_code, verdict, passed, failed, skipped, xfail, snapshot_sha, snapshot_dirty = row
    return {
        "stage": stage,
        "exit_code": exit_code,
        "verdict": verdict,
        "passed": passed,
        "failed": failed,
        "skipped": _count(skipped),
        "xfail": _count(xfail),
        "sha": snapshot_sha,
        "dirty": snapshot_dirty,
    }


def skip_refusal(run_id: str | None) -> str:
    """The env-required skip refusal for one observed truth run's `test_results` rows, or "".

    The truth run legitimately carries whole-file private-material guards, so only the env rule
    applies here (`skip_guard.audit_rows` with no expected file list): a skip whose reason names
    a required environment variable refuses the receipt. Fail-soft: a missing lake or an
    unreadable table reads as no row to audit, never a crash.
    """
    if not run_id:
        return ""
    try:
        import skip_guard  # pyrefly: ignore[missing-import] - a sibling script
        from harness.bin.tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
    except Exception:
        return ""
    try:
        rows = conn.execute(
            "SELECT file, outcome, reason_code, skip_reason FROM test_results WHERE run_id = ?",
            [run_id],
        ).fetchall()
    except Exception:
        return ""
    finally:
        with suppress(Exception):
            conn.close()
    grouped: dict[str, list[dict[str, object]]] = {}
    for file_name, outcome, reason_code, skip_reason in rows:
        grouped.setdefault(str(file_name or ""), []).append(
            {"outcome": outcome, "reason_code": reason_code, "skip_reason": skip_reason}
        )
    return skip_guard.audit_rows(grouped).refusal


def corpus_receipt_refusal(root: Path, digest: str) -> str:
    path = root / CORPUS_RECEIPT
    if not path.is_file():
        return ""
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return f"{CORPUS_RECEIPT} unreadable ({exc}): run `make land-corpus`"
    if not isinstance(receipt, dict) or not receipt.get("digest") or not receipt.get("sha"):
        return (
            f"{CORPUS_RECEIPT} names no digest/sha:"
            " run `make land-corpus` on the repo-context tree"
        )
    hermeticity = receipt.get("hermeticity")
    present = hermeticity.get("present") if isinstance(hermeticity, dict) else None
    if not isinstance(present, list) or str(CORPUS_DIR) not in present:
        return (
            f"{CORPUS_RECEIPT} names no present private corpus in hermeticity:"
            " run `make land-corpus` on the repo-context tree"
        )
    if receipt.get("digest") != digest:
        sha = str(receipt.get("sha") or "?")[:12]
        return (
            f"{CORPUS_RECEIPT} is stale (read at sha {sha}): the tree moved since --"
            " run `make land-corpus` on the repo-context tree"
        )
    return ""


def skipped_rows(run_id: str | None) -> list[dict[str, object]]:
    """The skipped `test_results` rows of one observed run, or `[]`; one reader, fail-soft."""
    if not run_id:
        return []
    try:
        from harness.bin.tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
    except Exception:
        return []
    try:
        rows = conn.execute(
            "SELECT outcome, reason_code, skip_reason FROM test_results"
            " WHERE run_id = ? AND outcome = 'skipped'",
            [run_id],
        ).fetchall()
    except Exception:
        return []
    finally:
        with suppress(Exception):
            conn.close()
    return [
        {"outcome": outcome, "reason_code": reason_code, "skip_reason": skip_reason}
        for outcome, reason_code, skip_reason in rows
    ]


def skipped_reasons(run_id: str | None) -> list[str]:
    """The skip reasons of one observed run's `test_results` rows, or `[]`."""
    return [str(row.get("skip_reason") or "") for row in skipped_rows(run_id)]


def corpus_skipped(run_id: str | None) -> int:
    """How many skipped `test_results` rows of one observed run are corpus guards, or 0."""
    import skip_guard  # pyrefly: ignore[missing-import] - a sibling script

    return skip_guard.corpus_skipped(skipped_rows(run_id))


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
        from harness.bin.tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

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


# why: a red child prints at most this many nodeids beside its one-line summary · land_rows
RED_TAIL = 12


def red_nodeids(output: str, limit: int = RED_TAIL) -> list[str]:
    """The failing nodeids pytest printed in its short summary, ordered, deduped, capped.

    A red child only printed its one line and exit code before: the child's `FAILED ...` lines
    were captured and discarded, so a CI log named the gate and none of the tests.
    """
    ids: list[str] = []
    for line in output.splitlines():
        match = re.match(r"^\s*(?:FAILED|ERROR)\s+(\S+)", line)
        if match and match.group(1) not in ids:
            ids.append(match.group(1))
    return ids[:limit]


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


# why: the observer's ingest line is log upkeep, not a step summary (rot #15) · land_rows
OBSERVER_NOISE = ("observer:", "observer warning:")


def _summary(kind: str, ran: Ran) -> str:
    """The one line that says what a step reported, never the whole child log."""
    lines = [line.strip() for line in (ran.stdout + "\n" + ran.stderr).splitlines()]
    lines = [line for line in lines if line and not line.startswith(OBSERVER_NOISE)]
    patterns = {
        "owner-tests": (
            r"^tests: (?:\d+ passed|counts not recorded)|^verify-changed: selected \d+ of \d+"
            r"|no python changed|whole suite|verify-changed: base"
            r"|^verify-changed: exit 2 — NOT MEASURED"
        ),
        "wall-signal": r"^wall-signal: ",
        "parity": r"\d+ (?:passed|failed)",
        "sizes": r"changed file\(s\) checked|over budget|green",
        "static-delta": r"static-delta|failing|introduced",
        "tip-audit": r"^tip-audit: ",
    }
    found = [line for line in lines if re.search(patterns.get(kind, r"."), line)]
    picked = found[-1] if found else (lines[-1] if lines else "no output")
    return picked[:160]


def published_run_id(path: Path) -> str | None:
    """The run id `observe run` published to the caller's private file, or ``None``."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    run_id = data.get("run") if isinstance(data, dict) else None
    return run_id if isinstance(run_id, str) and run_id else None
