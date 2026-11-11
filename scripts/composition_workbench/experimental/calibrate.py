"""Calibration: the plan adopts the rows the page actually drew.

Every row in a plan is the measurer's claim. The browser is the only thing that
can disagree, and it does — a story charged 21 rows at twelve columns printed 22,
because line counting through a metric table is close to Chromium but not the
same thing. Chasing that disagreement in the model is a fight with someone else's
layout engine. Measuring it and adopting the answer is not.

So a region is identified by what it prints — item, span, step, and the block
range — and the rows the browser drew become a floor for the next plan. A region
that drew more than it reserved is charged the drawn rows; one that drew less
keeps the model's (a shorter charge would move the next block up into air the
reader can see).

The table is a cache with a date on it, not a contract: it lives in `.out`, it
names the corpus and the moment it was taken, and a key that is not in it simply
misses. That keeps a stale table harmless and a fresh one useful, and it means a
new page shape only has to be *drawn* before it can be trusted — which is the
whole point of a shape library.

    python -m composition_workbench.experimental.calibrate --endpoint http://127.0.0.1:9333

Refuses when no browser answers. A calibration that did not run is not a pass.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..model import Scenario, load_scenario
from . import probe
from .plan import EditionPlan, PagePlan

#: Where a calibration taken on this machine lives. Not committed: it describes
#: one corpus measured by one browser.
CALIBRATION_PATH = Path(__file__).resolve().parent.parent / ".out" / "calibration.json"


def key(
    scenario: str,
    item_id: str,
    span: int,
    step: str | None,
    start: int,
    end: int,
    *,
    plate: bool = False,
) -> str:
    """What identifies a printed region: what it shows, where, how much, how set.

    `plate` is in the key because a plate prints a picture instead of type: same
    item, same block, a completely different height. The events a region prints
    (figure, pull quote) are already in the charge as `event_rows`, so a region that
    changed its event does not match the old measurement either.

    Known gap: a drop cap and a margin note change the drawing without changing the
    block range, so a table taken with one could be reused without one. Adopting a
    table is gated on the drawn pages not clipping, which is why that gap is a
    ticket rather than a trap.
    """
    # The corpus is in the key because item ids are only unique inside one: a
    # `weather` brief of 23 words in one corpus and a `weather` brief of 300 in
    # another were sharing a measurement, and the table reported a four-row charge
    # for a fourteen-row print.
    return (
        f"{scenario}|{item_id}|{span}|{step or 'role'}|{start}|{end}"
        f"|{'plate' if plate else 'type'}"
    )





ACCEPTED = "accepted"
PROPOSED = "proposed"
REJECTED = "rejected"
"""A table's state. Only `accepted` may be loaded into a plan.

A proposal that was measured and then refused after a redraw is *not* an accepted
table: it is evidence that adopting the measurement clips three regions. It is kept,
with its reason, at `calibration-rejected.json` for diagnosis, and `load()` will not
hand it to a plan.
"""


def load(path: Path | None = None) -> dict[str, int]:
    """The measured rows of an **accepted** table. Anything else loads as empty.

    A proposal is a measurement, not a decision. Loading one because the file is
    where accepted tables live is how a refused adoption comes back as a rule.
    """
    target = path or CALIBRATION_PATH
    try:
        payload = json.loads(target.read_text())
    except (OSError, ValueError):
        return {}
    if payload.get("state") != ACCEPTED:
        return {}
    rows = payload.get("rows")
    if not isinstance(rows, dict):
        return {}
    return {str(k): int(v) for k, v in rows.items() if isinstance(v, (int, float))}


def state_of(path: Path | None = None) -> dict[str, Any]:
    """What the file on disk says about itself, for a report that has to be honest."""
    target = path or CALIBRATION_PATH
    try:
        payload = json.loads(target.read_text())
    except (OSError, ValueError):
        return {"state": "absent"}
    return {
        "state": payload.get("state", "unmarked"),
        "generated": payload.get("generated", ""),
        "source": payload.get("source", ""),
        "keys": len(payload.get("rows") or {}),
        "reason": payload.get("reason", ""),
    }


def save(
    rows: dict[str, int],
    *,
    source: str,
    state: str,
    reason: str = "",
    path: Path | None = None,
) -> Path:
    """Write a table **with its state**. Only `accepted` tables are loadable."""
    target = path or CALIBRATION_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {
                "state": state,
                "source": source,
                "generated": datetime.now(UTC).isoformat(timespec="seconds"),
                "reason": reason,
                "rows": dict(sorted(rows.items())),
            },
            indent=1,
        )
        + "\n"
    )
    return target


@dataclass(frozen=True, slots=True)
class Delta:
    """One region the browser drew differently from the plan."""

    key: str
    charged: int
    drawn: int

    @property
    def rows(self) -> int:
        return self.drawn - self.charged


def table_from(
    measured: dict[str, Any], pages: dict[str, tuple[str, PagePlan]]
) -> tuple[dict[str, int], list[Delta]]:
    """Read the browser's rows back onto the regions that print them.

    A page's regions are matched by slot order within the page, which is the order
    the drawing emits them in. A page the probe could not measure contributes
    nothing.
    """
    rows: dict[str, int] = {}
    deltas: list[Delta] = []
    for page_report in measured.get("pages") or ():
        page_name = str(page_report.get("page") or "")
        found = pages.get(page_name)
        if found is None:
            continue
        corpus, page = found
        drawn = {
            str(report.get("region") or ""): report
            for report in page_report.get("measured") or ()
        }
        for region in page.regions:
            name_of_region = (
                f"{region.slot}:{region.part.item_id}:{region.part.start}:{region.part.end}"
            )
            report = drawn.get(name_of_region)
            if report is None:
                continue
            # Round *up*: a region that drew 4.4 rows reserves 5. Rounding down is
            # how a measured table buys its neatness with a clip.
            total = math.ceil(float(report.get("content_rows") or 0))
            if total <= 0 or float(report.get("clipped_rows") or 0) > 0:
                # A clipped region's content height runs past its box, so it says
                # nothing about what the region costs. Adopting it would teach the
                # planner the wrong number.
                continue
            name = key(
                corpus,
                region.part.item_id,
                region.span,
                region.type_role,
                region.part.start,
                region.part.end,
                plate=region.role == "plate" or region.layout == "plate",
            )
            rows[name] = max(rows.get(name, 0), total)
            if total != region.rows:
                deltas.append(Delta(name, region.rows, total))
    return rows, deltas


@dataclass(frozen=True, slots=True)
class Outcome:
    """What a convergence loop settled on, and the evidence it settled there."""

    plan: EditionPlan
    table: dict[str, int]
    rounds: int
    """How many propose-draw-measure rounds ran."""
    clips: int
    """Regions the accepted plan clips. The guard refuses a table that raises it."""
    deltas: tuple[Delta, ...]
    improved: bool
    """Whether adoption changed the plan at all."""

    def reason(self) -> dict[str, Any]:
        """The structured reason a page carries when its rows were measured."""
        return {
            "kind": "edition",
            "code": "calibrated",  # terms.CODE_CALIBRATED
            "params": {
                "rounds": self.rounds,
                "clips": self.clips,
                "adopted": len(self.table),
                "improved": self.improved,
            },
        }


def converge(
    scenario: Scenario,
    *,
    compose_fn: Any,
    measure_fn: Any,
    rounds: int = 2,
    start: dict[str, int] | None = None,
) -> Outcome:
    """Propose, draw, measure, and keep the better plan. Never the worse one.

    A calibration is a loop, not a lookup: adopting a drawn row changes which
    blocks land in that region, so the next drawing can disagree in a new way —
    and it can disagree *worse*, which is what happened when the sheet adopted a
    first-round table and gained four clips. So the loop keeps the plan with the
    fewest clipped regions, stops early when that number is zero and nothing is
    left to adopt, and reports which round it kept.

    `compose_fn(table)` and `measure_fn(plan)` are injected so the loop can be
    tested without a browser. A loop that can only be exercised by Chrome cannot
    be trusted in CI, and this one decides what a page reserves.
    """
    table: dict[str, int] = dict(start or {})
    best: Outcome | None = None
    for index in range(rounds + 1):
        plan = compose_fn(table or None)
        rows, deltas, clips = measure_fn(plan)
        improved = best is not None and clips < best.clips
        if best is None or clips <= best.clips:
            best = Outcome(
                plan=plan,
                table=dict(table),
                rounds=index,
                clips=clips,
                deltas=tuple(deltas),
                improved=improved,
            )
        # Zero deltas means the page agrees with the plan. A *negative* delta is air
        # to reclaim, which is worth another round; only agreement stops the loop.
        if clips == 0 and not deltas:
            break
        if not rows:
            break
        table = rows
    if best is None:  # pragma: no cover - the loop runs at least once
        raise RuntimeError("the loop ran no rounds")
    return best


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure drawn pages and write a table")
    parser.add_argument("--endpoint", default="http://127.0.0.1:9333")
    parser.add_argument("--base-url", default="http://127.0.0.1:8834")
    parser.add_argument("--out", default=str(CALIBRATION_PATH))
    parser.add_argument("--pages", default=None, help="directory the pages are served from")
    parser.add_argument(
        "--max-clips",
        type=int,
        default=0,
        help="refuse the table when the drawn pages clip more regions than this",
    )
    args = parser.parse_args(argv)

    from .compare import write_fonts
    from .proof import _one_page
    from .voice import compose

    pages_dir = Path(args.pages) if args.pages else Path(args.out).parent / "calib"
    pages_dir.mkdir(parents=True, exist_ok=True)
    # A page left over from an earlier plan is a page measured as if it were this
    # one: the first run reported nine clipping regions, three of them on files no
    # plan claimed. The directory starts empty.
    for stale in pages_dir.glob("*.html"):
        stale.unlink()
    write_fonts(pages_dir)

    scenarios = sorted(
        path.stem
        for path in (Path(__file__).resolve().parent.parent / "scenarios").glob("*.json")
    )

    def compose_all(table: dict[str, int] | None) -> dict[str, EditionPlan]:
        """Every corpus's edition, composed with (or without) a calibration table."""
        plans: dict[str, EditionPlan] = {}
        for name in scenarios:
            scenario: Scenario = load_scenario(
                Path(__file__).resolve().parent.parent / "scenarios" / f"{name}.json"
            )
            plans[name] = compose(scenario, calibration=table or None)
        return plans

    def measure_all(plans: dict[str, EditionPlan]) -> tuple[dict[str, int], list[Delta], int]:
        """Draw and measure every page; say how many regions clip."""
        page_index: dict[str, tuple[str, PagePlan]] = {}
        urls: dict[str, str] = {}
        for name, plan in plans.items():
            scenario = load_scenario(
                Path(__file__).resolve().parent.parent / "scenarios" / f"{name}.json"
            )
            for page in plan.pages:
                page_name = f"{name}-{page.number}"
                (pages_dir / f"{page_name}.html").write_text(
                    _one_page(scenario, plan, page)
                )
                page_index[page_name] = (scenario.name, page)
                urls[page_name] = f"{page_name}.html"
        measured = probe.measure(urls, endpoint=args.endpoint, base_url=args.base_url)
        if measured.get("state") != "measured":
            return {}, [], -1
        clips = sum(
            len(page.get("clipped") or ()) for page in measured.get("pages") or ()
        )
        rows, deltas = table_from(measured, page_index)
        return rows, deltas, clips

    first = compose_all(None)
    proposed, deltas, clips = measure_all(first)
    if clips < 0:
        print("not run: no browser measured the pages")
        return 1
    print(f"measured: {len(proposed)} region keys, {len(deltas)} disagree, {clips} clip")
    adopted = 0
    refused_reason = ""
    if clips == 0 and proposed:
        # Only a proposal that leaves the pages fitting may be applied, and applying
        # it must not introduce a clip. Both are checked by redrawing.
        second = compose_all(proposed)
        rows2, _deltas, clips2 = measure_all(second)
        if clips2 == 0:
            adopted = sum(1 for name in rows2 if name in proposed)
            proposed = rows2 or proposed
            print(f"adopted: {adopted} keys re-measured on the calibrated plan, {clips2} clip")
        else:
            refused_reason = (
                f"adopting the proposal clips {clips2} region(s) after a redraw; "
                f"the model's charges are kept"
            )
            rejected = Path(args.out).with_name("calibration-rejected.json")
            save(
                proposed,
                source=f"{len(scenarios)} corpora",
                state=REJECTED,
                reason=refused_reason,
                path=rejected,
            )
            print(
                f"adoption refused: the calibrated plan clips {clips2} region(s); "
                f"the uncalibrated rows are kept, and the proposal is at {rejected}"
            )
    if clips > args.max_clips:
        rejected = Path(args.out).with_name("calibration-rejected.json")
        save(
            proposed,
            source=f"{len(scenarios)} corpora",
            state=REJECTED,
            reason=f"the drawn pages clip {clips} region(s)",
            path=rejected,
        )
        print(f"refused: the drawn pages clip {clips} region(s); nothing was accepted")
        print(f"  the rejected proposal is kept at {rejected}, marked rejected")
        for delta in sorted(deltas, key=lambda item: -abs(item.rows))[:6]:
            print(f"  {delta.key} charged {delta.charged} drew {delta.drawn}")
        return 2
    if refused_reason:
        # Nothing was accepted. The file that a plan would load must say so, or the
        # next planning run reads a refused proposal as a rule.
        print("nothing accepted: no table was written to the accepted path")
        return 2
    target = save(
        proposed,
        source=f"{len(scenarios)} corpora",
        state=ACCEPTED,
        reason="every measured region fits, and the calibrated plan clips nothing",
        path=Path(args.out),
    )
    print(f"calibration: {target} (state {ACCEPTED})")
    for delta in sorted(deltas, key=lambda item: -abs(item.rows))[:8]:
        print(f"  {delta.key:52} charged {delta.charged:3} drew {delta.drawn:3}")
    return 0


if __name__ == "__main__":  # pragma: no cover - a command, not a library call
    raise SystemExit(main())
