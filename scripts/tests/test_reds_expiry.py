"""A date that has gone by, at a clock a test can move: the gate warns, `make reds` refuses.

`scripts/reds.py` holds the rule (`faults`) and its routing (`split`); this file is the clock the
rule is asked under. It exists because the failure it prevents is invisible until a calendar
flips it open: `capacity-module-missing` expires 2026-12-16, and from 2026-12-17 every lane's
`verify-fast` would otherwise red on that date, for a row the lane did not touch.

FALSIFIER: give an `accepted` row an expiry of yesterday and call `reds.split` at today -- it must
come back as a lapse, named, with its reason, and never as a refusal. Then delete the `expiry` key
and it must come back as a refusal, because an acceptance with no date is not an acceptance.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))

import reds  # noqa: E402  # pyrefly: ignore[missing-import]
import reviews  # noqa: E402  # pyrefly: ignore[missing-import]
from test_reds import a_row  # noqa: E402  # pyrefly: ignore[missing-import]

#: The acceptance this gate has to survive: a real row in the shipped ledger, and its real date.
CAPACITY = "capacity-module-missing"


def test_a_date_past_an_expiry_warns_the_gate_and_fails_make_reds() -> None:
    """On 2026-12-17 the shipped row must be loud twice and fatal once.

    Three rows under one clock: the shipped acceptance past its date, a valid one, and an
    `accepted` row with no date at all. The gate names the lapsed one and carries on, refuses the
    undated one, and says nothing about the valid one; `make reds` exits 1 on the lapse alone.
    """
    shipped = next(row for row in reds.read(reds.LEDGER) if row["id"] == CAPACITY)
    accepted = shipped["accepted"]
    expiry = dt.date.fromisoformat(accepted["expiry"])
    clock = expiry + dt.timedelta(days=1)
    rows: list[dict[str, object]] = [
        shipped,
        a_row(
            id="still-accepted",
            state="accepted",
            fix_commit=None,
            accepted={"reason": "r", "expiry": (clock + dt.timedelta(days=30)).isoformat()},
        ),
        a_row(
            id="no-date",
            state="accepted",
            fix_commit=None,
            accepted={"reason": "r", "expiry": ""},
        ),
    ]

    fatal, lapsed = reds.split(rows, today=clock)

    assert not any(CAPACITY in said for said in fatal), fatal
    assert any(CAPACITY in said and accepted["reason"] in said for said in lapsed), lapsed
    assert expiry.isoformat() in " ".join(lapsed), lapsed
    assert any("no-date" in said for said in fatal), fatal
    assert not any("still-accepted" in said for said in (*fatal, *lapsed)), (fatal, lapsed)

    alone = reds.evaluate([shipped, rows[1]], set(), today=clock)
    assert alone.code == 1, alone.text()
    assert CAPACITY in alone.text() and "EXPIRED" in alone.text(), alone.text()


def test_the_two_ledgers_lapse_an_expiry_on_the_same_day(tmp_path: Path) -> None:
    """One date, two ledgers, one boundary: honoured on its expiry date, lapsed the day after.

    `reds` and `reviews` both answer "is this still accepted?", and the same date is read in both
    files, so the boundary has one owner: `expiry < today`. The *warning* windows differ, and
    rightly: reds' seven days is the census word "this week", reviews' fortnight is the lead time
    a re-run needs. That is a difference in what each reader asks, not in what a lapse is.
    """
    day = dt.date(2026, 12, 16)
    for passed, lapsed in ((0, False), (1, True)):
        today = day + dt.timedelta(days=passed)
        red_row = a_row(
            state="accepted", fix_commit=None, accepted={"reason": "r", "expiry": day.isoformat()}
        )
        found = [fault.expired for fault in reds.faults([red_row], today=today)]
        assert bool(found) is lapsed, (passed, found)
        review = reviews.check(
            [{"id": "r", "expires": day.isoformat()}], root=tmp_path, tracked=set(), today=today
        )
        assert bool(review.expired) is lapsed, (passed, review.expired)
