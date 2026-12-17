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
import math
import shlex
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
for _path in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "probes")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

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
        help="browser probe samples for browser_journey rows (default the shared records dir)",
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
        row["pin"]: row["p50_ms"]
        for row in scored
        if row["kind"] == "journey" and row["pin"] and row["measured"]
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


def _ms(value: float | None) -> str:
    return "—" if value is None else f"{value:,.0f}"


def _unit_stat(row: Mapping[str, Any], name: str) -> str:
    unit = str(row.get("unit", "ms"))
    value = row.get(f"{name}_{unit}")
    if value is None:
        return "—"
    suffix = "ms" if unit == "ms" else ("B" if unit == "bytes" else unit)
    return f"{float(value):,.0f} {suffix}"


def _ratio(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}x"


def _print_scorecard(doc: Mapping[str, Any]) -> None:
    bench = doc.get("bench") or {}
    print(
        f"eval: pool {str(doc.get('pool_sha') or '')[:16]} · profile {doc.get('profile')}"
        f" · workers {doc.get('workers')} · n={doc.get('n')} · label {bench.get('label')}"
    )
    header = (
        f"{'row':<24}{'kind':<9}{'n':>3}  {'p50 ms/B':>10}  {'p95 ms/B':>10}  {'share %':>7}"
        f"  {'baseline':>10}  {'target':>10}  {'xbase':>6}  {'x10x':>6}  status"
    )
    print(header)
    print("-" * len(header))
    for row in doc.get("rows", []):
        share = "—" if row.get("share_pct") is None else f"{row['share_pct']:.1f}"
        unit = str(row.get("unit", "ms"))
        target = row.get("target")
        suffix = "ms" if unit == "ms" else ("B" if unit == "bytes" else unit)
        target_text = "—" if target is None else f"{float(target):,.0f} {suffix}"
        baseline_key = f"baseline_{unit}"
        baseline = row.get(baseline_key)
        baseline_text = "—" if baseline is None else f"{float(baseline):,.0f} {suffix}"
        print(
            f"{row['label']:<24}{row['kind']:<9}{row['n']:>3}  {_unit_stat(row, 'p50'):>10}"
            f"  {_unit_stat(row, 'p95'):>10}  {share:>7}  {baseline_text:>10}"
            f"  {target_text:>10}"
            f"  {_ratio(row['x_baseline']):>6}  {_ratio(row['x_10x']):>6}  {row['status']}"
        )
    for row in doc.get("rows", []):
        if not row["measured"]:
            print(f"  NOT MEASURED {row['label']}: {row['why']}")


def _print_leaderboard(doc: Mapping[str, Any]) -> None:
    measured = [row for row in doc.get("rows", []) if row["measured"]]
    measured.sort(key=lambda row: (row["p50_ms"] is None, -(row["p50_ms"] or 0.0)))
    print("\nbottleneck leaderboard (worst measured rows first):")
    for rank, row in enumerate(measured[:12], start=1):
        share = "" if row.get("share_pct") is None else f" · {row['share_pct']:.1f} % of parent"
        print(f"  {rank:>2}. {row['label']:<24} {_ms(row['p50_ms']):>9} ms{share}")


def _ladder_bar(baseline: float, current: float | None, width: int = 36) -> list[str]:
    """Two lines: the log-speedup ruler (1x 2x 5x 10x) and a tick where the reading sits."""
    two, five = round(width * math.log10(2)), round(width * math.log10(5))
    marks = {"1x": 0, "2x": two, "5x": five, "10x": width - 2}
    labels = [" "] * (width + 1)
    for text, col in marks.items():
        for offset, ch in enumerate(text):
            labels[col + offset] = ch
    bar = ["─"] * (width + 1)
    for col in (two, five, width):
        bar[col] = "┴"
    if current is None or baseline <= 0 or current <= 0:
        tick = "      (NOT MEASURED)"
    else:
        speedup = baseline / current
        col = min(width, max(0, round(width * math.log10(max(speedup, 1.0)) / math.log10(10))))
        tick = f"      ▲ now {current:,.0f} ms = {speedup:.2f}x of baseline"
    return ["".join(labels), "".join(bar), tick]


def _print_ladder(doc: Mapping[str, Any]) -> None:
    print("\n10x ladder (baseline → 2x → 5x → 10x; the tick is this reading):")
    for row in doc.get("rows", []):
        unit = str(row.get("unit", "ms"))
        base = row.get(f"baseline_{unit}")
        if row["kind"] != "journey" or not base:
            continue
        base = float(base)
        current = row.get(f"p50_{unit}")
        suffix = "ms" if unit == "ms" else ("B" if unit == "bytes" else unit)
        target = row.get("target")
        target_line = f" · target ≤ {float(target):,.0f} {suffix}" if target is not None else ""
        print(
            f"  {row['label']:<12} baseline {base:,.0f} {suffix} → 2x {base / 2:,.0f}"
            f" → 5x {base / 5:,.0f} → 10x {base / 10:,.0f} {suffix}{target_line}"
        )
        for line in _ladder_bar(base, current):
            print(f"  {'':<12} {line}")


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
    )
    doc["bench"]["path"] = bench_path
    if args.record:
        _write_json(eval_sources.EVAL_JSON, doc)
    if args.json:
        print(json.dumps(doc, indent=2, sort_keys=True))
        return 0
    _print_scorecard(doc)
    _print_leaderboard(doc)
    _print_ladder(doc)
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
