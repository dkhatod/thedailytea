"""The fixture lake content behind ``test_visibility_report_stability.py``.

One lake, one definition: the same ``(table, columns)`` rows are inserted forward and backward by
the stability test, so any difference between the two renders is the report's own ordering. Every
report sees rows, the tie-prone reports share their leading sort value, and the runs tie on
``started_at`` in pairs — including the newest pair, which decides "latest run" and the window
boundary.

Split from the test file when adding ``selection_runs`` rows would have grown it past its pinned
size budget.
"""

from __future__ import annotations

from typing import Any

MODAL_PARAMETERS = '{"workers": 4}'
OTHER_PARAMETERS = '{"workers": 8}'
RARE_PARAMETERS = '{"workers": 2}'

#: Runs share ``started_at`` in pairs, and the two newest share it too, so the lake has three ties
#: the reports must resolve by key alone: the 20th/newest run cuts through the (r03, r04) pair, "the
#: latest run" is (r22, r23), and the modal parameter config is 11 runs against 11.
RUN_DAYS = {f"r{i:02d}": (i + 1) // 2 for i in range(1, 22)} | {"r22": 12, "r23": 12}
RUN_IDS = sorted(RUN_DAYS)

#: A test that exists in one run only: file-budget must not follow the run the lake happens to read
#: first when the two newest runs tie on started_at.
ONLY_IN = {"r22": ("test_tie.py::test_t", 100.0)}

#: run_id -> nodeids that failed in it, with the signature they carried.
FAILURES = {
    "r03": [("test_core.py::test_a", "sig-one"), ("test_core.py::test_b", "sig-one")],
    "r04": [("test_hang2.py::test_h2", "sig-hang2")],
    "r05": [("test_core.py::test_a", "sig-one")],
    "r07": [("test_core.py::test_b", "sig-one")],
    "r09": [("test_beta.py::test_c", "sig-three"), ("test_beta.py::test_d", "sig-three")],
    "r11": [
        ("test_gamma.py::test_e", "sig-four"),
        ("test_delta.py::test_f", "sig-five"),
    ],
    # The modal parameter config is a tie, and these two fail only in the *other* one: which config
    # counts as modal decides whether they appear at all.
    "r12": [
        ("test_parameter.py::test_k1", "sig-parameter"),
        ("test_parameter2.py::test_k2", "sig-parameter2"),
    ],
}

#: nodeid -> (total_ms, max-note): 100.0 ms is shared by six tests on purpose.
NODEIDS = {
    "test_core.py::test_a": 100.0,
    "test_core.py::test_b": 100.0,
    "test_beta.py::test_c": 100.0,
    "test_beta.py::test_d": 100.0,
    "test_steady.py::test_s1": 100.0,
    "test_steady.py::test_s2": 100.0,
    "test_hang.py::test_h1": 250_000.0,
    "test_hang2.py::test_h2": 250_000.0,
    "test_reg.py::test_r1": 100.0,
    "test_reg.py::test_r2": 100.0,
    "test_gamma.py::test_e": 100.0,
    "test_delta.py::test_f": 100.0,
    "test_parameter.py::test_k1": 100.0,
    "test_parameter2.py::test_k2": 100.0,
}

#: Skips: two (stage, host, reason) buckets with the same total.
SKIPS = {
    "r03": "corpus_absent",
    "r05": "corpus_absent",
    "r06": "slow_machine",
    "r08": "slow_machine",
}

SIGNATURES = (
    ("sig-one", "norm-one", "assert a", "r03", "r07", 2),
    ("sig-three", "norm-three", "assert c", "r09", "r09", 2),
    ("sig-four", "norm-shared", "assert e", "r11", "r11", 1),
    ("sig-five", "norm-shared", "assert f", "r11", "r11", 1),
    ("sig-parameter", "norm-parameter", "assert k1", "r12", "r12", 1),
    ("sig-parameter2", "norm-parameter2", "assert k2", "r12", "r12", 1),
    ("sig-hang2", "norm-hang2", "assert h2", "r04", "r04", 1),
)


def _parameters(run_id: str) -> str:
    """11 runs on each of two configs, one run on a third: a real modal tie."""
    index = int(run_id[1:])
    if run_id == "r23":
        return RARE_PARAMETERS
    return OTHER_PARAMETERS if index % 2 == 0 else MODAL_PARAMETERS


def rows() -> list[tuple[str, dict[str, Any]]]:
    """The lake's content, as (table, named columns) — one definition, two orders."""
    rows: list[tuple[str, dict[str, Any]]] = []
    for run_id in RUN_IDS:
        day = RUN_DAYS[run_id]
        started = f"2026-01-{day:02d}T09:00:00"
        failed = len(FAILURES.get(run_id, []))
        rows.append(
            (
                "runs",
                {
                    "run_id": run_id,
                    "started_at": started,
                    "finished_at": None if run_id == "r22" else f"2026-01-{day:02d}T09:05:00",
                    "stage": "alone" if run_id == "r21" else "suite",
                    "exit_code": 1 if failed else 0,
                    "verdict": "unknown" if run_id == "r22" else "trustworthy",
                    "passed": len(NODEIDS) - failed + (run_id in ONLY_IN),
                    "failed": failed,
                    "skipped": 1 if run_id in SKIPS else 0,
                    "xfail": 0,
                    "host": "mac",
                },
            )
        )
        rows.append(
            (
                "env_snapshots",
                {
                    "run_id": run_id,
                    "python_version": "3.13.0",
                    # Two pillow versions so the env report has two buckets.
                    "pillow_version": "10.0" if day % 2 else "11.0",
                    "platform": "macos",
                    "corpus_present": day % 3 != 0,
                    "model_files_present": True,
                    # Two configs at 11 runs each: the modal config is a tie, so which runs count as
                    # "nonmodal" must not be luck.
                    "parameters": _parameters(run_id),
                    "extra": "{}",
                },
            )
        )
        # Paired runs share a sha: the ledger has one row per sha, so a pair also ties on
        # last_started_at.
        rows.append(
            (
                "git_snapshots",
                {
                    "run_id": run_id,
                    "sha": f"sha{day:02d}deadbeef",
                    "branch": "main",
                    "dirty": False,
                    "subject": f"change {day}",
                    "committed_at": f"2026-01-{day:02d}T08:00:00",
                },
            )
        )
        failures = dict(FAILURES.get(run_id, []))
        if run_id in ONLY_IN:
            only_nodeid, only_ms = ONLY_IN[run_id]
            rows.append(
                (
                    "test_results",
                    {
                        "run_id": run_id,
                        "nodeid": only_nodeid,
                        "file": only_nodeid.split("::")[0],
                        "line": 1,
                        "outcome": "passed",
                        "reason_code": "ok",
                        "signature": None,
                        "total_ms": int(only_ms),
                        "attempt": 1,
                        "skip_reason": None,
                    },
                )
            )
        for nodeid, total_ms in NODEIDS.items():
            if nodeid in failures:
                outcome, signature = "failed", failures[nodeid]
            elif run_id in SKIPS and nodeid == "test_steady.py::test_s1":
                outcome, signature = "skipped", None
            else:
                outcome, signature = "passed", None
            # The one regression the report must find, and it lives in the newest run only: which
            # run is "latest" is decided by a tiebreak.
            if run_id == "r23" and nodeid in ("test_reg.py::test_r1", "test_reg.py::test_r2"):
                total_ms = 1000.0
            rows.append(
                (
                    "test_results",
                    {
                        "run_id": run_id,
                        "nodeid": nodeid,
                        "file": nodeid.split("::")[0],
                        "line": 1,
                        "outcome": outcome,
                        "reason_code": "assertion" if outcome == "failed" else "ok",
                        "signature": signature,
                        "total_ms": int(total_ms),
                        "attempt": 1,
                        "skip_reason": SKIPS.get(run_id) if outcome == "skipped" else None,
                    },
                )
            )
    for signature, normalized, sample, first, last, seen in SIGNATURES:
        rows.append(
            (
                "signatures",
                {
                    "signature": signature,
                    "normalized": normalized,
                    "sample": sample,
                    "first_run": first,
                    "last_run": last,
                    "seen_count": seen,
                },
            )
        )
    # Two stages with equal span counts and equal outcome breakdowns: the cache report's aggregate
    # order is the only thing that can separate them.
    for job_id, ended, stage, duration, outcome in (
        ("job1", 1000, "cache", 30, "hit"),
        ("job1", 2000, "cache", 900, "miss"),
        ("job2", 3000, "cache-warm", 35, "hit"),
        ("job2", 4000, "cache-warm", 950, "miss"),
        ("job3", 5000, "collect", 120, "ok"),
        ("job3", 6000, "collect", 130, "ok"),
    ):
        rows.append(
            (
                "spans",
                {
                    "job_id": job_id,
                    "stage": stage,
                    "duration_ms": duration,
                    "outcome": outcome,
                    "source_id": "src1",
                    "ended_unix_ms": ended,
                },
            )
        )
    # Two compose jobs with equal family counts: the families tie on n (the leading column).
    for job_id, ended, base in (("job7", 7000, 500), ("job8", 8000, 400)):
        rows.append(
            (
                "spans",
                {
                    "job_id": job_id,
                    "stage": "compose",
                    "duration_ms": base * 2,
                    "outcome": "ok",
                    "source_id": "",
                    "ended_unix_ms": ended,
                },
            )
        )
        for stage, duration in (("compose.templates", base), ("compose.facts", 100)):
            rows.append(
                (
                    "spans",
                    {
                        "job_id": job_id,
                        "stage": stage,
                        "duration_ms": duration,
                        "outcome": "ok",
                        "source_id": "",
                        "ended_unix_ms": ended + 1,
                    },
                )
            )
    # /a under two methods with identical numbers, /b slow, /c identical to /a POST: route alone is
    # not a row identity.
    for route, method, duration, queries, base in (
        ("/a", "GET", 100.0, 12, 1000),
        ("/a", "POST", 100.0, 12, 2000),
        ("/b", "GET", 400.0, 1, 3000),
        ("/c", "GET", 100.0, 12, 4000),
    ):
        for i in range(3):
            rows.append(
                (
                    "product_spans",
                    {
                        "span_id": f"{route}-{method}-{i}",
                        "method": method,
                        "route": route,
                        "status": 200,
                        "duration_ms": duration,
                        "query_count": queries,
                        "rows_returned": 1,
                        "response_bytes": 10,
                        "ended_unix_ms": base + i,
                    },
                )
            )
    for route, method, source_file in (
        ("/a", "GET", "backend/app/x.py"),
        ("/a", "POST", "backend/app/y.py"),
        ("/b", "GET", "backend/app/x.py"),
        ("/c", "GET", "backend/app/z.py"),
    ):
        rows.append(
            ("route_owners", {"route": route, "method": method, "source_file": source_file})
        )
    # x.py is covered, y.py and z.py are not: two blind spots, equal traffic.
    rows.append(
        (
            "coverage_runs",
            {
                "run_id": "r22",
                "ok": True,
                "collected_at": "2026-01-11T10:00:00",
                "runner": "pytest",
            },
        )
    )
    for nodeid, source_file, line_ranges in (
        ("test_core.py::test_a", "backend/app/x.py", [1, 3, 5, 7]),
        ("test_core.py::test_b", "backend/app/x.py", [2, 4]),
    ):
        rows.append(
            (
                "test_coverage",
                {
                    "run_id": "r22",
                    "nodeid": nodeid,
                    "source_file": source_file,
                    "line_ranges": line_ranges,
                    "runner": "pytest",
                },
            )
        )
    # Equal churn and equal (zero) coverage: equal risk, tie only.
    for source_file in ("backend/app/w.py", "backend/app/v.py"):
        rows.append(
            (
                "file_churn",
                {"source_file": source_file, "commits": 2, "last_sha": "sha11", "last_at": None},
            )
        )
    for surface, name, invoked_at in (
        ("report", "slow", "2026-01-11T09:30:00"),
        ("report", "flakes", "2026-01-11T09:30:00"),
        ("route", "digest", None),
    ):
        rows.append(
            (
                "report_usage",
                {"invoked_at": invoked_at, "surface": surface, "name": name, "via": "cli"},
            )
        )
    # Two selection rows tied on created_at, over files the runs actually executed: the
    # selection-cost report sorts newest first and must break the tie on run_id, not row order.
    for run_id, selected_files in (
        ("r23", ["test_reg.py", "test_core.py"]),
        ("r22", ["test_core.py"]),
    ):
        rows.append(
            (
                "selection_runs",
                {
                    "run_id": run_id,
                    "pr": "local",
                    "base_sha": "sha11deadbeef",
                    "head_sha": "sha12deadbeef",
                    "selected_nodeids": selected_files,
                    "reasons": [f"new-test:{name}" for name in selected_files],
                    "changed_files": ["backend/app/x.py"],
                    "mode": "verify-changed:selected",
                    "escaped_nodeids": None,
                    "escaped_signatures": None,
                    "created_at": "2026-01-12T10:00:00",
                },
            )
        )
    return rows
