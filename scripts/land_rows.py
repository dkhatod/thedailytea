"""The landing floor's read of the observed truth run: its id, its counts, its tree.

`land_check.py::run_suite` runs `observe run land-suite` and must certify the receipt from what
the observer recorded, never from a parsed log: the run id the observer publishes to the
caller's private file (`published_run_id`), and the `runs` row joined to its `git_snapshots`
row (`run_row`). Both are read-only, fail-soft (`None` when a row is missing, never a crash),
and re-exported from `land_check.py` where `run_suite` and its tests read them.
`skipped_rows` is the fail-closed non-xfail skip read routed to `skip_guard.corpus_skipped`;
`write_precheck`/`read_precheck` own `evidence/precheck_obligations.json` tied to the tree
digest; `receipt_refusal` derives required statuses and never trusts per-status blocking flags.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from land_suite_config import (  # noqa: E402  # pyrefly: ignore[missing-import]
    CORPUS_DIR,
    CORPUS_RECEIPT,
    corpus_present,
)

EVIDENCE = ".cache/land/precheck_obligations.json"
EVIDENCE_WRITER = "scripts/land_precheck.py"
PRECHECK_PREFIX = "land-precheck:"


def _unique_pairs(pairs: Sequence[tuple[str, Any]]) -> dict[str, Any]:
    """One JSON object with duplicate keys refused instead of silently last-wins."""
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate key {key!r}")
        out[key] = value
    return out


def unique_json(path: Path) -> Any:
    """Parse one JSON file refusing duplicate object keys."""
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)


def precheck_anchor(root: Path) -> str:
    """The sha256 of `evidence/precheck_obligations.json` bytes, or empty when unreadable."""
    try:
        return hashlib.sha256((root / EVIDENCE).read_bytes()).hexdigest()
    except OSError:
        return ""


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
    try:
        path.lstat()
    except FileNotFoundError:
        if corpus_present(root):
            return (
                f"{CORPUS_RECEIPT} is missing: NOT MEASURED — the private corpus is present;"
                " run `make land-corpus` on the repo-context tree"
            )
        return ""
    except OSError as exc:
        return f"{CORPUS_RECEIPT} unreadable ({exc}): NOT MEASURED — run `make land-corpus`"
    if not path.is_file():
        return (
            f"{CORPUS_RECEIPT} is not a regular file: NOT MEASURED —"
            " run `make land-corpus` on the repo-context tree"
        )
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return f"{CORPUS_RECEIPT} unreadable ({exc}): NOT MEASURED — run `make land-corpus`"
    if not isinstance(receipt, dict) or not receipt.get("digest") or not receipt.get("sha"):
        return (
            f"{CORPUS_RECEIPT} names no digest/sha: NOT MEASURED —"
            " run `make land-corpus` on the repo-context tree"
        )
    hermeticity = receipt.get("hermeticity")
    present = hermeticity.get("present") if isinstance(hermeticity, dict) else None
    if not isinstance(present, list) or str(CORPUS_DIR) not in present:
        return (
            f"{CORPUS_RECEIPT} names no present private corpus in hermeticity: NOT MEASURED —"
            " run `make land-corpus` on the repo-context tree"
        )
    if receipt.get("digest") != digest:
        sha = str(receipt.get("sha") or "?")[:12]
        return (
            f"{CORPUS_RECEIPT} is stale (read at sha {sha}): NOT MEASURED — the tree moved since --"
            " run `make land-corpus` on the repo-context tree"
        )
    skipped = receipt.get("skipped")
    if not isinstance(skipped, int) or isinstance(skipped, bool) or skipped != 0:
        return (
            f"{CORPUS_RECEIPT} names skipped {skipped!r} instead of 0: NOT MEASURED —"
            " a green corpus receipt cannot carry a non-xfail skipped test;"
            " run `make land-corpus` on the repo-context tree"
        )
    return ""


def skipped_rows(run_id: str | None, *, strict: bool = True) -> list[dict[str, str]] | None:
    """The non-xfail skipped `test_results` rows of one observed run, or `None` fail-closed.

    No `runs` row or an unreadable lake or table is `None`, never `[]`. xfail rows
    (`reason_code == "xfail"`) are excluded; `skip_guard.corpus_skipped` owns which remaining
    rows count for the corpus obligation. Under `strict` a recorded `skipped` count that
    disagrees with the non-xfail rows is `None`; non-strict tolerates the observer's folded
    duplicate nodeid losing one row from `test_results` while the corpus is absent.
    """
    if not run_id:
        return None
    try:
        from harness.bin.tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
    except Exception:
        return None
    try:
        recorded = conn.execute("SELECT skipped FROM runs WHERE run_id = ?", [run_id]).fetchone()
        rows = conn.execute(
            "SELECT outcome, reason_code, skip_reason FROM test_results"
            " WHERE run_id = ? AND outcome = 'skipped'",
            [run_id],
        ).fetchall()
    except Exception:
        return None
    finally:
        with suppress(Exception):
            conn.close()
    if recorded is None:
        return None
    found = [
        {
            "outcome": str(outcome or ""),
            "reason_code": str(code or ""),
            "skip_reason": str(reason or ""),
        }
        for outcome, code, reason in rows
        if str(code or "") != "xfail"
    ]
    if len(found) == _count(recorded[0]) or not strict:
        return found
    return None


def skipped_reasons(run_id: str | None, *, strict: bool = True) -> list[str] | None:
    """The skip reasons of one observed run's non-xfail `test_results` rows, or `None`."""
    rows = skipped_rows(run_id, strict=strict)
    return None if rows is None else [row["skip_reason"] for row in rows]


def corpus_skipped(run_id: str | None, *, strict: bool = True) -> int | None:
    """How many non-xfail skipped rows of one observed run are corpus guards, or `None`."""
    import skip_guard  # pyrefly: ignore[missing-import] - a sibling script

    rows = skipped_rows(run_id, strict=strict)
    return None if rows is None else skip_guard.corpus_skipped(rows)


def write_precheck(root: Path, obligations: Mapping[str, Any]) -> str:
    """Write the precheck obligations block tied to this tree's content digest; return digest."""
    import land_check  # pyrefly: ignore[missing-import] - a sibling script

    digest = land_check.tree_digest(root)
    record = {
        "writer": EVIDENCE_WRITER,
        "digest": digest,
        "sha": land_check.head_sha(root),
        "when": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "obligations": dict(obligations),
    }
    path = root / EVIDENCE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return digest


def read_precheck(root: Path, expected_sha256: str | None = None) -> tuple[Mapping[str, Any], str]:
    """The current artifact's obligation statuses, or {} and the reason it cannot be consumed."""
    path = root / EVIDENCE
    if not path.is_file():
        return {}, f"{EVIDENCE} is missing"
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return {}, f"{EVIDENCE} is unreadable ({exc})"
    try:
        record = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except ValueError as exc:
        return {}, f"{EVIDENCE} is unreadable ({exc})"
    if not isinstance(record, Mapping) or record.get("writer") != EVIDENCE_WRITER:
        return {}, f"{EVIDENCE} was not written by {EVIDENCE_WRITER}"
    if expected_sha256 is not None:
        got = hashlib.sha256(raw).hexdigest()
        if got != expected_sha256:
            return {}, (
                f"{EVIDENCE} is not the artifact the receipt names"
                f" (sha256 {got[:12]} != {expected_sha256[:12] or '?'})"
            )
    import land_check  # pyrefly: ignore[missing-import] - a sibling script

    digest = land_check.tree_digest(root)
    if not digest or record.get("digest") != digest:
        said = str(record.get("digest") or "?")[:12]
        return {}, f"{EVIDENCE} is stale for this tree (digest {said} != {digest[:12] or '?'})"
    block = record.get("obligations")
    statuses = block.get("statuses") if isinstance(block, Mapping) else None
    if not isinstance(statuses, Mapping) or not statuses:
        return {}, f"{EVIDENCE} carries no obligations.statuses"
    return statuses, ""


def merge_precheck(statuses: Sequence[Any], ledger: Any, root: Path) -> list[Any]:
    """Replace the deferred land-precheck rows with the current artifact's statuses or a refusal."""
    import land_obligations as lo  # pyrefly: ignore[missing-import] - a sibling script

    found, why = read_precheck(root)
    rows = {row.id: row for row in ledger.obligations}
    out: list[Any] = []
    for one in statuses:
        row = rows.get(one.id)
        if row is None or not row.invoker.startswith(PRECHECK_PREFIX):
            out.append(one)
            continue
        value = found.get(one.id)
        state = value.get("state") if isinstance(value, Mapping) else None
        if not why and isinstance(value, Mapping) and state in (lo.PASSED, lo.FAILED, lo.UNKNOWN):
            out.append(
                dataclasses.replace(
                    one,
                    state=state,
                    why=str(value.get("why") or one.why),
                    blocking=state != lo.PASSED,
                )
            )
            continue
        detail = why or f"{EVIDENCE} records no status for {row.invoker}"
        out.append(
            dataclasses.replace(
                one,
                state=lo.UNKNOWN,
                why=f"precheck evidence for {row.invoker}: {detail}",
                blocking=True,
            )
        )
    return out


def receipt_refusal(receipt: Mapping[str, Any], root: Path) -> str:
    """The refusal sentence derived from required local statuses, never receipt blocking flags."""
    import land_obligations as lo  # pyrefly: ignore[missing-import] - a sibling script

    block = receipt.get("obligations")
    if not isinstance(block, Mapping):
        return (
            f"the receipt records no obligations block for {lo.LEDGER} (every obligation UNKNOWN):"
            " run `make land-suite` on this tree"
        )
    if block.get("refusal"):
        return str(block["refusal"])
    statuses = block.get("statuses")
    if not isinstance(statuses, Mapping) or not statuses:
        return (
            "the receipt's obligations block carries no status for any obligation (every"
            " obligation UNKNOWN): run `make land-suite` on this tree"
        )
    ledger = lo.load(root)
    rows = tuple(ledger.obligations if ledger else ())
    known = {row.id for row in rows}
    missing = [row.id for row in rows if row.id not in statuses]
    if missing:
        named = ", ".join(missing[:4]) + (", ..." if len(missing) > 4 else "")
        return (
            f"the receipt's obligations block omits status for {named}:"
            " run `make land-suite` on this tree"
        )
    extra = sorted(str(key) for key in statuses if key not in known)
    if extra:
        named = ", ".join(extra[:4]) + (", ..." if len(extra) > 4 else "")
        return (
            f"the receipt's obligations block names unknown obligation id(s) {named}:"
            " a green receipt cannot carry an obligation the ledger does not name"
        )
    for key, value in statuses.items():
        state = value.get("state") if isinstance(value, Mapping) else value
        if not isinstance(value, Mapping) or state not in (lo.PASSED, lo.FAILED, lo.UNKNOWN):
            return (
                f"obligation {key!r} carries no PASSED/FAILED/UNKNOWN state ({state!r}):"
                " a green receipt cannot carry an unread obligation UNKNOWN or FAILED"
            )
        if not isinstance(value.get("blocking"), bool):
            return (
                f"obligation {key!r} carries a non-boolean blocking flag"
                f" ({value.get('blocking')!r}): a green receipt cannot carry an unread"
                " obligation UNKNOWN or FAILED"
            )
        if state == lo.FAILED:
            return (
                f"required obligation {key!r} is {state} ({value.get('why')}):"
                " a green receipt cannot carry a blocking obligation UNKNOWN or FAILED"
            )
    passed = 0
    anchor = block.get("precheck_sha256")
    found, why = read_precheck(root, anchor if isinstance(anchor, str) else "")
    for row in rows:
        if not row.invoker.startswith(PRECHECK_PREFIX):
            continue
        value = statuses[row.id]
        recorded = found.get(row.id)
        recorded_state = recorded.get("state") if isinstance(recorded, Mapping) else None
        if value.get("state") != lo.PASSED or why or recorded_state != lo.PASSED:
            detail = why or (
                f"evidence records {recorded_state!r}"
                if isinstance(recorded, Mapping)
                else f"{EVIDENCE} records no status"
            )
            return (
                f"required obligation {row.id!r} ({row.invoker}) is {value.get('state')} with"
                f" precheck evidence not PASSED ({detail}): a green receipt cannot carry a"
                " blocking obligation UNKNOWN or FAILED"
            )
        passed += 1
    derived = {
        "passed": sum(1 for value in statuses.values() if value["state"] == lo.PASSED),
        "failed": sum(1 for value in statuses.values() if value["state"] == lo.FAILED),
        "unknown": sum(1 for value in statuses.values() if value["state"] == lo.UNKNOWN),
        "blocking": sum(1 for value in statuses.values() if value["blocking"]),
        "deferred": sum(
            1
            for value in statuses.values()
            if value["state"] == lo.UNKNOWN and not value["blocking"]
        ),
    }
    summary = block.get("summary")
    if not isinstance(summary, Mapping) or any(
        summary.get(name) != count or isinstance(summary.get(name), bool)
        for name, count in derived.items()
    ):
        return (
            "the receipt's obligations summary contradicts its statuses:"
            " a green receipt cannot carry a blocking obligation UNKNOWN or FAILED"
        )
    green = derived["failed"] == 0 and derived["blocking"] == 0
    if block.get("local_green") is not green:
        return (
            "the receipt's local_green flag contradicts its statuses:"
            " a green receipt cannot carry a blocking obligation UNKNOWN or FAILED"
        )
    deferred = block.get("deferred")
    expected = [
        key
        for key, value in statuses.items()
        if value["state"] == lo.UNKNOWN and not value["blocking"]
    ]
    if (
        not isinstance(deferred, list)
        or not all(isinstance(key, str) for key in deferred)
        or len(deferred) != len(set(deferred))
        or set(deferred) != set(expected)
    ):
        return (
            "the receipt's deferred list omits, repeats or contradicts its statuses:"
            " a green receipt cannot carry a blocking obligation UNKNOWN or FAILED"
        )
    if not green or passed == 0:
        return (
            "the receipt records blocking or failed obligations despite PASSED required rows:"
            " a green receipt cannot carry a blocking obligation UNKNOWN or FAILED"
        )
    return ""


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


ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
ASSERT_TAIL = 6
ASSERT_WIDTH = 200
_E_LINE = re.compile(r"^\s*E\s+(?P<body>.+?)\s*$")
_FAILED_REASON = re.compile(r"^\s*(?:FAILED|ERROR)\s+\S+\s+-\s+(?P<body>.+?)\s*$")
_EXC_LINE = re.compile(r"^\s*[A-Za-z_][\w.]*(?:Error|Exception)\s*:\s*(?P<body>.+?)\s*$")


def assertion_lines(output: str, limit: int = ASSERT_TAIL) -> list[str]:
    """Bounded assertion/exception excerpts a red child printed, deduped and capped."""
    found: list[str] = []
    for raw in output.splitlines():
        line = ANSI.sub("", raw).strip()
        body = ""
        for pattern in (_FAILED_REASON, _E_LINE, _EXC_LINE):
            match = pattern.match(line)
            if match:
                body = str(match.groupdict().get("body") or match.group(0)).strip()
                break
        if body and body[:ASSERT_WIDTH] not in found:
            found.append(body[:ASSERT_WIDTH])
        if len(found) >= limit:
            break
    return found


def red_detail(output: str, limit: int = RED_TAIL) -> str:
    """The indented red nodeids and bounded assertion lines for a failed step row."""
    ids = red_nodeids(output, limit)
    lines = assertion_lines(output)
    return "".join(f"\n  red: {one}" for one in ids) + "".join(
        f"\n  assertion: {one}" for one in lines
    )


def code_summary(step: tuple[Ran, str]) -> tuple[int, str]:
    """A `_step` result as the `(exit code, detail)` row this floor prints."""
    ran, detail = step
    return ran.code, detail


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
            r"|no python changed|whole suite|verify-changed: (?:base|static red)"
            r"|^verify-changed: exit 2 — NOT MEASURED"
        ),
        "wall-signal": r"^wall-signal: ",
        "parity": r"\d+ (?:passed|failed)",
        "sizes": r"changed file\(s\) checked|over budget|green",
        "static-delta": r"static-delta|failing|introduced",
        "comments": r"^comments: ",
        "tip-audit": r"^tip-audit: ",
    }
    found = [line for line in lines if re.search(patterns.get(kind, r"."), line)]
    refusal = [line for line in found if line.startswith("verify-changed: exit 2 — NOT MEASURED")]
    picked = (
        refusal[-1] if refusal else (found[-1] if found else (lines[-1] if lines else "no output"))
    )
    return picked[:160]


def finish_floor(rows: Sequence[tuple[str, int, str]], base: str, root: Path) -> int:
    """Print the floor's verdict from its (name, exit, detail) rows; NOT MEASURED is named.

    A stage that ran no measurement on purpose (the absent private corpus in CI) still returns 0,
    but the closing line says how many steps were measured and names the omitted one instead of
    calling every step green. A red or blocking obligation still exits 1.
    """
    import land_obligations  # pyrefly: ignore[missing-import] - a sibling script

    exits = {name: code for name, code, _detail in rows}
    red = sum(1 for _name, code, _detail in rows if code != 0)
    blocking = land_obligations.report({f"land-check:{n}": c for n, c in exits.items()}, root)
    if red:
        print(f"land-check: red — {red} of {len(rows)} step(s) red against {base}")
        return 1
    if blocking:
        print(f"land-check: red — {blocking} blocking obligation(s) not PASSED against {base}")
        return 1
    unmeasured = [name for name, code, detail in rows if code == 0 and "NOT MEASURED" in detail]
    if unmeasured:
        print(
            f"land-check: measured green — {len(rows) - len(unmeasured)} of {len(rows)}"
            f" step(s); NOT MEASURED: {', '.join(unmeasured)} against {base}"
        )
    else:
        print(f"land-check: green — {len(rows)} of {len(rows)} step(s) green against {base}")
    return 0


def published_run_id(path: Path) -> str | None:
    """The run id `observe run` published to the caller's private file, or ``None``."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    run_id = data.get("run") if isinstance(data, dict) else None
    return run_id if isinstance(run_id, str) and run_id else None


def record_selection(
    base: str, root: Path = ROOT, run=None, python: str | None = None
) -> tuple[int, str]:
    """Record this tree's nodeid-level shadow selection with `observe affected --record`."""
    import land_check  # pyrefly: ignore[missing-import] - a sibling script
    from harness.core import proc  # pyrefly: ignore[missing-import]

    runner = proc.run if run is None else run
    head = land_check.head_sha(root, runner)
    if not head:
        return 1, "no head sha in this tree — selection not recorded"
    exe = python or sys.executable
    ran = runner(
        (
            exe,
            str(land_check.OBSERVE),
            "affected",
            "--base",
            base,
            "--head",
            head,
            "--pr",
            head,
            "--record",
            "--json",
        ),
        cwd=root,
        timeout=600,
    )
    if ran.code != 0:
        return ran.code, f"observe affected exited {ran.code} — selection not recorded"
    try:
        data = json.loads(ran.stdout)
    except ValueError:
        return 1, "observe affected printed no JSON — selection not recorded"
    selected = len(data.get("selected") or [])
    return 0, (
        f"recorded mode={data.get('mode')} · {selected} nodeid(s) at {head[:12]} (pr {head[:12]})"
    )
