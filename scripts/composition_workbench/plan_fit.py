"""The fit pass: measure every sheet, then shrink or grow one page at a time.

This is the only part that needs a browser, and it is deliberately separate: the composition
and the renderer have no opinion about how much fits.

Two rules keep it honest:

- A capacity is never a cut. Shrinking a page moves its blocks to the next page.
- The report always measures the exact edition that is returned. At the round limit the final
  revision is rendered and measured once more, so an unresolved edition cannot be described
  as measured clean.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from composition_workbench.directions import Item
from composition_workbench.plan_compose import Intent, resolve
from composition_workbench.plan_format import Format, caps_for
from composition_workbench.plan_render import Edition, render


def _measure_checked(
    measure: Callable[[Path], list[dict]], path: Path, folios: list[str]
) -> list[dict]:
    """Measure and refuse a report that does not describe *these* pages.

    A report with the right number of rows but the wrong folios is not clean: it means the
    browser read a stale copy, a partial write, or a different edition. The folios must match
    the composition one for one, with no duplicates. Retry, then fail loudly.
    """
    expected = set(folios)
    last: list[dict] = []
    for _attempt in range(3):
        rows = measure(path)
        seen = [str(row.get("page")) for row in rows]
        if len(seen) == len(folios) and len(set(seen)) == len(seen) and set(seen) == expected:
            return rows
        last = rows
    raise RuntimeError(
        f"measurement reported {len(last)} rows for {len(folios)} pages and the folios do "
        "not match the composition; the report does not describe the returned file"
    )


def fit(
    intent: Intent,
    items: dict[str, Item],
    fmt: Format,
    *,
    out_html: Path,
    rounds: int = 40,
    measure: Callable[[Path], list[dict]] | None = None,
    contents: str = "front",
) -> tuple[Edition, list[dict]]:
    """Compose, render, measure; shrink a spilled page, then grow into the space left.

    A page that overruns loses capacity at that page only, so three tight pages do not make
    the whole edition one paragraph per sheet. A page that fits tries one more block. A
    picture steps down before the text does.

    The last clean composition is re-resolved and written, so the returned pages and the
    measurement on disk describe the same edition. If no round is clean, the final revision
    is measured again and returned with its own report; the caller must treat it as
    unresolved.
    """
    caps = caps_for(fmt)
    tight: dict[tuple[str, int], int] = {}
    dense: dict[tuple[str, int], int] = {}
    edition = resolve(intent, items, fmt, caps, tight, dense, contents=contents)
    report: list[dict] = []
    best: tuple[dict[tuple[str, int], int], Edition, list[dict]] | None = None
    for _ in range(rounds):
        out_html.write_text(render(edition, items, fmt))
        if measure is None:
            return edition, report
        report = _measure_checked(measure, out_html, [p.folio for p in edition.pages])
        over = [row for row in report if _over(row)]
        if not over:
            best = (dict(tight), edition, report)
            grown = _grow(edition, caps, tight)
            if grown is None:
                return edition, report
            tight = grown
            edition = resolve(intent, items, fmt, caps, tight, dense, contents=contents)
            continue
        if best is not None:
            # Growth overshot: keep the last composition that measured clean.
            tight = dict(best[0])
            edition = best[1]
            out_html.write_text(render(edition, items, fmt))
            return edition, best[2]
        for row in over:
            page = next(
                (p for p in edition.pages if p.folio == str(row.get("page"))), None
            )
            if page is None:
                continue
            # Only a picture that actually rendered can step down; a plate whose fitness
            # test failed left no picture on the page.
            has_picture = bool(page.pictures)
            if page.role == "reference" and caps["reference_headings"] > 8:
                # The index gives up rows before the page gives up the entries themselves:
                # a directory page that prints two addresses is not worth a page.
                caps["reference_headings"] = max(8, caps["reference_headings"] - 4)
            elif page.role == "reference" and caps["reference_entries"] > 2:
                caps["reference_entries"] = max(2, caps["reference_entries"] - 2)
            elif has_picture and caps["plate"] > 40:
                caps["plate"] -= 10
            elif page.item_id is not None and len(page.printed) <= 1:
                # One block is taller than the sheet. Cutting it is not an option, so the
                # page is set tighter; below 80% the fit pass reports it unresolved instead.
                key = (page.item_id, page.start)
                dense[key] = max(80, dense.get(key, 100) - 5)
            elif page.item_id is not None:
                # This page, not every page of its kind.
                key = (page.item_id, page.start)
                tight[key] = max(1, len(page.printed) - 1)
            else:
                caps["contents"] = max(1, caps["contents"] - 1)
        edition = resolve(intent, items, fmt, caps, tight, dense, contents=contents)
    # Round limit: measure the revision that is actually returned, and return that report.
    out_html.write_text(render(edition, items, fmt))
    if measure is not None:
        report = _measure_checked(measure, out_html, [p.folio for p in edition.pages])
    return edition, report


def _grow(
    edition: Edition, caps: dict[str, int], tight: dict[tuple[str, int], int]
) -> dict[tuple[str, int], int] | None:
    """One more block on every page that has room, unless every page is already full."""
    grown = dict(tight)
    changed = False
    for page in edition.pages:
        if page.item_id is None or page.role not in caps:
            continue
        key = (page.item_id, page.start)
        capacity = tight.get(key, caps[page.role])
        if capacity >= caps[page.role]:
            continue
        grown[key] = capacity + 1
        changed = True
    return grown if changed else None


def unresolved(report: list[dict]) -> list[dict]:
    """The rows a caller must not describe as clean."""
    return [row for row in report if _over(row)]


def _over(row: dict) -> bool:
    return bool(
        (row.get("multicolOverflow") or 0)
        or row.get("belowBoundary")
        or row.get("overflowPx")
        or row.get("overlapsFoot")
        or row.get("picturesCroppedByLayout")
        or row.get("picturesWithoutAlt")
        or row.get("picturesUnloaded")
    )


def node_measure(path: Path) -> list[dict]:
    """Measure a rendered composition with the browser pass the studies use."""
    node = shutil.which("node")
    if node is None:  # pragma: no cover - environment guard
        raise RuntimeError("node is not on PATH")
    # The measurement server is rooted at harness-local/review, so a composition written
    # anywhere else is measured from a byte-identical copy there. The exact file is still what
    # gets measured; the copy only puts it inside the served root.
    served = Path("harness-local/review")
    served.mkdir(parents=True, exist_ok=True)
    place = served / f".measure-{path.stem}-{os.getpid()}.html"
    place.write_bytes(path.read_bytes())
    # The fit loop rewrites the same filename every round. A cache-buster makes the browser
    # measure the file on disk, not the one it saw last round.
    url = f"http://127.0.0.1:8832/{place.name}?round={time.time_ns()}"
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as handle:
        target = Path(handle.name)
    try:
        subprocess.run(  # noqa: S603 - fixed local script, no user input in the command
            [
                node,
                "scripts/composition_workbench/measure-study.mjs",
                "http://127.0.0.1:9333",
                url,
                str(target),
            ],
            check=True,
            capture_output=True,
        )
        return json.loads(target.read_text())
    finally:
        place.unlink(missing_ok=True)
