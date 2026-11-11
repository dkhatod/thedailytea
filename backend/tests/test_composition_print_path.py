"""Print-path bugs: the plate came from excluded metadata, and the front opened on a credit line.

Both are drawing decisions, not segmentation logic. A plate is chosen from the plan's own
non-excluded image rows; a front page starts its body at the first substantive paragraph and
keeps the source's credit line in a designed place (a note under the byline).
"""

from __future__ import annotations

from pathlib import Path

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan

ROOT = Path(__file__).resolve().parents[2]
BANNER = "https://cdn.example/images/chargebee-banner.png"
PHOTO = "https://cdn.example/images/photo.jpg"
DISCLOSURE = (
    "This is a column about AI. My fiancé works at Anthropic. See my full ethics disclosure here."
)


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def picture(url: str, alt: str = "") -> dict:
    return {"kind": "image", "url": url, "alt": alt}


def material(body: list[dict], *, meta_image: str | None = None) -> dict:
    return {
        "schema": 1,
        "name": "print-path",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "A deck that says what the piece is about.",
                "kind": "article",
                "url": "https://example.invalid/story",
                "body": body,
                "image": {"url": meta_image} if meta_image else None,
            }
        ],
    }


BODY = [
    paragraph(f"Paragraph {n} of the story, long enough to be a sentence of the piece.")
    for n in range(16)
]


def front(plan: dict) -> dict:
    return next(page for page in plan["pages"] if page.get("number") == 1)


def body_rows(page: dict) -> list[dict]:
    return [row for region in page.get("regions", ()) for row in region["blocks"]["body"]]


# 1. The plate comes from a non-excluded image row --------------------------


def test_the_plate_is_never_the_excluded_metadata_image():
    body = [picture(BANNER, alt="Presented by chargebee"), picture(PHOTO), *BODY]
    contract = build_intent(
        material(body, meta_image=BANNER), image_shapes={0: (1100, 100), 1: (1600, 1000)}
    )
    plan = surface_plan(contract)
    page = front(plan)
    region = page["regions"][0]

    assert 0 not in [row["block"] for row in body_rows(page)], "the banner is excluded"
    plate_rows = [row for row in body_rows(page) if row.get("plate")]
    assert [row["block"] for row in plate_rows] == [1], (
        "the plate is the first non-excluded picture, flagged on its own row"
    )
    assert plate_rows[0]["url"] == PHOTO
    assert "image" not in region["blocks"] or region["blocks"].get("image") is None, (
        "the plate is not read from item metadata"
    )


def test_no_plate_when_every_picture_is_excluded():
    body = [picture(BANNER, alt="Presented by chargebee"), *BODY]
    contract = build_intent(material(body, meta_image=BANNER), image_shapes={0: (1100, 100)})
    page = front(surface_plan(contract))
    assert not [row for row in body_rows(page) if row.get("plate")]


def test_the_plate_prints_once_and_the_ledger_still_accounts_for_it():
    body = [picture(PHOTO), *BODY]
    contract = build_intent(material(body, meta_image=PHOTO), image_shapes={0: (1600, 1000)})
    plan = surface_plan(contract)
    page = front(plan)
    rows = body_rows(page)
    picture_rows = [row for row in rows if row["kind"] == "image"]
    assert len(picture_rows) == 1, "one source picture, one row"
    assert picture_rows[0].get("plate") is True, "that one row is the plate"
    assert reconcile(emission_ledger(contract), plan=plan) == []


def test_the_renderer_draws_the_plan_plate_not_the_metadata_image():
    script = (ROOT / "scripts" / "slice" / "surface" / "slice.js").read_text()
    assert "item.image" not in script, "the renderer must not read the item's metadata image"
    # The plate is a flag on a row in the flow, drawn by the one picture function: there is
    # no filtered second copy of the row and no separate plate element.
    assert "row.plate" in script
    assert "plateBlock" not in script and "blocks.plate" not in script


# 2. The front starts at the first substantive paragraph ---------------------


def test_the_disclosure_prints_as_a_note_and_the_body_starts_after_it():
    body = [paragraph(DISCLOSURE), paragraph("I."), *BODY]
    contract = build_intent(material(body))
    page = front(surface_plan(contract))
    region = page["regions"][0]

    # The credit line and the numeral above the opening are both notes: neither is a start.
    # They are rows in the reading flow, flagged — not a second list of the same blocks.
    notes = [row for row in body_rows(page) if row.get("note")]
    assert [row["block"] for row in notes] == [0, 1], "stubs are notes, not body"
    assert notes[0]["text"] == DISCLOSURE
    first_body = next(row for row in body_rows(page) if not row.get("note"))
    assert first_body["block"] >= 2
    assert region.get("drop_cap_block") == first_body["block"], (
        "the drop cap belongs to the first substantive paragraph"
    )


def test_a_front_page_with_no_disclosure_has_no_note():
    contract = build_intent(material([*BODY]))
    page = front(surface_plan(contract))
    assert not [row for row in body_rows(page) if row.get("note")]
    first_row = next(iter(body_rows(page)))
    assert first_row["block"] == 0


def test_a_real_opening_after_the_note_is_what_the_reader_gets():
    body = [paragraph(DISCLOSURE), *BODY]
    contract = build_intent(material(body))
    page = front(surface_plan(contract))
    # The note keeps its place in the flow and prints small; the reader's first *paragraph* is
    # the story's own opening.
    assert [row["block"] for row in body_rows(page) if row.get("note")] == [0]
    first = next(row for row in body_rows(page) if not row.get("note"))
    assert first["block"] == 1, "the first paragraph the reader receives is the story's own"
