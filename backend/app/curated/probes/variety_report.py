"""The variety measure over the corpus: how alike our papers are, and in which parts.

The critic proves an edition is right; `app.curated.critic.variety` measures how far one
edition is from another. This command composes every edition the tree can compose — the
fixture editions, then the owner's private days when `harness-local/corpus/real/` is
here — and prints what the measure reads:

    uv run python -m app.curated.probes.variety_report

One frame, because a signature is about what the edition says, not which box draws it.
The table of repeats is the useful half: "the same cover shape on 9 of 14 days" is a
sentence the owner can act on, where one distance number is not. Nothing here is written
to disk and nothing is committed.

The fixture material and the private days are read with `app.curated.probes.review`'s own
loaders: one way to load the corpus, or the two would drift. `corpus` is also what the
test uses, so the pinned baseline and this printout measure the same editions.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from typing import Literal

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.critic.rhythm import score as rhythm_score
from app.curated.critic.variety import Signature, distance, matrix, parts, signature
from app.curated.errors import Refusal
from app.curated.flow import FlowError, compose, cuts_for
from app.curated.probes.review import _fixture_editions, _fixture_facts, _placed, _real_days
from app.curated.styles import load_style

#: Which corpus an edition came from: the committed fixtures, or the owner's private days.
Kind = Literal["fixture", "real"]


@dataclass(frozen=True)
class Composed:
    """One edition the measure reads, with the day it is about."""

    kind: Kind
    day: date
    edition_id: str
    page_plan: PagePlan


@dataclass(frozen=True)
class Corpus:
    """Every edition that composed, in day order, and the ones that refused with a reason."""

    editions: tuple[Composed, ...]
    refusals: tuple[tuple[str, str], ...]


def corpus(frame_id: str = "a4") -> Corpus:
    """Compose the fixture editions and, when it is here, every private day.

    An edition that refuses to compose is recorded with its reason, not dropped: the
    station's rule (`review.py`) is that the corpus shows what the engine did.
    """
    style = load_style()
    cuts = cuts_for(style)
    fixtures = _fixture_facts()
    composed: list[Composed] = []
    refusals: list[tuple[str, str]] = []

    def compose_one(kind: Kind, plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> None:
        """Compose one editorial plan into `composed`, or its refusal into `refusals`."""
        try:
            page_plan = compose(
                style=style,
                plan=plan,
                facts=facts,
                cuts=cuts,
                frame_id=frame_id,
                judge=rhythm_score,
            )
        except (Refusal, FlowError) as refusal:
            refusals.append((plan.edition_id, str(refusal)))
            return
        composed.append(Composed(kind, plan.date, plan.edition_id, page_plan))

    for plan in _fixture_editions():
        placed = {item_id: fixtures[item_id] for item_id in _placed(plan) if item_id in fixtures}
        compose_one("fixture", plan, placed)
    for _name, plan, pool in _real_days():
        compose_one("real", plan, {item.item_id: item for item in pool})
    return Corpus(
        editions=tuple(sorted(composed, key=lambda entry: (entry.day, entry.edition_id))),
        refusals=tuple(refusals),
    )


def report(entries: Sequence[Composed]) -> list[str]:
    """The whole table, as lines: what repeats, the matrix, and the consecutive distances."""
    signatures = [signature(entry.page_plan) for entry in entries]
    kinds = Counter(entry.kind for entry in entries)
    lines = [
        f"{len(entries)} editions ({kinds['fixture']} fixture, {kinds['real']} real)",
        "",
        *_shape_lines(signatures),
        "",
        *_repeat_lines(signatures),
        "",
        *_matrix_lines(signatures),
        "",
        *_consecutive_lines(entries, signatures),
        "",
        *_summary_lines(entries, signatures),
    ]
    return lines


def _shape_lines(signatures: Sequence[Signature]) -> list[str]:
    """One line per edition: its length, its cover and its picture share."""
    return [
        "EDITION SHAPE",
        *(
            f"  {one.edition_id:26s} pages={one.page_count:3d} pictures={one.picture_share:.2f}"
            f"  cover={one.cover.lead_kind}/{_picture_word(one.cover.picture)}"
            f"/{'+'.join(one.cover.blocks) or 'none'}"
            for one in signatures
        ),
    ]


def _picture_word(drawn: bool) -> str:
    """Whether the cover draws a picture, in a word for the table."""
    return "picture" if drawn else "no picture"


def _repeat_lines(signatures: Sequence[Signature]) -> list[str]:
    """What repeats: the cover shapes, the page kinds, and the arc's first and last page."""
    covers = Counter(one.cover for one in signatures)
    labels = Counter(label for one in signatures for label in one.page_labels)
    pages = sum(labels.values())
    lines = [f"WHAT REPEATS (of {len(signatures)} editions)", "  cover shapes:"]
    lines += [
        f"    {count:2d}  {cover.lead_kind}/{_picture_word(cover.picture)}/{'+'.join(cover.blocks)}"
        for cover, count in covers.most_common()
    ]
    lines.append(f"  lead kinds: {_counts(Counter(one.cover.lead_kind for one in signatures))}")
    unnamed = labels.get("body", 0)
    lines.append(f"  pages with no section named: {unnamed} of {pages}")
    lines.append(f"  second page: {_counts(Counter(one.page_labels[1] for one in signatures))}")
    lines.append(f"  last page: {_counts(Counter(one.page_labels[-1] for one in signatures))}")
    arcs = len({one.page_labels for one in signatures})
    lines.append(f"  distinct page arcs: {arcs} of {len(signatures)}")
    return lines


def _counts(counts: Counter[str]) -> str:
    """A counter as `name 4, name 2`, most common first."""
    return ", ".join(f"{name} {count}" for name, count in counts.most_common())


def _matrix_lines(signatures: Sequence[Signature]) -> list[str]:
    """The full matrix, numbered so the header fits on a line."""
    names, cells = matrix(signatures)
    lines = ["DISTANCE MATRIX (0 same, 1 fully apart)"]
    lines += [f"  {number:2d} {name}" for number, name in enumerate(names, 1)]
    lines.append("      " + " ".join(f"{number:5d}" for number in range(1, len(names) + 1)))
    lines += [
        f"  {number:2d}  " + " ".join(f"{value:5.2f}" for value in row)
        for number, row in enumerate(cells, 1)
    ]
    return lines


def day_pairs(entries: Sequence[Composed]) -> list[tuple[Composed, Composed]]:
    """Each captured day against the next one, and never a day against itself.

    `entries` are in day order. A day the station composes twice — the plain day and its
    desks version, or a re-fetch — is the same day re-shot, not the next day: the first
    edition of each day stands for that day, so the series measures the paper's pacing from
    one day to the next and not the corpus's construction.
    """
    firsts: list[Composed] = []
    for entry in entries:
        if not firsts or firsts[-1].day != entry.day:
            firsts.append(entry)
    return list(pairwise(firsts))


def _consecutive_lines(entries: Sequence[Composed], signatures: Sequence[Signature]) -> list[str]:
    """Each captured day against the next, with the parts that stayed or moved."""
    days = [entry for entry in entries if entry.kind == "real"]
    pairs = day_pairs(days)
    by_id = {one.edition_id: one for one in signatures}
    lines = ["CONSECUTIVE DAYS (private corpus, in day order)"]
    for first, second in pairs:
        one, two = by_id[first.edition_id], by_id[second.edition_id]
        moved = " ".join(f"{name}={value:.2f}" for name, value in parts(one, two).items())
        lines.append(
            f"  {first.day} -> {second.day}  {first.edition_id} -> {second.edition_id}"
            f"  d={distance(one, two):.3f}  {moved}"
        )
    return lines


def _summary_lines(entries: Sequence[Composed], signatures: Sequence[Signature]) -> list[str]:
    """The one-number answers, and which part of the distance moves least across the corpus."""
    by_id = {one.edition_id: one for one in signatures}
    pairs = [
        (first, second)
        for index, first in enumerate(signatures)
        for second in signatures[index + 1 :]
    ]
    if not pairs:
        return ["SUMMARY", "  one edition: nothing to compare"]
    means = {
        name: sum(parts(first, second)[name] for first, second in pairs) / len(pairs)
        for name in parts(signatures[0], signatures[-1])
    }
    values = [distance(first, second) for first, second in pairs]
    lines = [
        "SUMMARY",
        f"  all pairs: mean {sum(values) / len(values):.3f}, closest {min(values):.3f},"
        f" widest {max(values):.3f}",
        "  mean distance by part, smallest first (a small part is what repeats):",
        *(
            f"    {name:10s} {value:.3f}"
            for name, value in sorted(means.items(), key=lambda pair: pair[1])
        ),
    ]
    real = [entry for entry in entries if entry.kind == "real"]
    consecutive = [
        distance(by_id[first.edition_id], by_id[second.edition_id])
        for first, second in pairwise(real)
    ]
    if consecutive:
        lines.append(
            f"  consecutive days: mean {sum(consecutive) / len(consecutive):.3f},"
            f" closest {min(consecutive):.3f}, widest {max(consecutive):.3f}"
        )
    return lines


def main(argv: Sequence[str] | None = None) -> None:
    """Print the variety measure of every edition the corpus can compose."""
    parser = argparse.ArgumentParser(description="Print the corpus's variety measure.")
    parser.add_argument("--frame", default="a4", help="the frame to compose (default: a4)")
    frame_id = parser.parse_args(argv).frame
    measured = corpus(frame_id)
    for line in report(measured.editions):
        sys.stdout.write(f"{line}\n")
    for edition_id, reason in measured.refusals:
        sys.stdout.write(f"refused: {edition_id}: {reason}\n")


if __name__ == "__main__":
    main()
