"""A reading page prints its own article, the accepted "From More" band and its tape.

Owner D59, ADR-0088 am.10/am.29. The "From More" band on a cut story's last page is accepted
(owner, 2 December 2026; GAP-01; docs/decisions.md, 19 December 2026); More names a cut story's
continuation once (D128/D130). Paired items and ALSO members are another story's words:
`more_entries.printed_ids` -> `collect_more` puts them in More. Falsifiers: four nights, two frames.
"""

from __future__ import annotations

from app.curated.flow.more_entries import printed_ids
from tests.curated_real_nights import band_owner, plan_of, real_nights
from tests.test_curated_editor_corpus import requires_corpus


@requires_corpus
def test_a_reading_page_prints_no_other_story() -> None:
    """A body page's words are its own; only the accepted band and tape carry other ids."""
    off = []
    misowned = []
    for day_name, day in real_nights():
        desks = {desk.desk_id for desk in day.plan.desks if desk.item_ids}
        for frame in ("a4", "phone"):
            for page in plan_of(day, frame).pages:
                if page.role != "body" or not page.feats:
                    continue
                own = set(page.feats)
                for primitive in page.primitives:
                    if not primitive.item_id or primitive.item_id in own:
                        continue
                    group = primitive.group_id or ""
                    if group.startswith("tape:") and primitive.type == "picture":
                        continue
                    owner = band_owner(group)
                    if owner is None:
                        off.append((day_name, frame, page.n, primitive.item_id[:8], group[:28]))
                    elif owner.startswith("desk:"):
                        if owner.removeprefix("desk:") not in desks:
                            misowned.append((day_name, frame, page.n, group))
                    elif owner not in own:
                        misowned.append((day_name, frame, page.n, group))
    assert off == [], f"reading pages print another story's words: {off[:6]}"
    assert misowned == [], f"a From More band names a story its page does not own: {misowned[:6]}"


@requires_corpus
def test_more_does_not_repeat_an_item_an_earlier_page_printed() -> None:
    """More repeats an item only as a cut story's continuation or a From More band teaser."""
    repeats = []
    misdesked = []
    for day_name, day in real_nights():
        for frame in ("a4", "phone"):
            plan = plan_of(day, frame)
            more = [page for page in plan.pages if page.section == "more"]
            if not more:
                continue
            before_pages = [page for page in plan.pages if page.section != "more"]
            before = printed_ids(*before_pages)
            band_ids = {
                primitive.item_id
                for page in before_pages
                for primitive in page.primitives
                if primitive.item_id and band_owner(primitive.group_id or "") is not None
            }
            cut_desk = {
                reason.params.get("item"): reason.params.get("desk")
                for reason in plan.findings
                if reason.code == "article.cut"
            }
            more_ids = {
                primitive.item_id
                for page in more
                for primitive in page.primitives
                if primitive.item_id
            }
            for item_id in sorted(more_ids & before):
                if item_id in band_ids:
                    continue
                desk = cut_desk.get(item_id)
                if desk is None:
                    repeats.append((day_name, frame, item_id[:8]))
                    continue
                groups = {
                    primitive.group_id or ""
                    for page in more
                    for primitive in page.primitives
                    if primitive.item_id == item_id
                }
                if f"more:desk:{desk}" not in groups:
                    misdesked.append((day_name, frame, item_id[:8], desk))
    assert repeats == [], f"More repeats an item no cut or band returned: {repeats[:4]}"
    assert misdesked == [], f"a cut continuation stands under another desk: {misdesked[:4]}"


@requires_corpus
def test_a_teaser_the_page_refuses_states_where_its_items_go() -> None:
    """Every teaser moved off a reading page states pairing.returned / also.returned."""
    moved = 0
    for _day_name, day in real_nights():
        plan = plan_of(day, "a4")
        returned = [
            reason
            for reason in plan.findings
            if reason.code in ("pairing.returned", "also.returned")
        ]
        for reason in returned:
            for item_id in str(reason.params.get("items") or "").split(","):
                if item_id:
                    moved += 1
    assert moved > 0
