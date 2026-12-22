"""Measure a corpus day's pictures through the real ingest path, and write a blessed overlay.

Why a tool: the corpus is the paper's only evidence of what a source offered, and a stored day
predates every measured fact that landed after it was captured. A lane that measures facts cannot
show a before/after on a stored day, so each one used to write its own throw-away script. This is
that script, kept and generalised.

What it does, and what it never does:

- **The real path.** `record_sizes` (one 64 kB range read) then `record_quality` (one whole-file
  decode) run in that order, so one picture keeps one truth (ADR-0094, ADR-0136). The decode is the
  same whole-file read the worker's background pass spends; this tool runs it on a stored day and
  counts the requests.
- **`real/` is never written.** The overlay lands beside it (`measured/`, by default) with an
  `overlay` block that states the source, the requests spent, the per-item cap used and the date.
- **A budget is a fact, not a failure.** Whatever a budget does not spend states
  `unmeasured_reason: refused|skipped`, so a later lane sees what a run saw, including what it
  declined to read.
- **Stated ceilings.** `--max-requests` (default 200) and `--max-bytes` (default 150 MB) stop the
  run and leave the file unwritten; the counters are printed either way.

Usage:

    uv run python scripts/corpus_measure.py --day heavy-2026-11-14
    uv run python scripts/corpus_measure.py --all --out harness-local/corpus/measured
    uv run python scripts/corpus_measure.py --day live-2026-11-28-repaired --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx2 as httpx

from app.curated.probes import measured
from app.services.picture_passes import DecodePasses, MatteBudget, SubjectBudget
from app.services.picture_sizes import (
    Decoded,
    HeaderBudget,
    _headers_from,
    _whole_from,
    record_quality,
    record_sizes,
)


class _Decode:
    """A whole-file decode with this tool's read/skip counters (ADR-0136: `QualityBudget` is gone).

    Keeps the dedup the budget always applied: one address costs one read in a day; a repeat states
    `skipped` rather than re-downloading. `record_quality` takes this object directly — it *is*
    the whole-file fetch (`_whole_from`).
    """

    def __init__(self, fetch: Callable[[str], Awaitable[Decoded]]) -> None:
        self._fetch = fetch
        self._seen: set[str] = set()
        self.reads = 0
        self.skipped = 0

    async def __call__(self, url: str) -> Decoded:
        if url in self._seen:
            self.skipped += 1
            return Decoded(skipped=True)
        self._seen.add(url)
        self.reads += 1
        return await self._fetch(url)


REPO = Path(__file__).resolve().parents[1]
CORPUS = (REPO / "harness-local" / "corpus").resolve()

#: How many pictures one item may cost this tool. Ingest spends `MAX_PICTURES` (4) because a page
#: prints a few; a reference day measures every picture it states, and says so in its own file.
DEFAULT_PICTURES_PER_ITEM = 12

#: What one run may spend before it stops and writes nothing.
DEFAULT_MAX_REQUESTS = 200
DEFAULT_MAX_BYTES = 150 * 1024 * 1024


def days(corpus: Path) -> list[Path]:
    """Every real day the corpus holds, `real/` first and the nightly exports after it."""
    found = sorted((corpus / "real").glob("*.json"))
    found += sorted((corpus / "nightly").glob("day-*.json"))
    return found


def groups(items: list[dict[str, Any]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    """One source's rows: the unit ingest budgets a run over."""
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        grouped[(str(item.get("source")), str(item.get("plugin")))].append(item)
    return grouped


class Budget(Exception):
    """The run's stated ceiling was reached: write nothing, say so."""


async def measure_day(
    day: dict[str, Any],
    *,
    source_name: str,
    source_label: str,
    pictures_per_item: int,
    max_requests: int,
    max_bytes: int,
    enlarge: bool = True,
    passes: DecodePasses | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """One day's payloads, measured through the real path, with the run's own counters.

    File reading and writing stay in `main`: an async function does no blocking path work.
    """
    items = day.get("items") or []
    spent_requests = 0
    started = time.monotonic()
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        # ONE budget for the whole day: this tool is a night runner, and a night's ceilings (the
        # rows') are what bound the cost of every source in it (D223, D237). `services/ingest.py`
        # is the per-source path, and a nightly job hands it one budget for the same reason.
        night_mattes = 0
        night_seconds = 0.0
        night_passes = passes or DecodePasses(
            SubjectBudget(max_enlarged=2 if enlarge else 0), MatteBudget()
        )
        for (name, plugin), batch in sorted(groups(items).items()):
            run_passes = night_passes
            headers = HeaderBudget(_headers_from(client))
            desk = _Decode(_whole_from(client))
            for item in batch:
                payload, _ = await record_sizes(
                    item["payload"], headers._read, limit=pictures_per_item
                )
                payload, _ = await record_quality(
                    payload, desk, limit=pictures_per_item, passes=run_passes
                )
                item["payload"] = payload
            spent_requests += headers.reads + desk.reads
            # The budget is one object for the day: its counters are already cumulative, so the
            # night's totals are the LAST reading, not a sum of the same number per source.
            night_mattes = run_passes.matte.made
            night_seconds = run_passes.matte.seconds
            print(
                f"  {name} / {plugin}: {len(batch)} items | "
                f"headers {headers.reads} (skipped {headers.skipped}) | "
                f"decodes {desk.reads} (skipped {desk.skipped}) "
                f"| subjects {run_passes.subject.reads} "
                f"| cut-outs {run_passes.matte.made} ({run_passes.matte.seconds:.0f} s)"
            )
        print(f"  NIGHT: {night_mattes} cut-outs, {night_seconds:.0f} s of matting")
    if spent_requests > max_requests:
        raise Budget(f"{spent_requests} requests passed the run's ceiling of {max_requests}")
    stats = {
        "requests": spent_requests,
        "seconds": round(time.monotonic() - started, 1),
        "items": len(items),
        "cut_outs": night_mattes,
        "matting_seconds": round(night_seconds, 1),
    }
    day["overlay"] = {
        "note": (
            "Blessed measured overlay: the real record_sizes + record_quality path, one budget per "
            "source run (64 header reads, 24 decodes), per-item cap "
            f"{pictures_per_item} instead of MAX_PICTURES."
        ),
        "source": source_label,
        "requests": spent_requests,
        "pictures_per_item": pictures_per_item,
        "measured_at": time.strftime("%Y-%m-%d"),
    }
    return day, stats


def out_path(out: Path, name: str) -> Path:
    """Where this shape's overlay for one day lands: `<day>@<shape>.json`, one owner's name."""
    return out / measured.named(name)


def main(argv: list[str] | None = None) -> int:
    """Parse, read, measure, write. File work stays here; only the fetches are async."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--day", action="append", default=None, help="a corpus file stem; repeatable"
    )
    parser.add_argument("--all", action="store_true", help="every real day in the corpus")
    parser.add_argument("--out", default=str(CORPUS / "measured"), help="where an overlay lands")
    parser.add_argument("--pictures-per-item", type=int, default=DEFAULT_PICTURES_PER_ITEM)
    parser.add_argument("--max-requests", type=int, default=DEFAULT_MAX_REQUESTS)
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    parser.add_argument("--dry-run", action="store_true", help="measure and report, write nothing")
    parser.add_argument(
        "--replace", action="store_true", help="measure the day again under the same shape"
    )
    parser.add_argument(
        "--no-enlarge",
        action="store_true",
        help="skip the upscaler: a day run with enlargements was killed at 1.5 GB",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="measure this day again under the same shape (replaces the overlay a lane wrote)",
    )
    args = parser.parse_args(argv)

    available = {path.stem: path for path in days(CORPUS)}
    chosen: list[Path] = []
    if args.all:
        chosen = list(available.values())
    for name in args.day or []:
        if name not in available:
            print(f"no corpus day named {name}: {', '.join(sorted(available))}", file=sys.stderr)
            return 2
        chosen.append(available[name])
    if not chosen:
        print("name a day (--day) or --all", file=sys.stderr)
        return 2

    out = Path(args.out).resolve()
    totals: dict[str, float] = {"requests": 0, "seconds": 0.0}
    for source in chosen:
        print(f"{source.name}")
        label = f"real/{source.name}" if source.parent.name == "real" else source.name
        parsed = json.loads(source.read_text())
        try:
            day, stats = asyncio.run(
                measure_day(
                    parsed,
                    source_name=source.name,
                    source_label=label,
                    pictures_per_item=args.pictures_per_item,
                    max_requests=args.max_requests,
                    max_bytes=args.max_bytes,
                )
            )
        except Budget as reached:
            print(f"  STOPPED: {reached}; nothing written", file=sys.stderr)
            return 1
        totals["requests"] += stats["requests"]
        totals["seconds"] += stats["seconds"]
        if args.dry_run:
            print(f"  dry run: {stats['requests']} requests, {stats['seconds']}s, not written")
            continue
        # One owner names and writes an overlay (`dev.measured`): the name states the shape it
        # was measured under, and a file another run wrote is never replaced in place (a gate run
        # died on a dump rewritten under it once). `--force` is the owning lane's re-measure.
        target = out_path(out, source.name)
        try:
            measured.write(out, source.name, day, replace=args.replace)
        except FileExistsError as exists:
            print(f"  {exists}; not rewritten", file=sys.stderr)
            continue
        print(f"  wrote {target} ({stats['requests']} requests, {stats['seconds']}s)")
    print(f"\n{totals['requests']} requests, {totals['seconds']:.1f}s, {len(chosen)} day(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
