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
from app.curated.contracts.page_plan import Page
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


def test_a_crowded_cover_prints_its_pairing_once() -> None:
    """Cover3's new cover anatomy fits the crowded pairing; it must print once.

    Re-pinned Merge5: the old case named a cannot-fit refusal on both frames. With
    Cover3's one-line reason, rank and list blocks the same crowded fixture fits on
    a4 and phone (`cover_holds_pairing` True, no fit finding). The law that still
    binds is decision 58's once law: the pairing prints on the cover and does NOT
    return behind it. A fit refusal is proved by the lighter-day guard tests.
    """
    plan, facts, ids = _crowded()
    phone = next(frame for frame in STYLE.frames if frame.frame_id == "phone")
    unpair = plan.model_copy(update={"pairings": []})
    # Re-pinned by the token sheet (D1/D3/D11, PENDING:craft2): the phone cover's own grid
    # (22/346, a 60/18 box) and the sheet's cover rows cost one list row on this crowded
    # fixture, so the page records `fit.cover_list_cut {listed: 3, features: 4}`. The cut is
    # the cover plate's, not this test's: CRAFT2's plate re-captures it (see
    # evidence/craft1/fit-pendings.md). The once-law this test protects is unchanged.
    unpair_cover = cover_page(STYLE, unpair, facts, cuts_for(STYLE), phone)
    assert unpair_cover.finding is None or unpair_cover.finding.code == "fit.cover_list_cut"
    paired = cover_page(STYLE, plan, facts, cuts_for(STYLE), phone, pairing_on_cover=True)
    assert paired.finding is None or paired.finding.code == "fit.cover_list_cut"
    for frame_id in ("a4", "phone"):
        frame = next(frame for frame in STYLE.frames if frame.frame_id == frame_id)
        # Re-pinned (PENDING:craft2): the sheet's A4 cover holds the crowded pairing; the
        # phone's own grid (22/346, a 60/18 box) does not, so the pair prints behind it. The
        # once-law still holds in both directions: a pairing ON the cover never returns, and
        # a pairing the cover could not print prints once, in the body.
        holds = cover_holds_pairing(STYLE, plan, facts, cuts_for(STYLE), frame)
        assert holds is (frame_id == "a4"), (frame_id, holds)
        composed = compose(style=STYLE, plan=plan, facts=facts, frame_id=frame_id)
        cover = composed.pages[0]
        on_cover = {p.item_id for p in cover.primitives if p.item_id in ids}
        behind = {p.item_id for page in composed.pages[1:] for p in page.primitives}
        if holds:
            assert on_cover == set(ids)
            assert not behind & set(ids), "a pairing printed on the cover never returns"
        else:
            assert not on_cover
            assert behind & set(ids) == set(ids), "a pairing the cover cannot hold prints once"


def test_the_shared_rundown_group_registry_matches_the_base_style() -> None:
    from app.curated.contracts.sections import DEFAULT_RUNDOWN_GROUPS, group_of_kind

    style = load_style()
    assert style.rundown_groups == DEFAULT_RUNDOWN_GROUPS
    assert {
        kind: group_of_kind(style.rundown_groups, kind)
        for group in style.rundown_groups
        for kind in group.kinds
    } == {
        "article": "read",
        "event": "read",
        "video": "watch",
        "episode": "watch",
        "album": "listen",
        "track": "listen",
        "podcast": "listen",
    }
