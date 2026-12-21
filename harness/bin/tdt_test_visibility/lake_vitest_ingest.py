"""Vitest folding for the visibility lake: summary units -> lake rows.

Split from lake_ingest (scrubbing primitives, the events fold, the shared
one-transaction run writer) so each module carries one responsibility
under the size ceiling. Shared helpers are reached through the
lake_ingest module object at call time, so lake_ingest's registry can
import this module at the top without an import cycle.

Nightly file-level coverage (``TDT_COVERAGE_NIGHTLY=1`` parity with the
pytest collector): the observer does not wrap frontend runs yet, so the
nightly invocation is, from ``frontend/`` with the run dir as cwd context:
``vitest run --coverage --coverage.reporter=json
--coverage.reportsDirectory=<run-dir>/native/coverage``. Ingest then
reads ``native/coverage/coverage-final.json`` from the run dir.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from . import lake_ingest as _ingest
from .lake_vitest_coverage import ingest_vitest_coverage_data
from .lake_vitest_rows import _vitest_failure_excerpts, _vitest_observer_index, _vitest_rows
from .summary import build_summary, load_events


# ---------------------------------------------------------------------------
# Vitest ingestor: summary units are the source of truth; the native JSON
# is re-read only for bounded, scrubbed failure excerpts (lake-only).
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Vitest nightly coverage: aggregate coverage-final.json -> file-level rows.
# The v8/istanbul report has no per-test attribution (one entry per source
# file), so every test file in the run is credited with every covered
# source: nodeid=<test-file relpath> (== test_results.file). That over-
# selects (never under-selects); the selector expands file -> its tests.
# ---------------------------------------------------------------------------
def ingest_vitest_run(run_dir: Path, manifest: dict[str, Any], conn: Any) -> str | None:
    """Vitest ingestor: fold one run's summary units into the lake (one tx).

    Identity/outcome/duration come from ``build_summary``'s vitest branch
    (``unit_key`` -> nodeid, ``full_name_fingerprint`` -> name_fingerprint,
    ``duration_ms`` -> total_ms; phase durations are NULL). Failure
    excerpts are re-read from ``native/vitest.json`` and scrubbed here;
    the summary itself stays fingerprint-only.
    """
    events, _issues = load_events(run_dir / "events.jsonl")
    if not events and not manifest:
        return None
    published = _ingest._load_json(run_dir / "summary.json")
    snapshot = _ingest._load_json(run_dir / "snapshot.json")
    cwd = Path.cwd()
    run_id = _ingest._resolve_run_id(manifest, published, events, run_dir)
    built: dict[str, Any] | None = None
    try:
        built = build_summary(run_dir, cwd=cwd, require_published=False)
    except Exception:
        built = None
    chosen = _ingest._choose_summary(built, published)
    rows = _vitest_rows(
        built,
        _vitest_failure_excerpts(run_dir, cwd),
        cwd,
        _vitest_observer_index(run_dir, cwd),
    )
    counts = _ingest._runs_counts(chosen, rows)
    stage = _ingest._run_stage(chosen, manifest, events)
    started, finished = _ingest._run_stamps(manifest, events)
    env_row, git_row, env_extra, worktree_blobs = _ingest._env_git_rows(run_id, manifest, snapshot)
    verdict = _ingest._str_or_none(chosen.get("verdict")) or "unknown"
    _ingest._write_run_tx(
        conn,
        run_id,
        started=started,
        finished=finished,
        stage=stage,
        exit_code=_ingest._exit_code(chosen, manifest, events),
        verdict=verdict,
        counts=counts,
        host=_ingest._str_or_none(env_extra.get("hostname")),
        kill=_ingest._kill_fields(chosen, verdict, counts),
        rows=rows,
        env_row=env_row,
        git_row=git_row,
        worktree_blobs=worktree_blobs,
        signatures=_ingest._signatures_for(rows),
    )
    # Nightly file-level coverage rides along best-effort (its own tx): a
    # coverage failure never un-writes the run rows above.
    if (run_dir / "native" / "coverage" / "coverage-final.json").is_file():
        test_files = sorted({str(row["file"]) for row in rows if row.get("file")})
        try:
            ingest_vitest_coverage_data(conn, run_dir, run_id, cwd=cwd, test_files=test_files)
        except Exception as exc:
            print(
                f"visibility: vitest coverage ingest failed for {run_dir.name}: "
                f"{type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
    return run_id
