"""What three ways of finding a step fit cost, and what each does to the page.

The edition-wide scale walk (`style.fit.scale_steps`, five values today) composes the paper at
every candidate step and keeps the cheapest (`search.best_at` for a desked paper, the loop in
`book.run` for a desk-free one). This script measures three ways to reach that decision on real
captured days and writes one JSON per day:

- **A — the full ladder**, as shipped. The reference; the only strategy whose answer matters.
- **B — prune the steps that cannot beat the incumbent.** A step costs at least
  `|step| * scale_cost_px + page_cost_px` (`arrangement_cost._cost`), so a step whose floor
  already reaches the cheapest cost composed so far cannot win — and cannot tie-break either,
  because the walk keeps a step only when it is *strictly* cheaper (`cost < best[0]`).
  Skipping it is therefore identity-safe by construction, and the run checks that on the page
  hash. B is not "pruning unprintable candidates": at a scale step there is no unprintable one.
- **C — neighbour descent from a step already known.** Probe the start, then one scale notch
  either side, and stop when neither neighbour is cheaper. Cheap when the cost surface is
  unimodal in the scale; when it is not, it stops in the wrong valley — which the recorded
  curves show day by day.

B and C are run as the *real* rule over a **subset ladder** (`style.model_copy` with a shorter
`scale_steps`), so the engine's own selection runs unchanged and only the candidate list is
shorter. That reaches the settle's re-walks too, which is where most of the cost sits on a
desk-free day (53 walks of five composes for `live-2026-11-16`). It is an experiment mechanism,
**not** a product change: no product file is edited, and no row here is a measured speedup of
the shipped product.

Nothing in this file is imported by the app.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from fit_policies import (  # noqa: E402  # pyrefly: ignore[missing-import]
    cheapest,
    classify,
    descended,
    descent,
    failures,
    floor_of,
    pruned,
    pruned_steps,
)

from app.curated.contracts.page_plan import PagePlan  # noqa: E402
from app.curated.contracts.style import Frame, Style  # noqa: E402
from app.curated.flow import book  # noqa: E402
from app.curated.flow.arrangement_cost import _weights  # noqa: E402
from app.curated.flow.book import cuts_for  # noqa: E402

#: Where one JSON per measured day lands: untracked, beside the lane's own evidence.
OUT = ROOT / "harness-local" / "agent-workflow" / "evidence" / "fit-showcase" / "days"

#: The sample: three desk-free days (the settle re-walks the ladder per probe, so the ladder is
#: most of the cost) and two desked ones (the settle pins the step, so it is not).
SAMPLE = (
    "quiet-2026-11-10",
    "live-2026-11-16",
    "live-2026-11-28",
    "live-2026-11-16-desks",
    "fullstory-2026-11-16-desks",
)

#: The unpatched product functions, so a run can restore the module after measuring.
_COMPOSE_AT = book._compose_at
_COST = book._cost


def _floor(style: Style) -> Callable[[float], float]:
    """The engine's own weights, so the bound is the shipped cost and not a copy of it."""
    weights = _weights(style)
    return floor_of(weights["scale"], weights["page"])


def plan_hash(paper: PagePlan) -> str:
    """The page identity the brief asks for: the plan, canonicalised."""
    payload = json.dumps(paper.model_dump(mode="json"), sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def page_hashes(paper: PagePlan) -> list[str]:
    """One hash per page, so "which pages changed" is answerable by index."""
    return [
        hashlib.sha256(
            json.dumps(page.model_dump(mode="json"), sort_keys=True).encode()
        ).hexdigest()
        for page in paper.pages
    ]


class Meter:
    """Every composition one strategy asked for, and the cost curve it charged.

    The memo is keyed on **every** input that decides a paper, which is the whole reason this
    class exists: a key that omits `cut_ends` answers one settle probe with another probe's caps,
    and a key that truncates the candidate identity answers one paper with another's. Neither
    shows up as an error. Measured, the first made `live-2026-11-16-desks` refuse
    (`layout.cut.label_mismatch`, 45 s, exit 1) and the second "measured" `live-2026-11-16` as
    10 compositions, 3.69 s, 44 pages at step -0.5, where the truth is 265, 45.07 s, 42 pages at
    +1. An inexact cache key does not show up as an error; it shows up as a different paper.
    """

    def __init__(self) -> None:
        self.memo = not os.environ.get("FIT_NO_CACHE")
        self.cache: dict[tuple[Any, ...], PagePlan] = {}
        self.composes = 0
        self.hits = 0
        self.curves: dict[str, dict[float, float]] = {}
        self._last = ""

    def compose_at(self, *args: Any, **kwargs: Any) -> PagePlan:
        key = self._key(args, kwargs)
        self._last = key[0]
        if not self.memo:
            self.composes += 1
            return _COMPOSE_AT(*args, **kwargs)
        if key in self.cache:
            self.hits += 1
            return self.cache[key]
        self.composes += 1
        paper = _COMPOSE_AT(*args, **kwargs)
        self.cache[key] = paper
        return paper

    def cost(self, plan: PagePlan, step: float, style: Style, frame: Frame) -> float:
        charged = _COST(plan, step, style, frame)
        self.curves.setdefault(self._last, {})[step] = round(charged, 1)
        return charged

    @staticmethod
    def _key(args: Sequence[Any], kwargs: Mapping[str, Any]) -> tuple[Any, ...]:
        candidate = kwargs.get("candidate")
        if candidate is None:  # pragma: no cover - every caller passes its trial
            raise SystemExit("fit_showcase: a compose without a candidate cannot be memoised")
        caps = kwargs.get("cut_ends", args[11] if len(args) > 11 else None)
        return (
            candidate.identity(),
            args[5],
            bool(kwargs.get("already_settled")),
            None if caps is None else tuple(sorted(dict(caps).items())),
            kwargs.get("goodbye", args[9] if len(args) > 9 else ""),
        )


class Measured:
    """One strategy on one day: what it composed, what it kept, and what it walked."""

    def __init__(
        self, label: str, subset: Sequence[float], meter: Meter, paper: PagePlan, seconds: float
    ) -> None:
        self.label = label
        self.subset = list(subset)
        self.composes = meter.composes
        self.hits = meter.hits
        self.seconds = seconds
        self.pages = len(paper.pages)
        self.step = paper.scale_step
        self.hash = plan_hash(paper)
        self.page_hashes = page_hashes(paper)
        self.curves = {name: dict(curve) for name, curve in meter.curves.items()}

    def record(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "subset": self.subset,
            "composes": self.composes,
            "hits": self.hits,
            "seconds": self.seconds,
            "pages": self.pages,
            "step": self.step,
            "hash": self.hash,
            "curves": self.curves,
        }


def run_day(
    style: Style,
    plan: Any,
    facts: Mapping[str, Any],
    cuts: Mapping[str, Any],
    subset: Sequence[float] | None,
    label: str,
) -> tuple[Measured, PagePlan]:
    """Compose one day, with the ladder narrowed to `subset` when a strategy asks for one."""
    meter = Meter()
    used = style
    if subset is not None:
        used = style.model_copy(
            update={"fit": style.fit.model_copy(update={"scale_steps": list(subset)})}
        )
    began = time.time()
    book._compose_at = meter.compose_at
    book._cost = meter.cost
    try:
        paper = book.compose(style=used, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
    finally:
        book._compose_at = _COMPOSE_AT
        book._cost = _COST
    measured = Measured(
        label,
        list(subset if subset is not None else style.fit.scale_steps),
        meter,
        paper,
        round(time.time() - began, 2),
    )
    meter.cache.clear()  # the papers are gigabytes; the curve and the hash are the evidence
    return measured, paper


def winner_curve(measured: Measured) -> dict[float, float] | None:
    """The curve of the candidate the paper was actually drawn from.

    The plan states the step it kept, so the winner's curve is the one whose cheapest step is
    that step; of several, the one that charged the least there. This is a check as much as a
    lookup: when no recorded curve bottoms out at the plan's own step, the recording is wrong.
    """
    wanted = measured.step
    matches = [
        curve for curve in measured.curves.values() if len(curve) > 1 and cheapest(curve) == wanted
    ]
    if not matches:
        return None
    longest = max(len(curve) for curve in matches)
    return min(
        (curve for curve in matches if len(curve) == longest), key=lambda curve: curve[wanted]
    )


# --------------------------------------------------------------------------- one day


def measure(name: str, cold_step: float) -> dict[str, Any]:
    """The three strategies on one captured day, and what a reader would see."""
    from app.curated.dev.review import real_day_plans
    from app.curated.styles import load_style

    style = load_style()
    entries = [entry for entry in real_day_plans() if entry[0] == name]
    if not entries:
        raise SystemExit(f"fit_showcase: no captured day named {name!r}")
    _name, plan, pool = entries[0]
    facts = {one.item_id: one for one in pool}
    cuts = cuts_for(style)

    ladder = list(style.fit.scale_steps)
    floor = _floor(style)
    full, paper_a = run_day(style, plan, facts, cuts, None, "A")
    reference = paper_a.model_dump(mode="json")
    warm, paper_b = run_day(
        style, plan, facts, cuts, pruned(full.curves.values(), ladder, floor), "B prune"
    )
    cold, paper_c = run_day(
        style, plan, facts, cuts, descended(full.curves.values(), cold_step, ladder), "C cold"
    )
    here, paper_d = run_day(
        style, plan, facts, cuts, descended(full.curves.values(), full.step, ladder), "C descent"
    )
    runs = [full, warm, here, cold]
    papers = {"B prune": paper_b, "C descent": paper_d, "C cold": paper_c}

    reader = {}
    for run in runs[1:]:
        changed = [
            index
            for index, (before, after) in enumerate(
                zip(full.page_hashes, run.page_hashes, strict=False)
            )
            if before != after
        ]
        made = papers[run.label].model_dump(mode="json")
        reader[run.label] = {
            "identical": run.hash == full.hash,
            "pages_same": not changed and run.pages == full.pages,
            "fields": sorted(
                key for key in set(made) | set(reference) if made.get(key) != reference.get(key)
            ),
            "pages": run.pages - full.pages,
            "step": run.step,
            "pages_changed": len(changed),
            "first_changed": changed[:6],
            "pictures": round(1 + style.picture_step() * run.step, 3),
        }

    curve = winner_curve(full)
    return {
        "day": name,
        "duplicate_names": len(entries),
        "cold_step": cold_step,
        "picture_step": style.picture_step(),
        "ladder": list(style.fit.scale_steps),
        "floor": {f"{step:+g}": round(floor(step), 1) for step in ladder},
        "strategies": [run.record() for run in runs],
        "winner_curve": None
        if curve is None
        else {f"{step:+g}": cost for step, cost in curve.items()},
        "shape": classify(curve) if curve else "no winner curve recorded",
        "reader": reader,
    }


# --------------------------------------------------------------------------- the report


def _n(items: Sequence[Any], noun: str) -> str:
    """A count with its noun, so a one-day run does not read as a bug in the table."""
    return f"{len(items)} {noun}" if len(items) == 1 else f"{len(items)} {noun}s"


def _when(name: str) -> tuple[str, str]:
    """A day's captured date, so the table reads in the order a reader lived it."""
    found = re.search(r"\d{4}-\d{2}-\d{2}", name)
    return (found.group(0) if found else name, name)


def load_days() -> list[dict[str, Any]]:
    """Every measured day, oldest first (the day's name carries the date it was captured)."""
    if not OUT.is_dir():
        return []
    found = [json.loads(path.read_text()) for path in sorted(OUT.glob("*.json"))]
    return sorted(found, key=lambda day: _when(day["day"]))


def report() -> int:
    days = load_days()
    if not days:
        print(f"fit_showcase: nothing measured under {OUT}", file=sys.stderr)
        print(
            "run `--day NAME` first: a table of no days is not a table of cheap days",
            file=sys.stderr,
        )
        return 2
    head = (
        f"{'day':28s} {'strategy':10s} {'subset ladder':17s} {'comp':>4s} {'s':>6s} "
        f"{'pages':>5s} {'step':>4s} {'ident':>5s}  reader effect"
    )
    print(head)
    print("-" * len(head))
    for day in days:
        full = day["strategies"][0]
        for run in day["strategies"]:
            subset = ",".join(f"{step:+g}" for step in run["subset"])
            ident = "yes" if run["hash"] == full["hash"] else "NO"
            effect = "-"
            if run["label"] != "A":
                said = day["reader"][run["label"]]
                if said["identical"]:
                    effect = "none, identical plan and pages"
                elif said["pages_same"]:
                    effect = f"pages identical; the plan record differs in {said['fields']}"
                else:
                    effect = (
                        f"{said['pages']:+d} pages, {said['pages_changed']} of {full['pages']} "
                        f"pages differ, first {said['first_changed']}, pictures x{said['pictures']}"
                    )
            print(
                f"{day['day']:28s} {run['label']:10s} {subset:17s} {run['composes']:4d} "
                f"{run['seconds']:6.2f} {run['pages']:5d} {run['step']:+4g} {ident:>5s}  {effect}"
            )
    print()
    for day in days:
        curve = day["winner_curve"]
        if curve is None:
            print(f"  {day['day']:28s} no curve recorded — the recording is wrong, not the day")
            continue
        walked = "  ".join(
            f"{step}:{cost:.0f}"
            for step, cost in sorted(curve.items(), key=lambda pair: float(pair[0]))
        )
        print(f"  {day['day']:28s} {day['shape']:18s} {walked}")
    shapes = [day["shape"] for day in days]
    counts = {shape: shapes.count(shape) for shape in dict.fromkeys(shapes)}
    print()
    print(
        f"unimodality of the kept paper, {_n(days, 'day')}: "
        + ", ".join(f"{n}x {s}" for s, n in counts.items())
    )
    unimodal = sum(1 for shape in shapes if shape in {"one dip", "monotone up", "monotone down"})
    print(
        f"  {unimodal} of {len(days)} cost surfaces are unimodal in the scale, so a descent that "
        "starts on the falling side reaches the same step and a descent that starts elsewhere"
        " does not"
    )
    from app.curated.styles import load_style

    style = load_style()
    ladder = list(style.fit.scale_steps)
    print(
        "projected if the ladder could be narrowed per candidate (from the stored curves,"
        " not measured):"
    )
    for label, keep in (
        ("B prune", lambda curve: pruned_steps(curve, ladder, _floor(style))),
        ("C descent", None),
        ("C cold", None),
    ):
        ratios = []
        for day in days:
            full = day["strategies"][0]
            start = full["step"] if label != "C cold" else day["cold_step"]
            curves = [
                {float(step): cost for step, cost in curve.items()}
                for curve in full["curves"].values()
                if len(curve) == len(ladder)
            ]
            walked = sum(len(curve) for curve in curves)
            if not walked:
                continue
            if keep is not None:
                kept = sum(len(keep(curve)) for curve in curves)
            else:
                kept = sum(len(descent(curve, start, ladder)) for curve in curves)
            ratios.append((kept, walked))
        if not ratios:
            continue
        kept_total = sum(kept for kept, _walked in ratios)
        walked_total = sum(walked for _kept, walked in ratios)
        reference = sum(day["strategies"][0]["composes"] for day in days)
        print(
            f"  {label:10s} {kept_total}/{walked_total} step-compositions kept "
            f"({100 * kept_total / walked_total:.0f}%): "
            f"{round(reference * kept_total / walked_total)} of {reference} composes on these days"
        )
    print()
    print("every step walk recorded, not only the kept paper (the surface C would descend):")
    census: dict[str, int] = {}
    walked_curves = 0
    for day in days:
        full = day["strategies"][0]
        curves = [
            {float(step): cost for step, cost in curve.items()}
            for curve in full["curves"].values()
            if len(curve) == len(ladder)
        ]
        shapes = [classify(curve) for curve in curves]
        walked_curves += len(shapes)
        for shape in shapes:
            census[shape] = census.get(shape, 0) + 1
        counted = ", ".join(f"{shapes.count(shape)}x {shape}" for shape in dict.fromkeys(shapes))
        print(f"  {day['day']:28s} {len(shapes)} walks: {counted}")
    print(
        f"  total: {walked_curves} walks, "
        + ", ".join(f"{count}x {shape}" for shape, count in census.items())
    )
    print()
    for label in ("B prune", "C descent", "C cold"):
        identical = sum(1 for day in days if day["reader"][label]["identical"])
        same_pages = sum(1 for day in days if day["reader"][label].get("pages_same"))
        composes = sum(
            day["strategies"][1 + ("B prune", "C descent", "C cold").index(label)]["composes"]
            for day in days
        )
        reference = sum(day["strategies"][0]["composes"] for day in days)
        seconds = sum(
            day["strategies"][1 + ("B prune", "C descent", "C cold").index(label)]["seconds"]
            for day in days
        )
        baseline = sum(day["strategies"][0]["seconds"] for day in days)
        landed = sum(
            1 for day in days if day["reader"][label]["step"] == day["strategies"][0]["step"]
        )
        print(
            f"{label:10s} plan-identical {identical}/{len(days)}, pages identical "
            f"{same_pages}/{len(days)}, same step {landed}/{len(days)}, "
            f"{composes} composes against {reference} ({composes - reference:+d}), "
            f"{seconds:.2f}s against {baseline:.2f}s"
        )
    return 0


# ---------------------------------------------------------------------- the falsifier and the cache


def selftest() -> int:
    """The policies' own falsifier, printed here so one command answers "can this fail?".

    No corpus and no compose: a few milliseconds. If the two-valley line cannot be shown to
    fail, nothing that reuses a descent proves anything.
    """
    broken = failures()
    for line in broken:
        print(f"FAIL  {line}")
    if broken:
        return 1
    print("PASS  one dip: a descent from 0 reaches -0.5")
    print("PASS  two valleys: a descent from 0 stops at +0.5 while the cheapest step is -1")
    print("PASS  classify: one dip, 2 valleys, flat within 1%, monotone down")
    print("PASS  prune: keeps the cheapest step, never excludes it, and bounds nothing below cost")
    print("PASS  a descent's union subset still contains the true minimum")
    return 0


def cache_probe(name: str) -> int:
    """Compose one day twice in one process: does an exact-key memo buy anything, and is it safe?"""
    from app.curated.dev.review import real_day_plans
    from app.curated.styles import load_style

    style = load_style()
    entries = [entry for entry in real_day_plans() if entry[0] == name]
    if not entries:
        raise SystemExit(f"fit_showcase: no captured day named {name!r}")
    _name, plan, pool = entries[0]
    facts = {one.item_id: one for one in pool}
    cuts = cuts_for(style)
    meter = Meter()
    book._compose_at = meter.compose_at
    book._cost = meter.cost
    try:
        first = book.compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
        cold = meter.composes
        second = book.compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
    finally:
        book._compose_at = _COMPOSE_AT
        book._cost = _COST
    same = plan_hash(first) == plan_hash(second)
    print(
        f"{name}: {cold} compositions cold, {meter.hits} hits on the second pass, "
        f"identical plan: {same}"
    )
    return 0 if same else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--day", action="append", default=[], help="a captured day to measure")
    parser.add_argument(
        "--cold-step", type=float, default=0.0, help="the step the previous day kept"
    )
    parser.add_argument("--report", action="store_true", help="print the table of measured days")
    parser.add_argument("--selftest", action="store_true", help="the descent's own falsifier")
    parser.add_argument("--cache-probe", help="compose this day twice in one process")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    if args.cache_probe:
        return cache_probe(args.cache_probe)
    if args.report:
        return report()
    if not args.day:
        parser.print_help()
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    unproved = 0
    for name in args.day:
        measured = measure(name, args.cold_step)
        path = OUT / f"{name}.json"
        path.write_text(json.dumps(measured, indent=1, sort_keys=True))
        full = measured["strategies"][0]
        print(
            f"{name}: A {full['composes']} composes {full['seconds']:.2f}s {full['pages']} pages "
            f"step {full['step']:+g}, surface {measured['shape']} -> {path}"
        )
        if not measured["winner_curve"]:
            print(f"{name}: no winner curve recorded, the day is not evidence", file=sys.stderr)
            unproved += 1
    return 1 if unproved else 0


if __name__ == "__main__":
    raise SystemExit(main())
