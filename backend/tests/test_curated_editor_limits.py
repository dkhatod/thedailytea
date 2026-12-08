"""What the paper holds back, and what it prints instead (plan §8.0, ADR-0093).

Two rules from the owner's "many kinds of data" direction (16 November 2026), each on
hand-made facts so a red test names one rule:

- **An impossible length is never a feature.** An item whose length `facts.words`'
  bounds suppressed (`length_issue`, DK0393) still prints — as a rundown row that
  states why (`length.implausible`) — and never takes room or the cover.
- **Any plugin prints.** An item the generic adapter built from the envelope
  (`ItemFacts.generic`) prints as a notice at most, and a row says where it came from
  (`facts.generic`).
"""

from __future__ import annotations

from datetime import timedelta

from app.curated.editor import PRESETS, History
from tests.curated_editor_fixtures import DAY, WHEN, edit, edition, facts, featured


def test_an_impossible_length_is_never_featured_or_led() -> None:
    """A row whose length the paper cannot use is a row: it prints, and says why.

    The facts keep `length_issue` (DK0393: a 2,496-minute PDF, a 550-minute video).
    The editor never gives such an item room, never opens the paper on it, and the
    row states the limit as a structured reason (DK0395).
    """
    plan = edit(
        edition(
            facts("read", minutes=10),
            facts(
                "pdf",
                minutes=None,
                ways=1,
                source="src2",
                creator="Bea",
                outlet="Marginalia",
                published=WHEN - timedelta(days=3),
                issue="implausible",
            ),
        )
    )
    rows = [item_id for group in plan.rundown for item_id in group.item_ids]
    assert "pdf" not in featured(plan)
    assert plan.lead != "pdf"
    assert "pdf" in rows
    reason = plan.rundown_reasons["pdf"]
    assert (reason.kind, reason.code) == ("limit", "length.implausible")


def test_a_day_of_impossible_lengths_still_prints_a_feature() -> None:
    """Negative control: the fallback feature is the longest *trusted* item, not the PDF."""
    plan = edit(
        edition(
            facts("pdf", minutes=None, ways=2, issue="implausible"),
            facts("brief", minutes=1, ways=2, source="src2", creator="Bea"),
        )
    )
    assert featured(plan) == ["brief"]
    assert plan.lead == "brief"


def test_an_item_built_from_the_envelope_says_so_on_its_row() -> None:
    """Any plugin prints: a row the generic adapter built states where it came from.

    A generic item has no body, so it prints as a notice at most; when the notices
    are spent it is a rundown row, and the row names the fallback (plan §8.0).
    """
    plan = edit(
        edition(
            facts("envelope1", minutes=None, extent="none", generic=True),
            facts(
                "envelope2",
                minutes=None,
                extent="none",
                generic=True,
                source="src2",
                creator="Bea",
                outlet="Market",
                published=WHEN - timedelta(days=2),
            ),
            preset=PRESETS["Morning tea"],
        )
    )
    rows = [item_id for group in plan.rundown for item_id in group.item_ids]
    assert rows, "the sitting's one notice leaves the other item as a row"
    for item_id in rows:
        reason = plan.rundown_reasons[item_id]
        assert (reason.kind, reason.code) == ("limit", "facts.generic")
    assert not set(featured(plan)) & set(rows)


def test_a_rundown_row_with_nothing_wrong_states_no_reason() -> None:
    """Negative control: a row the edition simply ran out of room for needs no excuse."""
    plan = edit(
        edition(
            facts("read", minutes=10),
            facts(
                "quiet",
                minutes=4,
                ways=1,
                source="src2",
                creator="Bea",
                published=WHEN - timedelta(days=2),
            ),
            history=History(featured={"quiet": DAY}),
        )
    )
    rows = [item_id for group in plan.rundown for item_id in group.item_ids]
    assert rows == ["quiet"]
    assert plan.rundown_reasons == {}
