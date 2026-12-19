"""Public `observe run` / `observe show` interface."""

from __future__ import annotations

import json
import shutil
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

from .common import digest_bytes, read_json
from .home import run_root
from .provenance import lake_path_text, nothing_measured
from .render_markdown import render_for_run as render_for
from .resume import resume_main  # the killed-run reader: stdlib + .common only
from .run_completion import stale_ok_line
from .run_core import USAGE
from .run_core import run_command as core_run_command
from .summary import build_summary, with_staleness


def _auto_ingest() -> None:
    """Default lake upkeep after an observed run: incremental and fail-soft.

    The just-finished run is the only new input (the ingest index makes
    everything else a no-op), spans sync by watermark and old runs prune by
    the standing retention policy. Churn rides along on its own throttle (see
    `_churn_best_effort`). A lake failure warns on stderr but never changes
    the observed run's exit code — the run's verdict is the runner's.
    """
    try:
        from .lake import connect, ingest_all_pending, prune_lake, sync_spans
        from .lake_receipts import ingest_receipts

        ingest_all_pending()
        conn = connect()
        try:
            receipts = ingest_receipts(conn)
            sync_spans(conn)
            prune_lake(conn)
        finally:
            conn.close()
    except Exception as exc:
        print(f"observer warning: lake ingest skipped: {exc}", file=sys.stderr)
    else:
        if receipts:
            # Not silent: a receipt folded here is a run the lake can now show `verdict`.
            print(f"observer: {receipts} receipt(s) folded into the lake", file=sys.stderr)
    _churn_best_effort()


def _churn_best_effort() -> None:
    """Refresh `file_churn` without ever failing the command that asked.

    Churn is a convenience view over one `git log` (throttled inside the lake,
    so most calls are a no-op): a nightly run refreshes it, an interactive
    observed run usually finds it fresh. No git and a locked lake are both
    warnings — the run's verdict and the ingest's exit code are not churn's.
    """
    try:
        from .lake import ingest_churn

        ingest_churn()
    except Exception as exc:
        print(f"observer warning: churn refresh skipped: {exc}", file=sys.stderr)


def _record_usage(surface: str, name: str) -> None:
    """Best-effort report_usage telemetry at a dispatch choke point.

    The lake is imported here, at dispatch time only, so `observe run`
    startup never pays for (or risks) the lake import graph (the
    cli_split startup-isolation tests). Recording must never fail the
    command it observes: every failure — import, missing/locked/corrupt
    lake — is swallowed; lake.record_report_usage itself never raises.
    """
    with suppress(Exception):
        from .lake import record_report_usage

        record_report_usage(surface, name, via="cli")


def run_command(args: list[str]) -> int:
    """Dispatch an execution to the runner-neutral lifecycle, then lake it."""
    rc = core_run_command(args)
    _auto_ingest()
    return rc


def _check_markdown(summary: dict[str, Any], run_path: Path) -> dict[str, Any]:
    """The human artifact is a claim: compare it, never repair it."""
    markdown = run_path / "summary.md"
    observed = markdown.read_text(encoding="utf-8") if markdown.is_file() else None
    version = str((summary.get("renderer") or {}).get("version") or "1")
    try:
        manifest = json.loads((run_path / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    published_version = str((manifest.get("renderer") or {}).get("version") or "1")
    vitest = manifest.get("runner") == "vitest"
    if published_version not in ({"1", "2", "3"} if vitest else {"1", "2"}):
        # The manifest is the authority; an unsupported version is never
        # rendered, whatever a derived summary claims.
        version = published_version
        summary = dict(
            summary,
            verdict="unknown",
            issues=sorted(set(summary.get("issues", [])) | {"renderer_unsupported"}),
        )
    binding: dict[str, Any] = {
        "status": "ok",
        "observed_sha256": digest_bytes(observed.encode("utf-8")) if observed is not None else None,
        "expected_sha256": None,
        "renderer_version": version,
    }
    if version not in ({"1", "2", "3"} if vitest else {"1", "2"}):
        binding["status"] = "unsupported"
        return dict(summary, summary_md=binding)
    expected = render_for(summary, run_path)
    binding["expected_sha256"] = digest_bytes(expected.encode("utf-8"))
    if observed != expected:
        counts = dict(summary.get("counts", {}))
        counts["unknown"] = 1
        binding["status"] = "mismatch"
        summary = dict(
            summary,
            verdict="unknown",
            issues=sorted(set(summary.get("issues", [])) | {"summary_md_mismatch"}),
            counts=counts,
        )
    return dict(summary, summary_md=binding)


def show_command(args: list[str]) -> int:
    as_json = "--json" in args
    refs = [arg for arg in args if arg != "--json"]
    if len(refs) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    reference = refs[0]
    if reference == "current":
        pointer = run_root() / "CURRENT"
        if not pointer.is_file():
            print("observer error: no CURRENT run", file=sys.stderr)
            return 2
        reference = pointer.read_text(encoding="utf-8").strip()
    if not reference or any(char not in "0123456789abcdefT-_" for char in reference):
        print("observer error: invalid run id", file=sys.stderr)
        return 2
    run_path = run_root() / reference
    if not run_path.is_dir():
        print(f"observer error: unknown run {reference}", file=sys.stderr)
        return 2
    try:
        manifest = read_json(run_path / "manifest.json")
    except (OSError, ValueError):
        manifest = {}
    runner = manifest.get("runner")
    if runner == "playwright":
        reason = {
            "kind": "manifest",
            "code": "runner_unavailable",
            "params": {"runner": runner},
        }
        print(json.dumps({"reason": reason}), file=sys.stderr)
        return 2
    summary = with_staleness(
        build_summary(run_path, cwd=Path.cwd(), require_published=True),
        run_path,
        cwd=Path.cwd(),
    )
    summary = _check_markdown(summary, run_path)
    if as_json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    elif summary.get("summary_md", {}).get("status") == "unsupported":
        sys.stdout.write("UNSUPPORTED RENDERER: no summary rendered\n")
    else:
        # Who ended it, in one line above the frozen v2 row (which stays byte-identical).
        if summary.get("killer_line"):
            sys.stdout.write(str(summary["killer_line"]) + "\n")
        sys.stdout.write(render_for(summary, run_path))
    return 0


# Metric row names emitted by the error-budget report (reports_sql/budget.py).
# --strict-metric is scoped strict for that report only: no other report
# carries a metric column with BREACH verdicts today.
_ERROR_BUDGET_METRICS = ("flake_rate", "failure_rate", "duration_drift")


def _report_command(args: list[str]) -> int:
    from .reports import REPORTS, has_breach, has_refusal, list_reports, run_report

    if args == ["--list"]:
        sys.stdout.write(list_reports())
        return 0
    params: dict[str, int] = {}
    names = []
    strict = False
    strict_metrics: list[str] | None = None
    # Deferred until after rendering: a valid report still prints before
    # the rc 2, mirroring --strict's render-first-then-exit shape.
    strict_metric_error: str | None = None
    i = 0
    flag_map = {
        "--limit": "limit",
        "--runs-window": "runs_window",
        "--threshold-ms": "threshold_ms",
    }
    while i < len(args):
        arg = args[i]
        if arg == "--strict":
            strict = True
            i += 1
        elif arg == "--strict-metric":
            if i + 1 >= len(args):
                strict_metric_error = "--strict-metric requires a value "
                "(comma-separated metric names)"
                if strict_metrics is None:
                    strict_metrics = []
                i += 1
            else:
                # The next token is this flag's value (a csv of metric
                # names), consumed as a value — never as the report name.
                # Repeated flags accumulate.
                values = [v.strip() for v in args[i + 1].split(",")]
                strict_metrics = values if strict_metrics is None else [*strict_metrics, *values]
                i += 2
        elif arg in flag_map and i + 1 < len(args):
            try:
                params[flag_map[arg]] = int(args[i + 1])
            except ValueError:
                print(USAGE, file=sys.stderr)
                return 2
            i += 2
        else:
            names.append(arg)
            i += 1
    if len(names) != 1 or names[0] not in REPORTS:
        print(USAGE, file=sys.stderr)
        return 2
    markdown = run_report(names[0], params=params or None)
    _record_usage("report", names[0])
    sys.stdout.write(markdown)
    if has_refusal(markdown):
        # The report said its own numbers cannot be trusted (a stale index, no rows at all). That
        # is exit 2 with or without --strict: absence and a wrong number are not a pass, and a
        # caller must not be able to read a refused page as a measured one.
        print(
            f"observer error: report {names[0]} refused its own numbers (see the `trusted`"
            " column); nothing measured",
            file=sys.stderr,
        )
        return 2
    valid = ", ".join(_ERROR_BUDGET_METRICS)
    if strict_metrics is None:
        # Only error-budget emits BREACH verdicts today; --strict on other
        # reports can never fail a *breach* -- but see the gate below.
        if strict and (refusal := nothing_measured(markdown)):
            print(refusal, file=sys.stderr)
            return 2
        return 1 if strict and has_breach(markdown) else 0
    # Scoped strict. Precedence: when both --strict and --strict-metric
    # are given the metric list wins — it alone defines the breach — so
    # --strict is ignored on this path (pinned in the cli tests).
    if strict_metric_error is not None:
        print(
            f"observer error: {strict_metric_error}; valid metrics for error-budget: {valid}",
            file=sys.stderr,
        )
        return 2
    if names[0] != "error-budget":
        print(
            "observer error: --strict-metric requires a metric-bearing "
            f"report (error-budget only); got {names[0]}",
            file=sys.stderr,
        )
        return 2
    unknown = [m for m in strict_metrics if m not in _ERROR_BUDGET_METRICS]
    if unknown or not strict_metrics:
        shown = ", ".join(repr(m) for m in unknown) or "(empty)"
        print(
            f"observer error: unknown --strict-metric metric(s): {shown}; "
            f"valid metrics for error-budget: {valid}",
            file=sys.stderr,
        )
        return 2
    if refusal := nothing_measured(markdown):
        print(refusal, file=sys.stderr)
        return 2
    return 1 if has_breach(markdown, metrics=strict_metrics) else 0


def _lake_counts() -> tuple[int, int]:
    """(runs, test_results) row counts in the target lake."""
    from .lake import connect

    conn = connect()
    try:
        runs = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        results = conn.execute("SELECT COUNT(*) FROM test_results").fetchone()[0]
    finally:
        conn.close()
    return int(runs), int(results)


def _merged_line(path: Path, runs_added: int, results_added: int, conflicts: int) -> str:
    return f"merged={path} runs=+{runs_added} results=+{results_added} conflicts={conflicts}"


def _ingest_command(args: list[str]) -> int:
    from .lake import connect, ingest_all_pending, merge_lake_file, prune_lake, sync_spans
    from .lake_receipts import ingest_receipts

    source: Path | None = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--from" and source is None and i + 1 < len(args):
            source = Path(args[i + 1])
            i += 2
        elif arg.startswith("--from=") and source is None and arg[len("--from=") :]:
            source = Path(arg[len("--from=") :])
            i += 1
        else:
            print(USAGE, file=sys.stderr)
            return 2
    if source is None:
        try:
            run_ids = ingest_all_pending()
            conn = connect()
            try:
                receipts = ingest_receipts(conn)
                spans = sync_spans(conn)
                pruned = prune_lake(conn)
                # Counted, never rewritten: rows ingested before this fix keep their stored
                # `ok`, and the lake says how many of them its run record contradicts.
                stale = stale_ok_line(conn)
            finally:
                conn.close()
        except Exception as exc:  # observer must stay fail-soft and honest
            print(f"observer error: ingest failed: {exc}", file=sys.stderr)
            return 2
        print(f"ingested={len(run_ids)} receipts={receipts} spans={spans} pruned={pruned}")
        print(stale)
        print(f"_Source: {lake_path_text()}.")
        _churn_best_effort()
        return 0
    try:
        # A lake file, or the directory that holds one: the same answer either way, so the
        # second candidate is tried rather than the branch being written twice.
        for candidate in (source, source / "visibility.duckdb"):
            if candidate.is_file():
                merged = merge_lake_file(candidate)
                print(
                    _merged_line(
                        candidate,
                        merged["runs"],
                        merged["test_results"],
                        sum(merged["conflicts"].values()),
                    )
                )
                return 0
        run_dirs = (
            sorted(path.parent for path in (source / "runs").glob("*/events.jsonl"))
            if (source / "runs").is_dir()
            else []
        )
        if not run_dirs:
            print(f"observer error: no lake file or runs under {source}", file=sys.stderr)
            return 2
        before_runs, before_results = _lake_counts()
        dest_root = run_root()
        dest_root.mkdir(parents=True, exist_ok=True)
        for run_dir in run_dirs:
            shutil.copytree(run_dir, dest_root / run_dir.name, dirs_exist_ok=True)
        ingest_all_pending()
        after_runs, after_results = _lake_counts()
        print(_merged_line(source, after_runs - before_runs, after_results - before_results, 0))
        return 0
    except Exception as exc:  # observer must stay fail-soft and honest
        print(f"observer error: ingest failed: {exc}", file=sys.stderr)
        return 2
    print(f"observer error: ingest --from path not found: {source}", file=sys.stderr)
    return 2


def _affected_command(args: list[str]) -> int:
    """`observe affected`: nodeids and the honesty lines (selector_command.py).

    base: str | None = None
    head: str | None = None
    pr = "local"
    as_json = False
    record = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--json":
            as_json = True
            i += 1
        elif arg == "--record":
            record = True
            i += 1
        elif arg in ("--base", "--pr", "--head") and i + 1 < len(args):
            if arg == "--base":
                base = args[i + 1]
            elif arg == "--head":
                head = args[i + 1]
            else:
                pr = args[i + 1]
            i += 2
        elif arg.startswith("--head=") and arg[len("--head=") :]:
            head = arg[len("--head=") :]
            i += 1
        else:
            print(USAGE, file=sys.stderr)
            return 2
    if base is None:
        print(USAGE, file=sys.stderr)
        return 2
    root = Path.cwd()
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if top.returncode == 0 and top.stdout.strip():
        root = Path(top.stdout.strip())
    conn = connect(read_only=not record)
    try:
        selection = select_tests(conn, base, head_sha=head, root=root)
        if record:
            record_selection(conn, selection, pr)
    except Exception as exc:
        print(f"observer error: affected failed: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()
    if not selection.changed_files:
        warning = dirty_tree_warning(root, base, selection.head)
        if warning:
            print(warning, file=sys.stderr)
    if as_json:
        print(
            json.dumps(
                {
                    "lake": lake_path_text(),
                    "mode": selection.mode,
                    "base": selection.base,
                    "head": selection.head,
                    "changed_files": selection.changed_files,
                    "selected": [
                        {"nodeid": nid, "reasons": selection.selected[nid]}
                        for nid in selection.nodeids()
                    ],
                    "uncovered_changed": selection.uncovered_changed,
                    "stats": selection.stats,
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        # Plain mode stays pipeable on stdout; the honesty line goes to stderr so a
        # degraded (fallback/stale) selection cannot pass as coverage-backed when piped.
        # `run_completion.source_line` owns it: one fact, one printer.
        print(source_line(lake_path_text(), selection), file=sys.stderr)
        for nid in selection.nodeids():
            print(nid)
    _record_usage("affected", "affected")
    return 0
    One verb's contract lives in its own module, so this table stays a table;
    the import is lazy like every handler's, and usage telemetry is recorded
    here at the dispatch choke point rather than in the command.
    """
    from .selector_command import affected_command

    code = affected_command(args, USAGE)
    if code == 0:
        _record_usage("affected", "affected")
    return code


def _sql_command(args: list[str]) -> int:
    from .reports import sql_result

    if len(args) == 1:
        # The code comes from the branch that knows whether the lake answered
        # (reports.sql_result), never from re-reading the rendered body: nothing
        # measured must not carry a success code, or `|| fail` reads green.
        output, code = sql_result(args[0])
        _record_usage("sql", "sql")
        sys.stdout.write(output)
        return code
    print(USAGE, file=sys.stderr)
    return 2


# Command registry: a new subcommand is one entry here (handler takes argv
# tail, returns exit code). Lazy imports stay inside handlers so `observe run`
# startup never pays for the lake/reports import graph.
def _mttc_command(args: list[str]) -> int:
    # The verb owns the four states; `observe report mttc` renders the same page
    # without a verdict (mttc.py's docstring owns the codes).
    from .mttc import main as mttc_main

    code = mttc_main(args)
    _record_usage("report", "mttc")
    return code


def _attribute_command(args: list[str]) -> int:
    from .mttc import attribute

    return attribute(args)


COMMANDS = {
    "run": run_command,
    "show": show_command,
    "resume": resume_main,
    "report": _report_command,
    "sql": _sql_command,
    "ingest": _ingest_command,
    "affected": _affected_command,
    "mttc": _mttc_command,
    "attribute": _attribute_command,
}


def _route_fallback(argv: list[str]) -> int:
    """Dispatch agent-loop routes; the contract lives in `routes.dispatch`.

    New routes scaffold themselves: appending one ROUTES entry in agentloop
    makes `observe <name>` work here. The import is lazy so core commands
    never pay for the agent-loop/reports import graph.
    """
    from .routes import dispatch

    return dispatch(argv, USAGE)


def main(argv: list[str]) -> int:
    if not argv:
        print(USAGE, file=sys.stderr)
        return 2
    handler = COMMANDS.get(argv[0])
    if handler is not None:
        return handler(argv[1:])
    return _route_fallback(argv)
