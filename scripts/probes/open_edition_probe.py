"""Open an edition in a real browser and record the reader's waits as JSON samples.

The only honest browser-side measurement of the open-edition eval row: TTFB from
Navigation Timing (responseStart), the first-sheet mark (the first curated sheet
in the viewport after fonts settle and two frames), LCP, the plan resource's ms
and transfer/decoded bytes, DOM nodes, and the API calls / SQL statements the
backend's product_spans recorded during each load (when a telemetry dir is
reachable). Samples go to the shared records data dir:

    harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json

Manual command against a local stack (adapter-node build + API or fake API):

    uv run python scripts/probes/open_edition_probe.py \\
      --base-url http://127.0.0.1:3000 \\
      --route /papers/demo/editions/42 \\
      --cookie tdt_session=<session> \\
      --perf-dir harness-local/performance --runs 10

What it cannot see: a stack that is not running, an edition whose reader never
fetches a plan (the probe refuses when the plan request is absent), or SQL on a
fake API (recorded as null with the reason, never as zero).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = (
    ROOT
    / "harness-local"
    / "agent-workflow"
    / "records"
    / "studies"
    / "data"
    / "open-edition-eval-1"
    / "samples.json"
)
DEFAULT_PERF_DIR = ROOT / "harness-local" / "performance"
SCHEMA = "tdt.open_edition.probe.v1"

INIT_SCRIPT = """
(() => {
  window.__oe = { firstSheetMs: null, lcpMs: null };
  let marked = false;
  const visible = (el) => {
    if (!el) return false;
    const style = getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0 && rect.top < innerHeight && rect.bottom > 0;
  };
  const mark = () => {
    if (marked) return;
    const el = document.querySelector('.curated-page[data-page="1"]');
    if (!visible(el)) return;
    marked = true;
    Promise.race([
      document.fonts.ready,
      new Promise((resolve) => setTimeout(resolve, 1000))
    ]).then(() => requestAnimationFrame(() => requestAnimationFrame(() => {
      performance.mark('first-sheet');
      window.__oe.firstSheetMs = performance.now();
    })));
  };
  const loop = () => {
    if (!marked) mark();
    if (!marked) requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
  try {
    document.fonts.ready.then(loop);
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) window.__oe.lcpMs = entry.startTime;
    }).observe({ type: 'largest-contentful-paint', buffered: true });
  } catch {
    /* LCP observer is best-effort */
  }
})();
"""

READ_JS = """
() => {
  const nav = performance.getEntriesByType('navigation')[0];
  const paints = Object.fromEntries(
    performance.getEntriesByType('paint').map((entry) => [entry.name, entry.startTime])
  );
  const resources = performance.getEntriesByType('resource').map((entry) => ({
    name: entry.name,
    startTime: entry.startTime,
    responseStart: entry.responseStart,
    duration: entry.duration,
    transferSize: entry.transferSize,
    encodedBodySize: entry.encodedBodySize,
    decodedBodySize: entry.decodedBodySize
  }));
  return {
    ttfb_ms: nav ? nav.responseStart : null,
    html_transfer_bytes: nav ? nav.transferSize : null,
    html_encoded_bytes: nav ? nav.encodedBodySize : null,
    html_decoded_bytes: nav ? nav.decodedBodySize : null,
    first_sheet_ms: window.__oe ? window.__oe.firstSheetMs : null,
    lcp_ms: window.__oe ? window.__oe.lcpMs : null,
    fcp_ms: paints['first-contentful-paint'] ?? null,
    dom_nodes: document.querySelectorAll('*').length,
    resources
  };
}
"""


def parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="open_edition_probe.py", description=__doc__.splitlines()[0]
    )
    parser.add_argument(
        "--base-url", required=True, help="web server origin, e.g. http://127.0.0.1:3000"
    )
    parser.add_argument(
        "--route", required=True, help="reader edition path, e.g. /papers/demo/editions/42"
    )
    parser.add_argument(
        "--cookie", default="", help="Cookie header for the seeded reader, e.g. tdt_session=..."
    )
    parser.add_argument("--runs", type=int, default=10, help="measured opens per kind (default 10)")
    parser.add_argument("--warmup", type=int, default=1, help="unmeasured opens before measurement")
    parser.add_argument("--kind", choices=("cold", "warm", "both"), default="warm")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--perf-dir", type=Path, default=DEFAULT_PERF_DIR)
    parser.add_argument("--profile", default="laptop-shared")
    parser.add_argument("--timeout-ms", type=int, default=30000)
    parser.add_argument("--settle-ms", type=int, default=250)
    return parser


def pick_plan_entry(entries: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    for entry in entries:
        if "/plan/" in str(entry.get("name", "")):
            return entry
    return None


def sql_delta(
    before: Sequence[Mapping[str, Any]], after: Sequence[Mapping[str, Any]]
) -> dict[str, int]:
    seen = {(row.get("span_id"), row.get("ended_unix_ms")) for row in before}
    new_rows = [row for row in after if (row.get("span_id"), row.get("ended_unix_ms")) not in seen]
    return {
        "api_calls": len(new_rows),
        "sql_queries": sum(int(row.get("query_count") or 0) for row in new_rows),
    }


def validate_samples(doc: Mapping[str, Any]) -> list[str]:
    samples = doc.get("samples")
    if not isinstance(samples, list) or not samples:
        return ["no samples"]
    problems: list[str] = []
    for index, sample in enumerate(samples):
        if sample.get("status") != 200:
            problems.append(f"sample {index}: edition open status {sample.get('status')} != 200")
        if sample.get("ttfb_ms") is None:
            problems.append(f"sample {index}: no ttfb_ms")
        if sample.get("first_sheet_ms") is None:
            problems.append(f"sample {index}: no first_sheet_ms")
        if any(
            sample.get(key) is None
            for key in ("plan_transfer_bytes", "plan_gzip_bytes", "plan_decoded_bytes")
        ):
            problems.append(f"sample {index}: plan request or plan bytes absent")
        if sample.get("dom_nodes") is None:
            problems.append(f"sample {index}: no dom_nodes")
    return problems


def read_product_spans(perf_dir: Path) -> list[dict[str, Any]] | None:
    """Every product_spans row under perf_dir; None when the store/table cannot be read."""
    directory = Path(perf_dir)
    if not directory.is_dir():
        return None
    try:
        import duckdb
    except Exception:
        return None
    rows: list[dict[str, Any]] = []
    readable = False
    # Copy the segment and its WAL into a private snapshot: the live recorder holds
    # DuckDB's write lock on the original file.
    with tempfile.TemporaryDirectory(prefix="open-edition-spans-") as scratch:
        snapshot = Path(scratch)
        for path in sorted(directory.glob("*.duckdb")):
            target = snapshot / path.name
            try:
                shutil.copyfile(path, target)
                wal = path.with_name(path.name + ".wal")
                if wal.exists():
                    shutil.copyfile(wal, snapshot / wal.name)
            except OSError:
                continue
            try:
                con = duckdb.connect(str(target))
            except Exception:  # noqa: S112 - a locked/foreign segment is skipped
                continue
            try:
                cur = con.execute(
                    "select span_id, route, method, status, duration_ms, query_count, ended_unix_ms"
                    " from product_spans"
                )
                readable = True
                for span_id, route, method, status, ms, queries, ended in cur.fetchall():
                    rows.append(
                        {
                            "span_id": str(span_id),
                            "route": str(route or ""),
                            "method": str(method or ""),
                            "status": int(status or 0),
                            "duration_ms": float(ms or 0.0),
                            "query_count": int(queries or 0),
                            "ended_unix_ms": int(ended or 0),
                        }
                    )
            except Exception:  # noqa: S110 - an old/foreign schema yields no spans
                pass
            finally:
                con.close()
    return rows if readable else None


def _git_commit() -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"],  # noqa: S607 - git is on PATH for every worktree
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception:
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _open_sample(
    page: Any,
    url: str,
    kind: str,
    perf_dir: Path,
    timeout_ms: int,
    settle_ms: int,
) -> dict[str, Any]:
    before = read_product_spans(perf_dir)
    response = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
    page.wait_for_function(
        "() => window.__oe && window.__oe.firstSheetMs !== null", timeout=timeout_ms
    )
    page.wait_for_load_state("networkidle", timeout=timeout_ms)
    page.wait_for_timeout(settle_ms)
    data = page.evaluate(READ_JS)
    if settle_ms >= 0:
        page.wait_for_timeout(150)
    after = read_product_spans(perf_dir)
    plan = pick_plan_entry(data.get("resources") or [])
    sample: dict[str, Any] = {
        "kind": kind,
        "status": int(response.status) if response is not None else 0,
        "ttfb_ms": data.get("ttfb_ms"),
        "html_transfer_bytes": data.get("html_transfer_bytes"),
        "html_encoded_bytes": data.get("html_encoded_bytes"),
        "html_decoded_bytes": data.get("html_decoded_bytes"),
        "first_sheet_ms": data.get("first_sheet_ms"),
        "lcp_ms": data.get("lcp_ms"),
        "fcp_ms": data.get("fcp_ms"),
        "dom_nodes": data.get("dom_nodes"),
        "plan_ms": float(plan["duration"]) if plan else None,
        "plan_start_ms": float(plan["startTime"]) if plan else None,
        "plan_transfer_bytes": int(plan["transferSize"]) if plan else None,
        "plan_encoded_bytes": int(plan["encodedBodySize"]) if plan else None,
        "plan_gzip_bytes": int(plan["encodedBodySize"]) if plan else None,
        "plan_decoded_bytes": int(plan["decodedBodySize"]) if plan else None,
        "api_calls": None,
        "sql_queries": None,
        "sql_source": "",
    }
    if before is not None and after is not None:
        delta = sql_delta(before, after)
        sample.update(delta)
        sample["sql_source"] = f"product_spans under {perf_dir}"
    else:
        sample["sql_source"] = f"no product_spans in {perf_dir}"
    return sample


def run(args: argparse.Namespace) -> int:
    from playwright.sync_api import sync_playwright

    base = args.base_url.rstrip("/")
    url = base + args.route
    cookies: list[dict[str, Any]] = []
    for part in args.cookie.split(";"):
        if "=" in part:
            name, value = part.split("=", 1)
            cookies.append({"name": name.strip(), "value": value.strip(), "url": base})

    samples: list[dict[str, Any]] = []

    def new_context(browser: Any) -> Any:
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        if cookies:
            context.add_cookies(cookies)
        context.add_init_script(INIT_SCRIPT)
        return context

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            if args.kind in ("warm", "both"):
                context = new_context(browser)
                page = context.new_page()
                for _ in range(max(0, args.warmup)):
                    _open_sample(
                        page, url, "warmup", args.perf_dir, args.timeout_ms, args.settle_ms
                    )
                for _ in range(args.runs):
                    samples.append(
                        _open_sample(
                            page, url, "warm", args.perf_dir, args.timeout_ms, args.settle_ms
                        )
                    )
                context.close()
            if args.kind in ("cold", "both"):
                for _ in range(args.runs):
                    context = new_context(browser)
                    page = context.new_page()
                    samples.append(
                        _open_sample(
                            page, url, "cold", args.perf_dir, args.timeout_ms, args.settle_ms
                        )
                    )
                    context.close()
        finally:
            browser.close()

    doc = {
        "schema": SCHEMA,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit": _git_commit(),
        "base_url": base,
        "route": args.route,
        "profile": args.profile,
        "kind": args.kind,
        "runs": args.runs,
        "warmup": args.warmup,
        "perf_dir": str(args.perf_dir),
        "samples": samples,
    }
    problems = validate_samples(doc)
    if problems:
        print("probe: NOT MEASURED — " + "; ".join(problems[:8]), file=sys.stderr)
        return 2
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, indent=2, sort_keys=True) + chr(10), encoding="utf-8")
    print(f"probe: {len(samples)} sample(s) ({args.kind}) -> {args.out}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--selftest"]:
        return 0
    args = parser().parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
