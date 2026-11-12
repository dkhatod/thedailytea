"""The second stance: `signal`, proved on the real material (TASK-DK0344).

The owner's ruling is that two stances are enough for the next stretch, that the second is proved on
real material before the other three are written, and that it is **not** the default. This file is
the proof, and it is deliberately narrow: `signal` is one TOML file, and the grid it draws is
`furniture.page_grid`'s existing rule (a quiet role reads wide, every other page takes the stance's
count). No code decides anything new, which is the point — a stance is data.

What it does **not** do, and says so in a test of its own: it does not end the monotony of a
fourteen-page single read by putting a wider page in the middle of it. A periodic change of measure
is the interruption the owner retired on 2026-11-11 (TASK-DK0320, *a period is not a device*), and a
stance may not restore it under another name. `signal` changes the measure of the whole edition,
page for page; the run that remains is the read, and this file records it as a pass.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.composition.intent import build_intent, furniture, surface_plan
from app.composition.intent.geometry import A4
from app.composition.intent.voice import plan_shapes
from app.composition.stance import STANCE_DIR, load_stance

FREEZE = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"
SNAPSHOTS = ("long-read", "image-heavy", "sparse", "directory")
SIGNAL = load_stance(STANCE_DIR / "signal.toml")

#: The bands the stance states for itself, kept here so a change to the file has to change a test.
BAND_MULTI = (26, 45)
BAND_ONE = (52, 62)


def material(snapshot: str) -> dict:
    path = FREEZE / snapshot / "material.json"
    if not path.exists():
        pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
    return json.loads(path.read_text())


def planned(snapshot: str, *, stance: str | None = None, shape: str = "a4") -> dict:
    """One edition's plan in the stance named, or in the one the paper would choose."""
    source = material(snapshot)
    sequence = plan_shapes(source, (shape,), stance=stance)[shape]
    return surface_plan(build_intent(source, shape=shape, sequence=sequence), shape=shape)


def content(plan: dict) -> list[dict]:
    return [page for page in plan["pages"] if page["role"] != "close" and page.get("grid")]


def runs(plan: dict) -> list[list[int]]:
    """The monotone runs the plan reports, as page numbers: `review.monotone` is the number."""
    return [row["pages"] for row in (plan.get("review") or {}).get("monotone") or ()]


# --- Falsifier 1: readable columns, and no page over its box --------------


def test_every_column_signal_draws_is_inside_the_band_it_states() -> None:
    """The measure, column by column, on every real day and both shapes.

    A three-column page holds 28.6 characters, so the stance states `[26, 45]`: A4's 657.6px box
    cannot give three columns thirty (3x225 + 2x24 = 723px would be needed). The band is the
    stance's to state and the grid is held to it; what is not allowed is a column outside the band
    the stance wrote, or a page taller than its box.
    """
    assert SIGNAL.measure.columns == (3,), "the premise: signal's reading grid is three columns"
    checked = 0
    for snapshot in SNAPSHOTS:
        plan = planned(snapshot, stance="signal")
        stated = plan["body_grid"]
        # The band the edition states is the stance's, not the paper's 30-45.
        assert stated["rule"] == list(BAND_MULTI), (
            f"{snapshot}: the edition states its own band, not the paper's"
        )
        for page in plan["pages"]:
            grid = page["grid"]
            band = BAND_ONE if grid["columns"] == 1 else BAND_MULTI
            assert band[0] <= grid["characters"] <= band[1], (
                f"{snapshot} p{page['number']} ({page['role']}): "
                f"{grid['characters']} characters in a {grid['columns']}-column page, "
                f"outside {band}"
            )
            assert page["overflow_px"] == 0, (
                f"{snapshot} p{page['number']}: {page['overflow_px']}px over its box"
            )
            checked += 1
    assert checked, "some page was measured"

    # The phone is not paper: its column is narrow because the device is, and the paper's band is
    # a statement about a sheet. What the phone owes is one column and no page over its box.
    phone = planned("long-read", stance="signal", shape="phone")
    assert {page["grid"]["columns"] for page in phone["pages"] if page.get("grid")} == {1}, (
        "a phone is one column: the stance's list is about paper"
    )
    assert all(page["overflow_px"] == 0 for page in phone["pages"])


def test_a_dense_grid_draws_a_quiet_page_wide_and_a_reading_page_in_three() -> None:
    """The grid per role, which is the whole of the stance's difference from Broadside.

    **Re-recorded at `TASK-DK0355`**: the front was `{1}` ("the invitation reads wide") and is now
    `{3}` — the stance's own count. The front left `ONE_COLUMN_ROLES` because a one-column front
    did not read wide, it read *narrow*: a 439.89px column centred in a 657.64px box.
    """
    plan = planned("long-read", stance="signal")
    by_role = {}
    for page in content(plan):
        by_role.setdefault(page["role"], set()).add(page["grid"]["columns"])

    assert by_role["front"] == {3}, "the invitation reads in the paper's three columns"
    assert by_role["reading"] == {3}, "the reading page takes the stance's three columns"
    assert plan["body_grid"]["columns"] == 3
    assert plan["body_grid"]["characters"] == 28.6


# --- Falsifier 2: monotony, quoted before and after -----------------------


def test_the_long_read_run_is_quoted_before_and_after() -> None:
    """15 consecutive two-column pages become 13 consecutive three-column ones.

    The number is quoted on this material and no other claim is made: a shorter run would need a
    page in the middle of one story to change its measure, which the owner retired. A three-column
    page holds more of the story before it breaks.

    **Both ends moved at `TASK-DK0355`, and the front is the whole of the first end.** The
    broadside run was 14 pages starting at page 2, because page 1 was a one-column front; the
    front now reads in the paper's grid, so it joins the run (15).

    **The pin was also stale before this change, and by one on the dense end.** It recorded
    `signal` as 13 with 16 sheets; HEAD measures 12 with 15, from a change already committed on
    this branch. This change takes it to 13 with 15: the front joins the dense run too, and no
    sheet is gained or lost on `signal` (it is 15 either way). `broadside` is 17 either way.
    """
    before, after = planned("long-read"), planned("long-read", stance="signal")

    assert [row["shape"] for row in before["review"]["monotone"]] == [[2, 12]]
    assert [len(pages) for pages in runs(before)] == [15]
    assert runs(before)[0] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]

    assert [row["shape"] for row in after["review"]["monotone"]] == [[3, 12]]
    assert [len(pages) for pages in runs(after)] == [13]
    assert runs(after)[0] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
    assert (len(before["pages"]), len(after["pages"])) == (17, 15), (
        "the sheet count is unmoved on broadside; `signal` holds the story in two fewer"
    )


def test_the_run_that_remains_is_the_inside_of_the_paper_and_not_the_grid() -> None:
    """Thirteen pages of one measure is the plan's shape, recorded as a pass.

    Every page of the run carries the same **role**, `reading`, and the sequence planned only five
    pages (`front`, `briefs`, `reading`, `turn`, `close`): the rest are `role_for`'s continuation,
    which no stance decided. So no per-role grid can vary them, and a period inside them is the
    interruption the owner retired. This test is the sentence the report has to say.

    **Four pages became five with the allowance (TASK-DK0347, `5791e4dd`).** `pages_for` counted
    the day's items (four sheets); it counts the day's blocks and returns up to fifteen. With more
    sheets to plan the search can afford a `turn`, so the sequence names five roles instead of
    four. The run is unchanged in kind — every page of it is still `reading`.
    """
    plan = planned("long-read", stance="signal")
    source = material("long-read")
    sequence = plan_shapes(source, ("a4",), stance="signal")["a4"]
    run = set(runs(plan)[0])
    pages = [page for page in plan["pages"] if page["number"] in run]

    # **`front` joined the run at `TASK-DK0355`**, and that is the statement: the run is one *grid*
    # (three columns), and the roles inside it are the two the sequence planned — the front and the
    # continuation it hands to `role_for`. No per-role grid varies them, because neither of those
    # two narrows its body.
    assert {page["role"] for page in pages} == {"front", "reading"}, (
        "the run is two roles of one measure, not one measure of one role"
    )
    assert [page.role for page in sequence.pages] == [
        "front",
        "briefs",
        "reading",
        "turn",
        "close",
    ], "the sequence decided five pages; the rest continue them"
    assert len({page["item"] for page in pages}) > 1, (
        "more than one story is set in the run: it is the paper's inside, not one item's pages"
    )


def test_signal_puts_no_period_in_the_middle_of_a_read() -> None:
    """A period is not a device: no page narrows or widens its body for being the third.

    The owner's ruling of 2026-11-11 (TASK-DK0320) retired the every-third wide body, and a stance
    may not restore it. Every content page draws the edition's own count, except the roles that
    read wide by definition (`front`, `close`, `turn`) — and a `turn` earns its change.
    """
    for snapshot in SNAPSHOTS:
        plan = planned(snapshot, stance="signal")
        count = plan["body_grid"]["columns"]
        for page in content(plan):
            if page["role"] in furniture.ONE_COLUMN_ROLES:
                assert page["grid"]["columns"] == 1
                continue
            assert page["grid"]["columns"] == count, (
                f"{snapshot} p{page['number']} ({page['role']}) draws "
                f"{page['grid']['columns']} of {count}: a period, not a device"
            )


def test_hard_coding_the_paper_grid_under_signal_puts_the_run_back(monkeypatch) -> None:
    """Test the test: the number moved because of the grid, and here is the grid taken away.

    The paper's own count is two. Forced on every page, `signal` reports the fourteen-page run the
    default paper reports — so the thirteen above is the stance's grid and nothing else.
    """
    real = furniture.grid_columns

    def paper_grid(box, role):
        if box.columns >= 3 and role not in furniture.ONE_COLUMN_ROLES:
            return 2
        return real(box, role)

    monkeypatch.setattr(furniture, "grid_columns", paper_grid)
    plan = planned("long-read", stance="signal")

    assert [len(pages) for pages in runs(plan)] == [15], (
        "with the paper's two columns the run is fifteen (the front included): the grid moved it"
    )
    assert [row["shape"] for row in plan["review"]["monotone"]] == [[2, 12]]


# --- Falsifier 3: selectable with a reason, and refusing a day it cannot carry ----


def test_the_material_would_select_signal_and_the_chooser_cannot_yet() -> None:
    """The recorded defect: the stance is serviceable, and `choose_stance` can never reach it.

    `choose_stance` computes the day's roles with **Broadside as the reference** and tries
    Broadside first, so the reference voice is eligible for every day it can print — a third voice
    is unreachable however well it fits (`TASK-DK0324`: the score is not written). This test pins
    the defect in the numbers rather than working around it: every real day is one `signal` could
    serve, and every real day chooses `broadside`.
    """
    from app.composition.intent.archetypes import candidate_roles

    served, chose = [], []
    for snapshot in SNAPSHOTS:
        scheduled = plan_shapes(material(snapshot), ("a4",))["a4"]
        earned = {page.role for page in scheduled.pages}
        refused = earned - set(candidate_roles(SIGNAL))
        assert not refused, f"{snapshot}: signal cannot print {sorted(refused)}"
        served.append(snapshot)
        chose.append(scheduled.stance)
    # Every snapshot is one `signal` could serve, and the chooser reaches the wanted voice for the
    # one-item day (`field-notes`, since page one became a front and the day stopped earning a
    # briefs page) and Broadside for the rest. `signal` is still unreachable — the defect stands.
    assert served, "the premise: the corpus is here"
    assert set(chose) == {"broadside", "field-notes"}, chose
    assert chose[SNAPSHOTS.index("sparse")] == "field-notes", "the one-item day's own voice"


def test_a_stance_that_does_not_carry_the_day_is_refused_by_name() -> None:
    """The capability rule, on the real day: a role a stance does not declare refuses it by name.

    `signal` as shipped declares every role this day earns, so nothing refuses it — which is why it
    is never *rejected*. The refusal is exercised on the same file and the same day by narrowing
    what the stance declares, so the rule is the stance's own `[pages] allowed` and not a second
    opinion written in the test. This is `choose_stance`'s own row, with the role named.

    **The role that goes missing is `reading`, not `briefs`, and the allowance is why (TASK-DK0347,
    `5791e4dd`).** `pages_for` now counts the day's blocks rather than its items, so the sequence
    plans five sheets and spends one on a `turn` page; a thin day's `briefs` page is no longer in
    the plan. The stance is narrowed to what it keeps — `front` and `close` — which is its own
    `[pages] allowed` edited and not a second opinion, so the day earns a role it does not declare.
    (`turn` cannot be narrowed away: it is in `ONCE` and rationed by the gesture budget, not by
    `[pages]`.)
    """
    from app.composition.intent.archetypes import candidate_roles

    narrowed = replace(SIGNAL, pages=("front", "close"))
    earned = {page.role for page in plan_shapes(material("long-read"), ("a4",))["a4"].pages}

    assert earned - set(candidate_roles(narrowed)) == {"reading"}, (
        "the day earns a role the narrowed stance does not declare"
    )
    assert set(candidate_roles(SIGNAL)) >= earned, "and the shipped stance carries all of them"


# --- Falsifier 4: the default is unchanged --------------------------------


def test_the_paper_still_composes_in_the_stance_it_had() -> None:
    """Broadside, not Signal, for every real day — and `field-notes` for the one-story day.

    Page one became the paper's front (`TASK-DK0347`), so a one-item day earns `{front, close}`
    instead of a `briefs` page, and `field-notes` — the voice `choose_stance` *wants* for one item —
    is now eligible for it. `sparse` therefore composes in `field-notes`, by decision and by design;
    every multi-story day is Broadside, and none of them is Signal.
    """
    chose = {
        snapshot: plan_shapes(material(snapshot), ("a4",))["a4"].stance for snapshot in SNAPSHOTS
    }
    assert chose.pop("sparse") == "field-notes", "one story is a notebook, which is what it wanted"
    assert set(chose.values()) == {"broadside"}, chose


def test_the_default_plan_is_the_plan_it_was() -> None:
    """Composing without a choice reaches the same sequence, byte for byte, as naming Broadside.

    `signal` adds a file and changes no code, so this is the strongest form of "unchanged" the tree
    can state without a re-pin: the plan the paper chooses and the plan Broadside prints are one
    object, and the grid rule for a two-column box answers as it always did — page number by page
    number, with no period in it.
    """
    chosen = planned("long-read")
    named = planned("long-read", stance="broadside")
    # The one difference an explicit choice makes is that it carries no *choice* reason: naming a
    # stance is the decision, and the record of a decision is the caller's, not the chooser's.
    assert chosen["stance"]["reason"] is not None
    assert named["stance"]["reason"] is None
    chosen["stance"].pop("reason")
    named["stance"].pop("reason")
    assert chosen == named, "the same plan, page for page, in the same stance"

    wide = replace(A4, columns=2, gutter=24.0, measure_w=465.0)
    for role in ("reading", "briefs", "catch-up", "department"):
        assert furniture.grid_columns(wide, role) == 2, role
