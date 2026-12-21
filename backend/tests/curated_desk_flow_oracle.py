"""Day x frame oracle and per-day loaders for `test_curated_desk_flow`.

The real-corpus half of that file used to load every captured plan into each node and loop
all days inside two frame-only nodes; one node composed 16 desk days and the faulthandler
guard (600 s, exit) killed its worker. This module keeps the same assertions but makes each
node one stable `(day, frame)`:

- **The expected day set is independent of the generator.** It comes from the raw
  `CORPUS`/`REFETCHED` directory listing plus the legacy `review.real_day_plans()`
  eligibility frozen at `685f8aefd` (the 16 `-desks` plans with a non-empty desk list).
  The 14 legacy plans without desks are an explicit exclusion set, never a lost day.
- **One day is loaded and copied per reader.** `day_reader` builds only the named day
  through `one_day_edition` (raw file + measured overlay + house style + editor) and hands
  back a deep copy; a reader that edits its facts cannot reach a peer or the snapshot.
- **Composition is shared per run/process, never mutated.** `composed_copy` caches the
  immutable `flow.compose` result for `(day, frame, legacy)` so the second test reuses the
  first test's desk composition, and a refetched desk day reuses the legacy day's compose.
  Every reader receives a deep copy.
- **Coverage cannot hide an incomplete pass.** `coverage_failures` and
  `matrix_failures` compare the observed parameter multiset against the independent
  expected set; adding a bad late day, dropping one or duplicating one fails even when every
  executed node is green.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from copy import deepcopy
from functools import cache
from pathlib import Path

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
from app.curated.flow.edition_sections import build
from app.curated.probes.day_source import MEASURED
from app.curated.probes.review import CORPUS, REFETCHED, one_day_edition
from app.curated.styles import load_style

STYLE = load_style()
CUTS = cuts_for(STYLE)
FRAMES = ("a4", "phone")
SKIP_REASON = "the private corpus is not available"

# why: legacy review.real_day_plans() eligibility at 685f8aefd · test owner
FROZEN_ELIGIBLE = frozenset(
    {
        "fullstory-2026-11-16-desks",
        "heavy-2026-11-14-desks",
        "live-2026-11-16-desks",
        "live-2026-11-28-events-desks",
        "live-2026-11-28-repaired-desks",
        "live-2026-11-28-desks",
        "nopictures-2026-11-13-desks",
        "quiet-2026-11-10-desks",
        "room-wire-2026-12-02-desks",
        "room-wire-mid-2026-12-02-desks",
        "room-wire-one-2026-12-02-desks",
        "room-wire-quiet-2026-12-02-desks",
        "watching-2026-11-15-desks",
        "watching-2026-11-28-desks",
        "fullstory-2026-11-16-refetched-desks",
        "live-2026-11-16-refetched-desks",
    }
)

# why: legacy plans without desks at 685f8aefd, excluded from the desk loop · test owner
FROZEN_LEGACY_NO_DESKS = frozenset(
    {
        "fullstory-2026-11-16",
        "heavy-2026-11-14",
        "live-2026-11-16",
        "live-2026-11-28-events",
        "live-2026-11-28-repaired",
        "live-2026-11-28",
        "nopictures-2026-11-13",
        "quiet-2026-11-10",
        "room-wire-2026-12-02",
        "room-wire-mid-2026-12-02",
        "room-wire-one-2026-12-02",
        "room-wire-quiet-2026-12-02",
        "watching-2026-11-15",
        "watching-2026-11-28",
    }
)

# why: cheap eligible day for the copy-isolation witness · test owner
WITNESS_DAY = "nopictures-2026-11-13-desks"

type Day = tuple[EditorialPlan, dict[str, ItemFacts]]


def raw_desk_days() -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The raw CORPUS/REFETCHED listing as desk names, and any duplicate stems."""
    names: list[str] = []
    for directory in (CORPUS, REFETCHED):
        if not directory.is_dir():
            continue
        names.extend(f"{path.stem}-desks" for path in sorted(directory.glob("*.json")))
    unique = sorted(dict.fromkeys(names))
    duplicates = tuple(sorted({one for one in names if names.count(one) > 1}))
    return tuple(unique), duplicates


def eligible_days() -> tuple[str, ...]:
    """Stable day IDs for parametrization: raw inventory filtered by frozen eligibility."""
    raw, _duplicates = raw_desk_days()
    return tuple(one for one in raw if one in FROZEN_ELIGIBLE)


def legacy_name_for(desk_name: str) -> str:
    """The original pairing: strip `-desks` and refetch version before looking up legacy."""
    return desk_name.replace("-desks", "").replace("-refetched", "")


def coverage_failures(observed: Sequence[str], expected: Sequence[str]) -> list[str]:
    """Multiset comparison: missing, extra or duplicated day IDs all fail."""
    failures: list[str] = []
    seen: set[str] = set()
    duplicates: set[str] = set()
    for one in observed:
        if one in seen:
            duplicates.add(one)
        seen.add(one)
    if duplicates:
        failures.append(f"duplicate days: {sorted(duplicates)}")
    missing = sorted(set(expected) - seen)
    if missing:
        failures.append(f"missing days: {missing}")
    extra = sorted(seen - set(expected))
    if extra:
        failures.append(f"unexpected days: {extra}")
    return failures


def matrix_failures(
    observed: Iterable[tuple[str, str]],
    expected_days: Sequence[str],
    frames: Sequence[str] = FRAMES,
) -> list[str]:
    """Every expected day must appear once per ordered frame; nothing else may appear."""
    expected_pairs = [(day, frame) for day in expected_days for frame in frames]
    observed_list = list(observed)
    failures = coverage_failures(
        [f"{day}/{frame}" for day, frame in observed_list],
        [f"{day}/{frame}" for day, frame in expected_pairs],
    )
    return failures


def _source(name: str) -> tuple[str, Path]:
    """(day stem, directory) for one desk or legacy name."""
    base = name.removesuffix("-desks")
    directory = REFETCHED if "-refetched" in base else CORPUS
    return base, directory


@cache
def _snapshot(name: str, desks: bool) -> Day:
    base, directory = _source(name)
    one = one_day_edition(base, directory=directory, desks=desks, measured=MEASURED)
    return one.plan, {item.item_id: item for item in one.pool}


def day_reader(name: str) -> Day:
    """One named captured day's plan and facts, copied for this reader."""
    plan, facts = _snapshot(name, True)
    return deepcopy(plan), deepcopy(facts)


def legacy_reader(name: str) -> Day:
    """One named legacy captured day (no source desks), copied for this reader."""
    plan, facts = _snapshot(name, False)
    return deepcopy(plan), deepcopy(facts)


@cache
def _composed(name: str, frame_id: str, desks: bool):
    plan, facts = _snapshot(name, desks)
    return compose(style=STYLE, plan=plan, facts=facts, frame_id=frame_id)


def composed_copy(name: str, frame_id: str, *, desks: bool = True):
    """The immutable compose result for `(name, frame)`, copied for this reader."""
    return deepcopy(_composed(name, frame_id, desks))


def desk_sections(plan: EditorialPlan, facts: dict[str, ItemFacts], frame_id: str):
    frame = next(one for one in STYLE.frames if one.frame_id == frame_id)
    return build(
        STYLE,
        plan,
        facts,
        CUTS,
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
    )


def require_corpus() -> None:
    if not CORPUS.is_dir() and not REFETCHED.is_dir():
        pytest.skip(SKIP_REASON)
