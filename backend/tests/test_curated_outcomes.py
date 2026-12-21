"""The outcome read's pure half (ADR-0096 §3c): rows in, editions out.

The statement is proved against a stored plan in `test_reads.py` (slow, real Postgres). This
file proves the part that needs no database: the rows are grouped per edition, newest first,
in the order the plan printed them, and an open is counted as one. That is the measure §7.3
names, and a reader asks it for counts and ids — nothing here reads an item's text.
"""

from __future__ import annotations

import uuid
from datetime import date

from app.curated.probes.outcomes import EditionOutcome, print_outcomes, summarise

DAY = date(2026, 11, 22)
ONE, TWO, THREE = (str(uuid.uuid4()) for _ in range(3))


def test_features_keep_the_plan_order_inside_their_edition() -> None:
    outcomes = summarise(
        [
            (3, DAY, ONE, 7, "read", True),
            (3, DAY, TWO, 2, "watch", False),
            (2, date(2026, 11, 21), THREE, 4, None, False),
        ]
    )

    assert [edition.number for edition in outcomes] == [3, 2]
    assert [(f.item_id, f.weight, f.desk, f.opened) for f in outcomes[0].features] == [
        (ONE, 7, "read", True),
        (TWO, 2, "watch", False),
    ]
    # A plan that predates desks answers no desk, and says so instead of guessing one.
    assert outcomes[1].features[0].desk is None


def test_the_opened_count_is_the_measure() -> None:
    outcomes = summarise(
        [
            (3, DAY, ONE, 7, "read", True),
            (3, DAY, TWO, 2, "watch", True),
            (3, DAY, THREE, 1, "read", False),
        ]
    )

    assert outcomes[0].opened == 2
    assert len(outcomes[0].features) == 3


def test_no_curated_edition_is_an_empty_answer_not_an_error() -> None:
    assert summarise([]) == ()


def test_the_printout_is_counts_and_ids_only(capsys) -> None:
    outcome = EditionOutcome(3, DAY, summarise([(3, DAY, ONE, 7, "read", True)])[0].features)

    print_outcomes([outcome])

    printed = capsys.readouterr().out
    assert "#3 2026-11-22: opened 1 of 1" in printed
    assert f"opened  w7   read       {ONE}" in printed
    assert "1 of 1 features opened over 1 editions" in printed
