from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, Ledger, LedgerNumber
from app.curated.contracts.facts import BodyBlock
from app.curated.flow import edition_sections
from app.curated.flow.book import cuts_for
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import editorial_of, facts_of

STYLE = load_style()
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")


def _desk_built(format_name: str):
    body = [
        BodyBlock(kind="paragraph", text=" ".join(["word"] * 80) + ".", words=80) for _ in range(4)
    ]
    items = {
        "f1": facts_of("f1", body=body, minutes=10),
        "p1": facts_of("p1", body=body, minutes=8),
        "r1": facts_of("r1", body=body, minutes=5),
    }
    plan = editorial_of(
        lead="f1",
        features={"f1": "full"},
        pairings=[("f1", ["p1"])],
        rundown=[("read", ["r1"])],
    )
    ledger = Ledger(
        numbers={
            "item.f1.printed": LedgerNumber(
                key="item.f1.printed", value=10.0, unit="minutes", sitting_minutes=60
            )
        }
    )
    desk = DeskPlan(
        desk_id="news",
        name="News",
        format=format_name,
        item_ids=["f1", "p1", "r1"],
        usual_minutes=20,
        given_minutes=20,
        reasons=[Reason(kind="desk", code="desk.room", params={})],
    )
    plan = plan.model_copy(update={"desks": [desk], "order": ["f1", "p1", "r1"], "ledger": ledger})
    return edition_sections.build(
        STYLE,
        plan,
        items,
        cuts_for(STYLE),
        frame_width=FRAME.content_px,
        column_width=FRAME.columns_px[0],
        gutter_px=FRAME.gutter_px,
    )


def _homes(built, item_id: str) -> list[str]:
    found: list[str] = []
    for section in built:
        items = [one for one in section.items if one.item_id == item_id]
        rows = [
            one for group in section.groups or () for one in group.rows if one.item_id == item_id
        ]
        pages = [one for one in (getattr(section.pages, "ids", ()) or ()) if one == item_id]
        if items or rows or pages:
            found.append(section.section_id)
    return found


def test_a_reading_page_pairing_item_printed_by_its_owning_desk_has_one_home() -> None:
    built = _desk_built("briefing")
    assert _homes(built, "p1") == ["briefing"]
    assert [one.params for one in built.pairing_returns if one.code == "pairing.returned"] == [
        {"feature": "f1", "items": "p1"}
    ]


def test_an_unprinted_returned_pairing_item_still_prints_once() -> None:
    built = _desk_built("feature")
    assert _homes(built, "p1") == ["feature"]
