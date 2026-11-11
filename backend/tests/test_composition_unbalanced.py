"""`page.unbalanced` fires on the field that narrows (TASK-DK0328).

The finding says a page's body does not use the width its box allows. It compared `content_w` with
`text_w` — and both are **equal on every box this engine builds** (A4 657.6/657.6, phone 358/358),
so the guard was never true and the register carried a check the paper did not have. The field that
narrows is the measure the body **draws** at, `furniture.page_grid(...).measure_w`: a one-column
body is the stance's cap, which on A4 is narrower than the box, while a two-column body fills it.

The policy did not change — a page whose text does not use its width is unbalanced — only the field
it is measured from. These are the falsifiers, and the reason for each shape:

1. **fires**: an A4 reading page set one column (`field-notes`) reports the two widths it left;
2. **does not fire**: the same material on the same shape with a two-column stance (`broadside`)
   — its reading pages fill the box, so a detector that always fired fails here;
3. **a close page never fires**, which is the exclusion the code already had;
4. **mutation**: delete the branch and falsifier 1 goes red (recorded in the task's claims).
"""

from __future__ import annotations

from dataclasses import replace

from app.composition.intent.contract import build_intent
from app.composition.intent.pages import plan_sequence
from app.composition.intent.profile import profile_material
from app.composition.stance import ARCHETYPES, STANCE_DIR, load_stance

BROADSIDE = load_stance(STANCE_DIR / "broadside.toml")  # two or more columns on A4
FIELD_NOTES = load_stance(STANCE_DIR / "field-notes.toml")  # one column first
ALL_PAGES = tuple(ARCHETYPES)


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def story(ident: str, *, blocks: int = 34) -> dict:
    return {
        "id": ident,
        "title": f"Story {ident}",
        "source": "A Source",
        "byline": "A Source",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            paragraph(f"Block {n} of {ident}, long enough to be a real paragraph of prose here.")
            for n in range(blocks)
        ],
    }


def material(*items: dict) -> dict:
    return {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}


def edition(stance, *, shape: str = "a4"):
    """One story, composed against `stance`: the pages are the same, the grid is not."""
    day = material(story("a"))
    sequence = plan_sequence(profile_material(day), replace(stance, pages=ALL_PAGES), pages=4)
    return build_intent(day, shape=shape, sequence=sequence)


def unbalanced(contract) -> list[dict]:
    return [dict(row.params) for row in contract.findings if row.code == "page.unbalanced"]


def test_the_old_guard_compared_two_fields_that_are_always_equal():
    """The premise, stated: `text_w` is the content box, so `content_w - text_w` was never > 1."""
    box = edition(FIELD_NOTES).box

    assert box.text_w == box.content_w, (
        "if these ever diverge, this task's claim about why the guard could not fire is wrong"
    )
    assert box.measure_w < box.content_w, "and the width the body draws at does not fill it"


def test_a_reading_page_set_narrower_than_its_box_reports_the_widths_it_left():
    """Falsifier 1: a one-column reading page on A4 fires, with both widths."""
    contract = edition(FIELD_NOTES)
    reading = [page for page in contract.pages if page.role == "reading"]
    assert reading, "the fixture must print a reading page, or this proves nothing"

    found = {row["page"]: row for row in unbalanced(contract)}

    assert reading[0].number in found, "a reading page set one column leaves width unused"
    row = found[reading[0].number]
    assert row["measure_px"] < row["content_px"], "both widths, and the narrower one is the measure"
    assert row["remainder_px"] == round(row["content_px"] - row["measure_px"], 1)
    assert row["content_px"] == round(contract.box.content_w, 1)


def test_a_reading_page_whose_body_fills_its_box_does_not_fire():
    """Falsifier 2: the same material and shape, a two-column stance. A detector that always
    fired would pass the test above; it fails here."""
    contract = edition(BROADSIDE)
    reading = [page for page in contract.pages if page.role == "reading"]
    assert reading, "the fixture must print a reading page"

    fired = {row["page"] for row in unbalanced(contract)}

    assert not fired & {page.number for page in reading}, (
        "a page whose two columns fill the content box is balanced"
    )


def test_the_close_page_never_fires_even_when_every_other_page_does():
    """Falsifier 3: the close page carries the edition's held list, not a story's body."""
    contract = edition(FIELD_NOTES)
    closing = [page for page in contract.pages if page.role == "close"]
    assert closing, "the fixture must print a close page"

    fired = {row["page"] for row in unbalanced(contract)}

    assert fired, "the other pages of this fixture do fire, or this exclusion is untested"
    assert closing[0].number not in fired


def test_a_phone_page_is_the_measure_and_so_fires_nowhere():
    """A phone's column is narrow because the device is: its box *is* the measure. The same
    stance that fires on A4 reports nothing here, which is the finding tracking the paper."""
    contract = edition(FIELD_NOTES, shape="phone")

    assert contract.box.text_w == contract.box.content_w, "a phone's box is its measure"
    assert unbalanced(contract) == [], "nothing is left over on a page that fills itself"
