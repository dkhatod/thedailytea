"""The page lint: no lane shoots a sheet with a NEW fault the machine could have caught.

Owner decision 13 (23 November): intersecting text boxes, an empty grid cell, a closing
field past its limit, text under 4.5:1 and more than one page number are known faults, and
a lane that shoots a sheet carrying one has spent the owner's eye review on a bug the
machine could have caught. The rules are the critic's (this module judges nothing); this
is the gate that turns their findings into a verdict:

    uv run --project backend python -m app.curated.probes.pagelint

It composes exactly what the review station shoots — every fixture edition and every
corpus day, as the legacy paper and as the desk paper, in every frame the style declares,
with the station's own goodbye — runs the critic, and counts each fault in the five
classes as a line: day, frame, page, code, params. The counts are compared with the
checked-in debt baseline (the ratchet in `scripts/check_sizes.py`): an unchanged or
shrinking debt passes, a new or increased fault fails. `--strict` demands zero faults.
Corpus prose never prints: the lines carry ids, geometry and counts only.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style
from app.curated.critic import check
from app.curated.critic.rhythm import score as rhythm_score
from app.curated.errors import Refusal
from app.curated.flow import FlowError, compose, cuts_for
from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts
from app.curated.probes.review import _corpus_plans, _placed, _station_goodbye
from app.curated.styles import load_style

#: The debt file travels with the code: a row is counted only when it is still true.
BASELINE = Path(__file__).with_name("pagelint_baseline.json")
BASELINE_SCHEMA = 1

#: The five classes the owner named (decision 13). A finding outside them is the critic's
#: cost to the search; a finding inside them is a fault no sheet may carry.
LINT_CODES = frozenset(
    (
        "overlap.two_boxes",
        "rhythm.empty_cell",
        "fill.field_over_limit",
        "text_contrast.below_floor",
        "furniture.two_numbers",
    )
)


def lint_rows(rows: Sequence[object], *, day: str, frame: str) -> list[str]:
    """One line per finding in the five classes: day, frame, page, code, params."""
    lines: list[str] = []
    for row in rows:
        if row.code not in LINT_CODES:  # type: ignore[attr-defined]
            continue
        page = f"p{row.page}" if row.page is not None else "edition"  # type: ignore[attr-defined]
        params = " ".join(f"{key}={value}" for key, value in row.params.items())  # type: ignore[attr-defined]
        lines.append(f"[pagelint] {day} {frame} {page} {row.code} {params}".rstrip())
    return lines


def failed(lines: Sequence[str]) -> bool:
    """Whether the strict gate refuses: any line is a fault the owner already knows about."""
    return bool(lines)


def read_baseline(path: Path = BASELINE) -> dict[str, int]:
    """The recorded debt: one count per full fault line."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema") != BASELINE_SCHEMA:
        raise ValueError(f"{path}: unknown pagelint baseline schema")
    return {str(row): int(count) for row, count in document["rows"].items()}


def debt_key(line: str) -> str:
    """The recorded key: day, frame, page and code — the params are diagnostic only.

    A page with 171 stacked overlaps is one debt row counted 171 times, not 171 keys.
    When the composer fixes one of several faults on that page, the count shrinks and the
    baseline tells the lane to record the fix. Refusals carry no params and keep the line.
    """
    parts = line.split()
    if len(parts) > 4 and parts[0] == "[pagelint]":
        return "|".join(parts[1:5])
    return line


def write_baseline(lines: Sequence[str], path: Path = BASELINE) -> None:
    """Record today's debt; called only on the full corpus, never on a subset."""
    counts = Counter(debt_key(line) for line in lines)
    payload = {"schema": BASELINE_SCHEMA, "rows": dict(sorted(counts.items()))}
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def compare_baseline(
    lines: Sequence[str], baseline: Mapping[str, int]
) -> tuple[list[tuple[str, int, int]], list[tuple[str, int, int]]]:
    """(new or increased, fixed or shrunk) rows as (key, today, baseline)."""
    actual = Counter(debt_key(line) for line in lines)
    recorded = Counter(baseline)
    new = [
        (row, actual[row], recorded[row]) for row in sorted(actual) if actual[row] > recorded[row]
    ]
    fixed = [
        (row, actual[row], recorded[row]) for row in sorted(recorded) if recorded[row] > actual[row]
    ]
    return new, fixed


def verdict(
    lines: Sequence[str], baseline: Mapping[str, int], *, strict: bool = False
) -> tuple[int, list[str]]:
    """Exit code and one line per change: 1 only for a new or increased fault."""
    if strict:
        return (1 if lines else 0), []
    new, fixed = compare_baseline(lines, baseline)
    examples = {debt_key(line): line for line in lines}
    out = [f"[pagelint] NEW ({now} > {was}) {row} | {examples[row]}" for row, now, was in new]
    out += [f"[pagelint] FIXED ({now} < {was}) {row}" for row, now, was in fixed]
    if new:
        out.append(
            f"[pagelint] {len(new)} new or increased row(s); gate fails. "
            "Fix the page, then shrink the debt with --write-baseline."
        )
    else:
        out.append(
            f"[pagelint] {len(lines)} known fault(s); gate passes; "
            f"{len(fixed)} fixed row(s) to record with --write-baseline."
        )
    return (1 if new else 0), out


def lint_edition(
    name: str,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    *,
    frames: Sequence[str] = (),
) -> list[str]:
    """One edition's faults in the five classes, composed and judged as the station does."""
    cuts = cuts_for(style)
    goodbye = _station_goodbye(plan)
    lines: list[str] = []
    for frame in frames or [frame.frame_id for frame in style.frames]:
        try:
            composed = compose(
                style=style,
                plan=plan,
                facts=facts,
                cuts=cuts,
                frame_id=frame,
                judge=rhythm_score,
                goodbye=goodbye,
            )
        except (Refusal, FlowError) as refusal:
            # The engine declining to compose is not a page fault, but the lane cannot
            # shoot it either: the gate names it and fails the same way.
            lines.append(f"[refused] {name} {frame} {refusal}")
            continue
        lines += lint_rows(check(composed, plan, facts, style), day=name, frame=frame)
    return lines


def _editions(style: Style) -> list[tuple[str, EditorialPlan, dict[str, ItemFacts]]]:
    """Every edition the station composes: the fixtures, then every corpus day, both papers."""
    out: list[tuple[str, EditorialPlan, dict[str, ItemFacts]]] = []
    pool = fixture_facts()
    for plan in fixture_editions():
        out.append(
            (
                plan.edition_id,
                plan,
                {item_id: pool[item_id] for item_id in _placed(plan) if item_id in pool},
            )
        )
    for name, plan, facts in _real_days(style):
        out.append((name, plan, {fact.item_id: fact for fact in facts}))
    return out


def _real_days(style: Style) -> Sequence[tuple[str, EditorialPlan, list[ItemFacts]]]:
    """Each captured day as the legacy paper and as the desk paper, when the corpus exists."""
    from app.curated.probes.review import CORPUS

    if not CORPUS.is_dir():
        return []
    return [
        *_corpus_plans(CORPUS, tag="", desks=False),
        *_corpus_plans(CORPUS, tag="-desks", desks=True),
    ]


def main(argv: Sequence[str] | None = None) -> int:
    """The ratchet: fail on a new or increased fault, and name what was fixed."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--day", help="lint only editions whose name contains this")
    parser.add_argument("--frames", help="comma-separated frame ids to compose")
    parser.add_argument("--baseline", type=Path, default=BASELINE, help="the debt file")
    parser.add_argument(
        "--write-baseline", action="store_true", help="record today's full-corpus debt"
    )
    parser.add_argument("--strict", action="store_true", help="fail on any fault")
    args = parser.parse_args(argv)
    if args.write_baseline and (args.day or args.frames):
        parser.error("--write-baseline needs the full corpus: no --day or --frames")
    if args.write_baseline and args.strict:
        parser.error("--write-baseline and --strict are different gates")
    style = load_style("magazine")
    frames = tuple(filter(None, args.frames.split(","))) if args.frames else ()
    lines: list[str] = []
    for name, plan, facts in _editions(style):
        if args.day and args.day not in name:
            continue
        lines += lint_edition(name, plan, facts, style, frames=frames)
    if args.write_baseline:
        write_baseline(lines, args.baseline)
        print(f"[pagelint] recorded {len(lines)} row(s) in {args.baseline}")
        return 0
    if not args.baseline.is_file():
        print(f"[pagelint] no baseline at {args.baseline}; run --write-baseline")
        return 1
    code, out = verdict(lines, read_baseline(args.baseline), strict=args.strict)
    for line in out:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
