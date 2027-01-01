"""The visible evaluation loop: `make eval` — scorecard, bottleneck leaderboard, 10x ladder.

One command answers "where does the reader's wait go, and how far are we from 10x?": it runs the
compose bench (scripts/probes/compose_bench.py, frozen re-dated pool, 1 warm-up + 5 issues unless
`--fast`), reads the telemetry dir's worker spans for the grab / warm-build / source rows, and
prints every row the data file `harness/perf/journeys.toml` declares. `--record` writes the
committed snapshot `harness/perf/eval.json`; `--json` prints the same document for tools.

Exit: 0 the scorecard printed (a row may be NOT MEASURED, and says why) · 2 NOT MEASURED (the
bench or its pool was absent and nothing could be read).

What it cannot see: the browser→SvelteKit wall, a first-edition job no telemetry dir holds, and
any row the registry does not declare — the lake's real jobs are read only through the spans
already written to the telemetry dir (run one with telemetry on to measure grab / warm-build).
"""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
for _path in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "probes")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import eval_render  # noqa: E402  # pyrefly: ignore[missing-import] - sibling
import eval_sources  # noqa: E402  # pyrefly: ignore[missing-import] - sibling probe module

BENCH_SCRIPT = ROOT / "scripts" / "probes" / "compose_bench.py"
BENCH_OUT = ROOT / "harness-local" / "performance" / "bench"
SLOW_N = 5


class Refusal(Exception):
    """Nothing could be measured: the CLI prints NOT MEASURED and exits 2."""


def _git_commit() -> str:
    from harness.core import proc

    done = proc.run(("git", "rev-parse", "HEAD"), cwd=ROOT, timeout=10)
    return str(done.stdout).strip() if done.code == 0 else ""


def _command(argv: Sequence[str]) -> str:
    tail = f' ARGS="{shlex.join(argv)}"' if argv else ""
    return f"make eval{tail}"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="eval.py", description=__doc__.splitlines()[0])
    parser.add_argument("--fast", action="store_true", help="1 warm-up + 1 issue (inner loop)")
    parser.add_argument("--record", action="store_true", help="write harness/perf/eval.json")
    parser.add_argument("--json", action="store_true", help="print the snapshot JSON only")
    parser.add_argument("--bench-json", type=Path, default=None, help="reuse a bench JSON run")
    parser.add_argument(
        "--perf-dir",
        type=Path,
        default=eval_sources.DEFAULT_PERF_DIR,
        help="telemetry dir whose spans give grab / warm-build (default harness-local/performance)",
    )
    parser.add_argument(
        "--journey-json",
        type=Path,
        default=eval_sources.PROBE_SAMPLES,
        help="browser probe samples for browser_journey rows (default the shared evidence dir)",
    )
    parser.add_argument(
        "--rss-json",
        type=Path,
        default=None,
        help="per-frame fresh-process RSS JSON (tdt.perf.per_frame_rss.v1) for rss_mb",
    )
    parser.add_argument("--label", default=None, help="bench run label (default eval / eval-fast)")
    parser.add_argument("--n", type=int, default=None, help="measured issues (default 5; --fast 1)")
    return parser


def _run_bench(args: argparse.Namespace) -> Path:
    label = args.label or ("eval-fast" if args.fast else "eval")
    n = args.n if args.n is not None else (1 if args.fast else SLOW_N)
    warmup = 1
    args_out = BENCH_OUT
    cmd = [
        sys.executable,
        str(BENCH_SCRIPT),
        "--label",
        label,
        "--n",
        str(n),
        "--warmup",
        str(warmup),
        "--out",
        str(args_out),
    ]
    from harness.core import proc

    done = proc.run(tuple(cmd), cwd=ROOT, timeout=900)
    if done.code != 0:
        tail = (done.stderr or done.stdout).strip().splitlines()[-3:]
        raise Refusal("compose bench failed: " + " | ".join(tail))
    return args_out / f"{label}.json"


def _load_bench(args: argparse.Namespace) -> tuple[dict[str, Any], str]:
    path = args.bench_json if args.bench_json is not None else _run_bench(args)
    doc = eval_sources.load_json(path)
    if doc is None:
        raise Refusal(f"no readable bench JSON at {path} — run `make bench` first")
    if not isinstance(doc.get("compose_p50_ms"), (int, float)):
        raise Refusal(f"{path} carries no compose_p50_ms — NOT MEASURED")
    return doc, str(path)


def _temp_pin(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Self-baseline before the first pin exists: the scorecard still reads x1.00 and x10x."""
    scored = eval_sources.share_and_status(rows, None, 1.0)
    journeys = {
        row["pin"]: row.get("p50_ms")
        for row in scored
        if row["kind"] == "journey"
        and row["pin"]
        and row["measured"]
        and row.get("unit", "ms") == "ms"
    }
    bytes_pins = {
        row["pin"]: row.get(f"p50_{row.get('unit', 'ms')}")
        for row in scored
        if row["kind"] == "journey" and row["pin"] and row.get("unit", "ms") == "bytes"
    }
    shares = {
        row["pin"]: row.get("share_pct")
        for row in scored
        if row["kind"] == "family" and row["pin"] and row["measured"]
    }
    return {"journeys": journeys, "bytes": bytes_pins, "family_share_pct": shares}


def _write_json(path: Path, doc: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run(args: argparse.Namespace, argv: Sequence[str]) -> int:
    if args.record and args.fast:
        raise Refusal("--fast cannot be recorded: a pin needs n >= 5 issues")
    bench, bench_path = _load_bench(args)
    registry = eval_sources.load_registry()
    spans = eval_sources.Spans(
        eval_sources.read_spans(args.perf_dir),
        eval_sources.read_product_spans(args.perf_dir),
        journeys=eval_sources.read_browser_journeys(args.journey_json),
        web=eval_sources.read_web_spans(args.perf_dir),
    )
    measured = eval_sources.measure(registry["row"], bench, spans)
    pin = eval_sources.load_json(eval_sources.PIN_JSON)
    if pin is None:
        pin = _temp_pin(measured)
    doc = eval_sources.snapshot(
        rows=measured,
        bench=bench,
        registry=registry,
        pin=pin,
        commit=_git_commit(),
        command=_command(argv),
        rss_mb=eval_sources.read_rss_mb(args.rss_json),
    )
    doc["bench"]["path"] = bench_path
    if args.record:
        _write_json(eval_sources.EVAL_JSON, doc)
    if args.json:
        print(json.dumps(doc, indent=2, sort_keys=True))
        return 0
    eval_render.print_scorecard(doc)
    eval_render.print_leaderboard(doc)
    eval_render.print_ladder(doc)
    if args.record:
        recorded = eval_sources.EVAL_JSON
        try:
            shown = recorded.relative_to(ROOT)
        except ValueError:
            shown = recorded
        print(f"\nrecorded {shown}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(list(argv) if argv is not None else None)
    raw = list(sys.argv[1:] if argv is None else argv)
    try:
        return run(args, raw)
    except Refusal as exc:
        print(f"eval: exit 2 — NOT MEASURED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
