"""A video lead's pairing prints on the cover, beneath the still (plan §8.0, 16 November).

Under a video that leads, the cover prints `Also from <source>` and its items. When the cover
cannot fit them they become rundown rows; they never open page 2 (the body's first page).

The pair of tests is one day read two ways: a cover full enough that the pairing is what it
cannot hold. The weekend day's video `m-v4` states its own still (16:9), the day states eight
features, and with the still's plate drawn (the fixture corpus states real src urls since
DK0408) the paper's own phone frame is full: the pairing rows are what it cannot hold
(DK0392; the case must be one that truly overflows, not a re-pinned contract).
"""

from __future__ import annotations

from app.curated.contracts.editorial import EditorialPlan, Pairing
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.cover import cover_holds_pairing, cover_page
from app.curated.styles import load_style
from tests.test_curated_video import video_lead

STYLE = load_style()

#: The day the cover is full for, and the video in it whose still the day states.
CROWDED = "weekend"
CROWDED_VIDEO = "m-v4"

#: How many paired rows the crowded day asks of its cover: enough that the real phone frame
#: cannot hold them as well as the list and the end line (round 3's date pair took the room
#: the two-row case used to overflow).
PAIRED_ROWS = 3


def _paired() -> tuple[EditorialPlan, dict[str, ItemFacts], list[str]]:
    """The video-lead day with an editor's pairing: two rundown items under the lead."""
    plan, facts = video_lead()
    listed = [item for group in plan.rundown for item in group.item_ids]
    ids = listed[:2]
    pairing = Pairing(feature_id=str(plan.lead), heading_kind="kind_day", item_ids=ids)
    return plan.model_copy(update={"pairings": [pairing]}), facts, ids


def _crowded() -> tuple[EditorialPlan, dict[str, ItemFacts], list[str]]:
    """A day whose cover is full without a pairing: the paired rows are what it cannot hold."""
    plan, facts = video_lead(CROWDED, video_id=CROWDED_VIDEO)
    listed = [item for group in plan.rundown for item in group.item_ids]
    ids = listed[:PAIRED_ROWS]
    pairing = Pairing(feature_id=str(plan.lead), heading_kind="kind_day", item_ids=ids)
    return plan.model_copy(update={"pairings": [pairing]}), facts, ids


def _words(page: Page) -> list[str]:
    return [line.text for p in page.primitives for line in p.lines]


def _printed_on(composed: PagePlan, item_id: str, role: str) -> list[int]:
    """The pages of one role whose primitives name the item."""
    return [
        page.n
        for page in composed.pages
        if page.role == role and any(p.item_id == item_id for p in page.primitives)
    ]


def test_the_cover_prints_the_pairing_under_the_still() -> None:
    plan, facts, ids = _paired()
    composed = compose(style=STYLE, plan=plan, facts=facts)
    cover = composed.pages[0]
    text = " | ".join(_words(cover))
    for item_id in ids:
        assert facts[item_id].title[:20] in text, item_id
    # the paired items are on the cover, so the back of the paper does not print them again
    assert not [p for p in composed.pages[1:] if any(i.item_id in ids for i in p.primitives)]
    # the pairing's rows, in the cover, are the paired items' own (a reader can open them)
    assert {p.item_id for p in cover.primitives} >= set(ids)


def test_a_cover_that_cannot_fit_the_pairing_sends_its_items_to_the_rundown() -> None:
    plan, facts, ids = _crowded()
    phone = next(frame for frame in STYLE.frames if frame.frame_id == "phone")
    # The row wrapper and the full-measure still (DK0397 r2, DK0392 r4) made the paper's own
    # phone frame roomy enough to hold this day's three rows, so the boundary lives just
    # below it: the unpaired cover fits from 750 px and the paired one only from ~843 px.
    # The tight frame is that band's middle, where the contract is still a real case.
    tight = phone.model_copy(update={"height_px": 790})
    unpair = plan.model_copy(update={"pairings": []})
    assert cover_page(STYLE, unpair, facts, cuts_for(STYLE), tight).finding is None
    assert cover_page(STYLE, plan, facts, cuts_for(STYLE), tight, pairing_on_cover=True).finding
    # The book's own answer, on the same room: no, the pairing does not go on this cover.
    assert cover_holds_pairing(STYLE, plan, facts, cuts_for(STYLE), tight) is False
    # On the phone frame the paper prints, the crowded day now holds its three rows: the
    # book keeps the pairing on the cover, once, and never on the pages behind it (the
    # invariant both sides of the boundary share).
    assert cover_holds_pairing(STYLE, plan, facts, cuts_for(STYLE), phone) is True
    composed = compose(style=STYLE, plan=plan, facts=facts, frame_id="phone")
    cover = composed.pages[0]
    assert {p.item_id for p in cover.primitives} >= set(ids)
    assert not [p for p in composed.pages[1:] if any(i.item_id in ids for i in p.primitives)]
    a4 = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
    assert cover_holds_pairing(STYLE, plan, facts, cuts_for(STYLE), a4) is True
    composed = compose(style=STYLE, plan=plan, facts=facts)
    cover = composed.pages[0]
    assert {p.item_id for p in cover.primitives} >= set(ids)
    assert not [p for p in composed.pages[1:] if any(i.item_id in ids for i in p.primitives)]


def test_the_flow_groups_a_returned_item_as_the_editor_does() -> None:
    from app.curated.editor.constants import RUNDOWN_GROUPS
    from app.curated.flow.returned import GROUP_OF_KIND

    assert {kind: group for group, kinds in RUNDOWN_GROUPS.items() for kind in kinds} == (
        GROUP_OF_KIND
    )
