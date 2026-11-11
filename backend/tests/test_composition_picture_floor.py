"""The picture floor: how small a picture may be reduced, and how the box states it.

The owner's report: *"we should be careful about image scaling when it's getting smaller — there
should be a max on scaling down."* A floor existed (`max(140px, content_w * 0.28)`) and the drawn
plates measured 142.5px on the phone and 193.7px on A4 — both *inside* it. So the rule was right
and the number was a thumbnail. TASK-DK0339 raises it and these are its proof: the floor is
computed from the box, it stops a reduction and never demands an enlargement, and every picture on
every page of both papers is at or above it.

The file is here, and not in `test_composition_pictures.py`, because that file is at its budget
and a floor that grew a comment into a violation would be the size rule's own defect.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.geometry import A4, PHONE
from app.composition.intent.pagination import Item, paginate
from app.composition.intent.picture_sizes import (
    PICTURE_FLOOR_COLUMN_SHARE,
    PICTURE_FLOOR_MIN_PX,
)
from app.composition.intent.report import picture_box_findings

#: The two paragraphs the front-fill measurement used, from its own module: one author for a
#: fixture string, so a note that reads as a disclosure keeps reading as one here.
from tests.test_composition_front_fill import DISCLOSURE, OPENING

ROOT = Path(__file__).resolve().parents[2]


def test_the_picture_floor_is_computed_from_the_box() -> None:
    """The floor is a height a reader can see, and it is read off the box, never typed.

    Two rules and the paper picks: 200px (about 53mm, the height at which a halftone still
    resolves a face) and 0.32 of the measure the picture is drawn across (the widest a reduced
    photograph may be before it reads as a band). On A4 the share binds, on the phone the minimum
    does — and both are arithmetic on `content_w`, so a wider sheet moves the number without
    anyone editing it.
    """
    assert A4.picture_floor_px == pytest.approx(
        max(PICTURE_FLOOR_MIN_PX, A4.content_w * PICTURE_FLOOR_COLUMN_SHARE)
    )
    assert PHONE.picture_floor_px == pytest.approx(
        max(PICTURE_FLOOR_MIN_PX, PHONE.content_w * PICTURE_FLOOR_COLUMN_SHARE)
    )
    assert A4.picture_floor_px == pytest.approx(210.4, abs=0.1), "0.32 of the 657.6px binds"
    assert PHONE.picture_floor_px == pytest.approx(200.0), "the minimum binds on 358px"
    assert A4.picture_floor_px > PICTURE_FLOOR_MIN_PX, "each paper states which rule it read"
    assert PHONE.picture_floor_px == PICTURE_FLOOR_MIN_PX


def test_the_floor_stops_a_reduction_and_never_asks_for_an_enlargement() -> None:
    """Both directions of one rule, on both papers.

    A picture with room below the floor **defers**, and the record names the room and the floor
    it could not reach. A picture naturally shorter than the floor cannot be raised by any legal
    operation, so it prints whole at its own height and the plan says so. The floor is a maximum
    on reduction, never a minimum on size.
    """
    for box in (A4, PHONE):
        floor = box.picture_floor_px
        # A room just under the floor, and still above the 140px the old floor allowed: at the
        # old number this picture would have shrunk into it instead of moving.
        short_room = floor - 10.0
        assert short_room > 140.0, f"{box.format}: the fixture must clear the old floor"
        fit = paginate(
            [
                Item(0, "paragraph", box.capacity(1) - short_room, lines=6),
                Item(1, "image", 400.0, picture_px=400.0),
            ],
            box,
        )
        deferred = [f for f in fit.findings if f.code == "pagination.picture-deferred"]
        assert deferred, f"{box.format}: a {round(short_room, 1)}px room cannot hold the floor"
        assert deferred[0].params["floor_px"] == pytest.approx(floor, abs=0.2)
        assert deferred[0].params["room_px"] == pytest.approx(short_room, abs=0.5)
        assert fit.pages[0].pictures == (), f"{box.format}: nothing prints below the floor"

        small = floor - 60.0
        whole = paginate([Item(0, "image", small, picture_px=small, aspect=2.0)], box)
        assert whole.pages[0].pictures[0][1] == pytest.approx(small, abs=0.5), (
            f"{box.format}: the floor may not enlarge a small picture"
        )
        short = [f for f in whole.findings if f.code == "pagination.picture-below-floor"]
        assert short and short[0].params["floor_px"] == pytest.approx(floor, abs=0.2)


def test_every_picture_on_every_page_of_all_eight_shapes_is_at_or_above_its_floor() -> None:
    """The corpus, both papers, every page: no picture is reduced below the floor.

    The check reads the plan the paginator declared, page by page, and compares it with the boxes
    the contract holds — the "the drawn box equals the plan's" claim at the one boundary this
    suite can see. What it does **not** cover is the browser's own report:
    `picture_box_findings` needs a render, and the round measures it.
    """
    freeze = ROOT / "harness-local" / "freeze"
    snapshots = (
        sorted(p.name for p in freeze.iterdir() if (p / "material.json").exists())
        if freeze.exists()
        else []
    )
    if not snapshots:
        pytest.skip("no frozen corpus in this checkout")
    checked = 0
    for snapshot in snapshots:
        frozen = json.loads((freeze / snapshot / "material.json").read_text())
        for shape, box in (("a4", A4), ("phone", PHONE)):
            contract = build_intent(frozen, shape=shape)
            plan = surface_plan(contract, shape=shape)
            declared = {
                int(page["number"]): {
                    int(row["block"]): row
                    for row in page["regions"][0]["blocks"]["body"]
                    if row.get("kind") == "image"
                }
                for page in plan["pages"]
                if page.get("regions")
            }
            boxes = contract.as_dict()["pages"]
            for page in boxes:
                for box_row in page.get("picture_boxes") or ():
                    block, height = int(box_row[0]), float(box_row[1])
                    where = f"{snapshot} {shape} p{page['number']}: block {block}"
                    row = declared.get(int(page["number"]), {}).get(block)
                    assert row is not None, where
                    assert row["height_px"] == pytest.approx(height, abs=0.5), (
                        f"{where}: the plan declares the box it draws"
                    )
                    assert height >= box.picture_floor_px - 0.5, (
                        f"{where} prints {height}px, below the {round(box.picture_floor_px, 1)}px "
                        "floor"
                    )
                    checked += 1
            drawn = {
                "pages": [
                    {
                        "number": page["number"],
                        "blocks": [
                            {
                                "block": row[0],
                                "kind": "image",
                                "height": row[1],
                                "width": row[2],
                            }
                            for row in page.get("picture_boxes") or ()
                        ],
                    }
                    for page in boxes
                    if page.get("picture_boxes")
                ]
            }
            assert picture_box_findings(plan, drawn) == [], f"{snapshot} {shape}"
    assert checked > 0, "the corpus must carry pictures, or this proves nothing"


def test_a_phone_front_whose_plate_takes_every_line_defers_it_and_gives_the_start():
    """The plate yields; when it cannot, it moves.

    Measured before the fix: 311 of 493.3px used, body = [image 237.3, note 45.9, note 27.8],
    and the story's first paragraph (242.8px) began on page 2 — 0 readable lines. Cutting the
    plate to 140px was enough while a picture could be cut that small; it cannot be cut below
    200px (TASK-DK0339) and the reader's start leaves 147.0px, so the plate **defers**.
    """
    fit = paginate(
        [
            Item(0, "image", 237.3, picture_px=238.6),
            Item(1, "paragraph", 45.9, lines=2, text=DISCLOSURE),
            Item(2, "paragraph", 27.8, lines=1, text="I."),
            Item(3, "paragraph", 235.0, lines=9, text=OPENING),
            Item(4, "paragraph", 120.0, lines=5, text=OPENING),
        ],
        PHONE,
    )
    front = fit.pages[0]
    assert front.blocks == (1, 2, 3), "the notes and the start, and not the plate"
    assert front.pictures == (), "a picture below the floor does not print as a slit"
    deferred = [f for f in fit.findings if f.code == "pagination.picture-deferred"]
    assert len(deferred) == 1, deferred
    params = deferred[0].params
    assert (params["block"], params["to_page"]) == (0, 2)
    assert params["room_px"] == pytest.approx(147.0, abs=0.5)
    assert params["floor_px"] == pytest.approx(PHONE.picture_floor_px, abs=0.1)
    receiving = fit.pages[1]
    assert receiving.pictures and receiving.pictures[0][1] == pytest.approx(238.6, abs=0.5), (
        "it prints whole where the record names, at its natural height"
    )
