"""Which features the reader opened, over the paper's last few editions (ADR-0096 §3c).

§7.3 makes "which featured items the reader opened" the measure the points system and any
later model is checked against. `item_reads` is the record; this is the read over it, joining
each edition's frozen `composition_plan` to the opens:

    uv run python -m app.curated.probes.outcomes --user dkat
    uv run python -m app.curated.probes.outcomes --user dkat --editions 30

Evidence tooling, not product code: it starts no route, writes no file, holds no state, and
prints counts and ids only. No title, deck, body or url is read, and nothing logs an item.

`summarise` is pure and takes the rows the statement returns, so the printable answer is
testable without a database. The statement is one read, scoped by `user_id`; editions are the
user's own, and a paper's back numbers are its own record (`docs/data-model.md` §8).
"""

from __future__ import annotations

import argparse
import sys
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, TextIO

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.config import load_settings
from app.db import create_sync_engine_from_settings

#: §14.4 reads 14 editions; the outcome read uses the same window, so the two agree.
DEFAULT_EDITIONS = 14

#: The last `editions` editions that hold a curated plan, each feature with its desk and whether
#: this reader opened it. The desk is looked up in the desk plan that owns the feature id; an
#: edition whose plan predates desks answers no desk, and the row says so instead of guessing.
_ROWS = text(
    """
    WITH recent AS (
        SELECT id, number, local_date, composition_plan
        FROM editions
        WHERE user_id = :user_id
          AND composition_version LIKE 'curated/%'
        ORDER BY number DESC
        LIMIT :editions
    )
    SELECT r.number,
           r.local_date,
           f.value ->> 'item_id' AS item_id,
           (f.value ->> 'weight')::int AS weight,
           (
               SELECT d.value ->> 'desk_id'
               FROM jsonb_array_elements(
                        COALESCE(r.composition_plan -> 'editorial' -> 'desks', '[]'::jsonb)
                    ) AS d
               WHERE (d.value -> 'features') @> jsonb_build_array(f.value ->> 'item_id')
               LIMIT 1
           ) AS desk,
           EXISTS (
               SELECT 1 FROM item_reads ir
               WHERE ir.user_id = :user_id
                 AND ir.edition_id = r.id
                 AND ir.item_id = (f.value ->> 'item_id')::uuid
                 -- An open is an open: a row that exists because a page was seen unopened is a
                 -- pass, and §7.3 measures opens (ADR-0096 amendment 1 §2, §3.2).
                 AND ir.read_at IS NOT NULL
           ) AS opened
    FROM recent r
    CROSS JOIN LATERAL jsonb_array_elements(
        COALESCE(r.composition_plan -> 'editorial' -> 'features', '[]'::jsonb)
    ) WITH ORDINALITY AS f(value, ord)
    ORDER BY r.number DESC, f.ord
    """
)


@dataclass(frozen=True)
class FeatureOpen:
    """One feature the edition printed, and whether this reader opened it."""

    item_id: str
    weight: int
    desk: str | None
    opened: bool


@dataclass(frozen=True)
class EditionOutcome:
    """One edition's features in the order the plan printed them."""

    number: int
    day: date
    features: tuple[FeatureOpen, ...]

    @property
    def opened(self) -> int:
        return sum(1 for feature in self.features if feature.opened)


def summarise(rows: Iterable[Sequence[Any]]) -> tuple[EditionOutcome, ...]:
    """Group the statement's rows by edition, newest first, keeping the plan's order."""
    grouped: dict[int, tuple[date, list[FeatureOpen]]] = {}
    for number, day, item_id, weight, desk, opened in rows:
        _, features = grouped.setdefault(number, (day, []))
        features.append(FeatureOpen(str(item_id), int(weight), desk, bool(opened)))
    return tuple(
        EditionOutcome(number, day, tuple(features)) for number, (day, features) in grouped.items()
    )


def read(
    connection: Connection, *, user_id: uuid.UUID, editions: int
) -> tuple[EditionOutcome, ...]:
    """The outcomes of the user's last `editions` curated editions."""
    held = connection.execute(_ROWS, {"user_id": user_id, "editions": editions}).all()
    return summarise(held)


def _user_id(connection: Connection, username: str) -> uuid.UUID | None:
    row = connection.execute(
        text("SELECT id FROM users WHERE username = :username"), {"username": username}
    ).first()
    return row[0] if row else None


def print_outcomes(outcomes: Iterable[EditionOutcome], out: TextIO | None = None) -> None:
    """Counts and ids only: what the measure needs, and nothing the paper writes."""
    write = (out or sys.stdout).write
    held = list(outcomes)
    printed = sum(len(edition.features) for edition in held)
    opened = sum(edition.opened for edition in held)
    for edition in held:
        write(
            f"#{edition.number} {edition.day.isoformat()}: "
            f"opened {edition.opened} of {len(edition.features)}\n"
        )
        for feature in edition.features:
            mark = "opened" if feature.opened else "  --  "
            desk = feature.desk or "no desk"
            write(f"  {mark}  w{feature.weight:<3} {desk:<10} {feature.item_id}\n")
    write(f"\n{opened} of {printed} features opened over {len(held)} editions\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Which features the reader opened, and when.")
    parser.add_argument("--user", required=True, help="the reader's username")
    parser.add_argument(
        "--editions",
        type=int,
        default=DEFAULT_EDITIONS,
        help=f"how many recent editions to read (default {DEFAULT_EDITIONS})",
    )
    args = parser.parse_args(argv)

    engine = create_sync_engine_from_settings(load_settings())
    try:
        with engine.connect() as connection:
            user_id = _user_id(connection, args.user)
            if user_id is None:
                sys.stderr.write(f"no reader named {args.user!r}\n")
                return 1
            outcomes = read(connection, user_id=user_id, editions=args.editions)
    finally:
        engine.dispose()
    if not outcomes:
        sys.stdout.write("no curated editions yet: nothing has been composed for this reader\n")
        return 0
    print_outcomes(outcomes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
