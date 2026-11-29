"""The paper states only the minutes its own words printed (ADR-0088 amendment 12).

The consumer is the composed page plan in both frames of all six captured days:
the slow oracle counts the item-owned words on the pages with the one contract
counter, and compares that raw cost with the ledger figure the reader sees. The
fixtures are the real corpus; no item text reaches a log or a failure message.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.minutes import format_minutes, printed_words_by_item
from app.curated.dev.review import CORPUS, real_day_plans
from app.curated.flow import compose, cuts_for
from app.curated.styles import load_style

DAYS = (
    "quiet-2026-11-10-desks",
    "nopictures-2026-11-13-desks",
    "heavy-2026-11-14-desks",
    "watching-2026-11-15-desks",
    "fullstory-2026-11-16-desks",
    "live-2026-11-16-desks",
)
FRAMES = ("a4", "phone")
WPM = 238
_CORPUS_MARK = "the open corpus is not checked in"


@pytest.fixture(scope="module")
def composed_days():
    """Twelve real papers, composed once, for all the truth assertions."""
    if not CORPUS.is_dir():
        pytest.skip(_CORPUS_MARK)
    style = load_style()
    cuts = cuts_for(style)
    out = {}
    for name, plan, pool in real_day_plans():
        if name not in DAYS:
            continue
        facts = {item.item_id: item for item in pool}
        for frame in FRAMES:
            out[(name, frame)] = (
                compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id=frame),
                facts,
            )
    assert len(out) == len(DAYS) * len(FRAMES), "the corpus lost a probe day"
    return out


def _quarter_minutes(glyph: str) -> int:
    """The quarter count of a printed glyph, e.g. `6¼` -> 25."""
    whole = "".join(char for char in glyph if char.isdigit())
    fraction = next(
        value for mark, value in (("¼", 1), ("½", 2), ("¾", 3), ("", 0))
        if glyph.endswith(mark)
    )
    return (int(whole) if whole else 0) * 4 + fraction


def _stated(plan) -> float:
    return plan.ledger.number("edition.read").value


def _atoms(plan) -> dict[str, float]:
    return {
        key.removeprefix("item.").removesuffix(".printed"): number.value
        for key, number in plan.ledger.numbers.items()
        if key.startswith("item.") and key.endswith(".printed") and ".cut." not in key
    }


def test_no_cell_states_minutes_the_paper_did_not_print(composed_days) -> None:
    """Stated <= raw printed words / 238 on every cell (quarter floor at the edition)."""
    failures: list[tuple[object, ...]] = []
    for cell, (plan, _facts) in composed_days.items():
        words = sum(printed_words_by_item(plan.pages).values())
        printed = words / WPM
        stated = _stated(plan)
        if stated > printed + 1e-9:
            failures.append((cell, stated, round(printed, 2)))
    assert not failures, failures


def test_every_printed_word_has_one_owner_and_the_index_adds_up(composed_days) -> None:
    """Item atoms sum to the raw printed cost; displayed desks + front = displayed edition."""
    failures: list[tuple[object, ...]] = []
    for cell, (plan, _facts) in composed_days.items():
        atoms = _atoms(plan)
        word_minutes = sum(printed_words_by_item(plan.pages).values()) / WPM
        if abs(sum(atoms.values()) - word_minutes) > 1e-6:
            failures.append((cell, "atoms", round(sum(atoms.values()), 2), round(word_minutes, 2)))
        displayed = {
            key: format_minutes(number.value)
            for key, number in plan.ledger.numbers.items()
            if key.startswith("desk.") and key.endswith(".read")
        }
        front = plan.ledger.numbers.get("edition.front")
        shown = sum((_quarter_minutes(glyph) for glyph in displayed.values()), start=0)
        if front is not None:
            shown += _quarter_minutes(format_minutes(front.value))
        edition_shown = _quarter_minutes(format_minutes(_stated(plan)))
        if shown != edition_shown:
            failures.append((cell, "display", shown, edition_shown, displayed))
    assert not failures, failures


def test_a_row_with_no_printed_atom_shows_no_read_minutes(composed_days) -> None:
    """No `· min`, no dash, no `0 min` on an item that printed none of its own words."""
    failures: list[tuple[object, ...]] = []
    for cell, (plan, _facts) in composed_days.items():
        atoms = _atoms(plan)
        for page in plan.pages:
            for primitive in page.primitives:
                text = " ".join(line.text for line in primitive.lines)
                item_id = primitive.item_id
                if not item_id or "min" not in text.lower():
                    continue
                printed_keys = [n for n in primitive.numbers if n.key.endswith(".printed")]
                item_keys = [n for n in primitive.numbers if n.key.startswith("item.")]
                empty_slot = any(not format_minutes(n.value) for n in printed_keys)
                if atoms.get(item_id, 0) > 0 and not empty_slot:
                    continue
                # A source length says what the source claims, under its own `.source`
                # key; it is not a printed reading slot. An empty `.printed` glyph or
                # a bare unit is the fault this assertion names.
                if empty_slot or "· min" in text.lower() or "0 min" in text.lower():
                    failures.append((cell, page.n, tuple(sorted(n.key for n in item_keys))))
    assert not failures, failures


def test_the_reader_view_tail_is_only_a_real_remainder(composed_days) -> None:
    """`N min more in Reader View` names a read item's `.more` key, and N >= 1."""
    failures: list[tuple[object, ...]] = []
    for cell, (plan, facts) in composed_days.items():
        assert "edition.more" in plan.ledger.numbers, cell
        for page in plan.pages:
            for primitive in page.primitives:
                text = " ".join(line.text for line in primitive.lines)
                more_keys = [n for n in primitive.numbers if n.key.endswith(".more")]
                if "more in Reader View" in text and not more_keys:
                    failures.append((cell, "unkeyed tail"))
                for number in more_keys:
                    item_id = number.key.removeprefix("item.").removesuffix(".more")
                    item = facts.get(item_id)
                    if item is None or item.length is None or item.length.unit != "read":
                        failures.append((cell, "not a read item", number.key))
                    if int(number.value + 0.5) < 1 or number.value < 0.5:
                        failures.append((cell, "under a minute", number.key, number.value))
    assert not failures, failures
