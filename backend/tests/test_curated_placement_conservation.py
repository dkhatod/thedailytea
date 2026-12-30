"""Placement conservation: one accepted use per item across body, band, More and publication."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any, cast

from app.curated.critic.rules.membership import once
from app.curated.critic.rules.rule_finding import Context
from app.curated.flow import cut_trace
from app.curated.flow.book import compose
from app.curated.flow.printed import PrintedIds
from app.services.curated_record import _printed_items, item_rows
from tests.curated_band_fixtures import (
    _bands,
    _with_band_share,
    band_spares,
    left_in_more,
)
from tests.curated_critic_fixture import (
    LEFT,
    TOP,
    editorial_of,
    facts_document,
    facts_of,
    page,
    plan_of,
    rundown_of,
    text,
    world_of,
)
from tests.curated_editor_fixtures import edit, edition, facts, with_a_stated_break
from tests.test_curated_edition_shape import STYLE, _one_page_cap, _with_spares


def _once_codes(world) -> list[tuple[str, dict]]:
    return [(row.code, row.params) for row in once(world.context)]


def test_once_rejects_two_rundown_rows_of_the_same_class_on_one_page() -> None:
    edition_plan = rundown_of(rundown=[("read", ["r1"]), ("listen", ["s1"])])
    pages = [
        page(
            1,
            [
                text(LEFT, TOP, item_id="r1", group_id="rundown:read", role="title"),
                text(LEFT, TOP + 80, item_id="r1", group_id="rundown:read", role="title"),
            ],
        ),
        page(2, [text(LEFT, TOP, item_id="s1", group_id="rundown:listen", role="title")]),
    ]
    rows = _once_codes(world_of(pages, editorial=edition_plan))
    assert [code for code, _ in rows] == ["once.twice"], rows
    assert rows[0][1]["item"] == "r1"


def test_once_rejects_two_rundown_rows_of_the_same_class_on_two_pages() -> None:
    edition_plan = rundown_of(rundown=[("read", ["r1"]), ("listen", ["s1"])])
    pages = [
        page(1, [text(LEFT, TOP, item_id="r1", group_id="rundown:read", role="title")]),
        page(2, [text(LEFT, TOP, item_id="r1", group_id="rundown:watch", role="title")]),
        page(3, [text(LEFT, TOP, item_id="s1", group_id="rundown:listen", role="title")]),
    ]
    rows = _once_codes(world_of(pages, editorial=edition_plan))
    assert [code for code, _ in rows] == ["once.twice"], rows


def test_once_accepts_a_feature_across_three_pages() -> None:
    edition_plan = editorial_of()
    pages = [
        page(1, [text(LEFT, TOP, item_id="a1", group_id="body:0")], feats=["a1"]),
        page(2, [text(LEFT, TOP, item_id="a1", group_id="body:1")]),
        page(
            3,
            [
                text(LEFT, TOP, item_id="a1", group_id="body:2"),
                text(LEFT, TOP + 80, item_id="r1", group_id="rundown:read", role="title"),
            ],
        ),
    ]
    assert _once_codes(world_of(pages, editorial=edition_plan)) == []


def test_once_rejects_a_cut_continuation_that_names_no_placement() -> None:
    from app.curated.contracts.common import Reason

    edition_plan = editorial_of(rundown=[])
    row = text(LEFT, TOP, item_id="a1", group_id="more:desk:news", role="title")
    orphan = page(2, [row]).model_copy(
        update={"reasons": [Reason(kind="editor", code="article.cut", params={"item": "a1"})]}
    )
    rows = _once_codes(world_of([page(1), orphan], editorial=edition_plan))
    assert [code for code, _ in rows] == ["once.continuation"], rows
    assert rows[0][1]["item"] == "a1"


def test_once_commitment_names_each_missing_item() -> None:
    edition_plan = editorial_of(
        features={"a1": "full", "a2": "full", "a3": "full"},
        rundown=[("read", ["r1"])],
    )
    pages = [
        page(1, [text(LEFT, TOP, item_id="a1", group_id="body:0")], feats=["a1"]),
        page(2, [text(LEFT, TOP, item_id="r1", group_id="rundown:read", role="title")]),
    ]
    rows = _once_codes(world_of(pages, editorial=edition_plan))
    missing = sorted(row[1]["item"] for row in rows if row[0] == "once.missing")
    assert missing == ["a2", "a3"], rows


def test_once_commitment_names_each_foreign_item() -> None:
    edition_plan = rundown_of(rundown=[("read", ["r1"]), ("listen", ["s1"])])
    pages = [
        page(
            1,
            [
                text(LEFT, TOP, item_id="r1", group_id="rundown:read", role="title"),
                text(LEFT, TOP + 40, item_id="s1", group_id="rundown:listen", role="title"),
                text(LEFT, TOP + 80, item_id="x1", group_id="rundown:read", role="title"),
                text(LEFT, TOP + 120, item_id="x2", group_id="rundown:read", role="title"),
            ],
        ),
    ]
    rows = _once_codes(world_of(pages, editorial=edition_plan))
    foreign = sorted(row[1]["item"] for row in rows if row[0] == "once.foreign")
    assert foreign == ["x1", "x2"], rows


def test_placements_project_logical_uses_in_accepted_order() -> None:
    from app.curated.flow.printed import Placement, placements, printed_order

    cover = page(
        1,
        [text(LEFT, TOP, item_id="cast", group_id="cover:list")],
        role="cover",
    )
    body = page(
        2,
        [
            text(LEFT, TOP, item_id="a1", group_id="body:0"),
            text(LEFT, TOP + 60, item_id="a1", group_id="tail"),
            text(LEFT, TOP + 120, item_id="b1", group_id="preview:band:a1", role="title"),
            text(LEFT, TOP + 180, item_id="c1", group_id="also:a1", role="title"),
        ],
        feats=["a1"],
    )
    more_row = text(LEFT, TOP, item_id="d1", group_id="more:desk:news", role="title")
    more = page(3, [more_row], section="more")
    more = more.model_copy(update={"rids": ["d1"]})
    ordered = printed_order([cover, body, more])
    assert ordered == ("a1", "b1", "c1", "d1")
    found = placements([cover, body, more])
    assert all(isinstance(one, Placement) for one in found)
    assert {one.item_ids for one in found} >= {("a1",), ("b1",), ("c1",), ("d1",)}
    assert {one.klass for one in found} == {"features", "band", "also", "rundown"}
    assert PrintedIds.of_pages([cover, body, more]).ids == {"a1", "b1", "c1", "d1"}


def test_publication_membership_uses_the_placement_projection() -> None:
    edition_plan = rundown_of(rundown=[("read", ["r1"]), ("listen", ["s1"])])
    item_facts = facts_document(edition_plan)
    for item_id in ("r1", "s1"):
        item_facts[item_id] = item_facts[item_id].model_copy(
            update={"version_id": str(uuid.uuid4())}
        )
    item_facts["cast"] = facts_of("cast")
    cover = page(1, [text(LEFT, TOP, item_id="cast", group_id="cover:list")], role="cover")
    notes = page(
        2,
        [
            text(LEFT, TOP, item_id="r1", group_id="note:1"),
            text(LEFT, TOP + 30, item_id="s1", group_id="numbers:longest"),
        ],
    )
    batch = page(3, [], section="rundown").model_copy(update={"rids": ["r1"]})
    body = page(4, [text(LEFT, TOP, item_id="s1", group_id="rundown:listen", role="title")])
    plan = plan_of([cover, notes, batch, body])
    assert _printed_items(plan) == ["r1", "s1"]
    plans = SimpleNamespace(lead_frame=plan, facts=item_facts, editorial=edition_plan)
    rows = item_rows(edition_id=uuid.uuid4(), user_id=uuid.uuid4(), plans=cast(Any, plans))
    opened = {row["item_version_id"] for row in rows}
    assert opened == {
        uuid.UUID(item_facts["r1"].version_id),
        uuid.UUID(item_facts["s1"].version_id),
    }


def _no_desks_plan():
    pool = [
        with_a_stated_break(facts(f"a{index}", minutes=8, words=600, ways=3, source=f"a{index}"))
        for index in range(4)
    ]
    spares = [
        item.model_copy(update={"source_name": "Harbour Notes", "source_name_kind": "stated"})
        for item in band_spares(3)
    ]
    pool += spares
    plan = edit(edition(*pool))
    item_facts = {item.item_id: item for item in pool}
    found = cut_trace.numbers(plan, item_facts, STYLE, "a4")
    plan = plan.model_copy(
        update={
            "ledger": plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
        }
    )
    return left_in_more(plan, [item.item_id for item in spares], item_facts), item_facts


def test_a_band_transfer_leaves_no_more_source_or_page_residual() -> None:
    plan, item_facts = _no_desks_plan()
    style = _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=1)
    paper = compose(style=style, plan=plan, facts=item_facts, frame_id="a4")
    bands = {one.item_id for one in _bands(paper) if one.item_id}
    assert bands == {"m0", "m1", "m2"}
    moved = [
        (reason.params["item"], reason.params["from"], reason.params["to"])
        for reason in paper.findings
        if reason.code == "once.moved"
    ]
    assert {item for item, _, _ in moved} == bands
    assert all(source == "more" for _, source, _ in moved)
    targets = {page_n for _, _, page_n in moved}
    assert len(targets) == 1
    target = targets.pop()
    assert not once(Context.of(paper, plan, item_facts, style))
    for rendered in paper.pages:
        if rendered.section == "more":
            assert not (bands & set(rendered.rids))
            assert not (bands & set(rendered.refs))
            assert not any(
                part.item_id in bands and (part.group_id or "").startswith("more:")
                for part in rendered.primitives
            )
        for part in rendered.primitives:
            assert not (
                (part.group_id or "").startswith("rundown:more:")
                and part.lines
                and "3 more" in " ".join(line.text for line in part.lines)
            )
        for item_id in bands & set(rendered.refs):
            assert rendered.refs[item_id] == target


def test_two_competing_bands_use_disjoint_stories_and_name_the_refusal() -> None:
    style = _with_band_share(_one_page_cap(STYLE), 0.0, per_edition=2)
    plan, item_facts = _with_spares(style, spares=3)
    paper = compose(style=style, plan=plan, facts=item_facts, frame_id="a4")
    band_pages = [
        page.n
        for page in paper.pages
        if any(
            (part.group_id or "").startswith(("preview:band:", "band:", "preview:band-rows:"))
            for part in page.primitives
        )
    ]
    assert len(band_pages) >= 2, "the fixture must print two bands"
    printed_by_page = [
        {
            part.item_id
            for part in page.primitives
            if (part.group_id or "").startswith(("preview:band:", "band:", "preview:band-rows:"))
            and part.item_id
        }
        for page in paper.pages
        if page.n in band_pages
    ]
    assert sum(len(ids) for ids in printed_by_page) == len(set().union(*printed_by_page))
    assert not once(Context.of(paper, plan, item_facts, style))
    conflicts = [reason for reason in paper.findings if reason.code == "once.already_placed"]
    assert conflicts, "the winning order states the story the earlier hole took"
    assert len(conflicts) == len(
        {(reason.params["item"], reason.params["page"]) for reason in conflicts}
    )
    assert all(
        reason.params.get("attempt") == "band"
        and "owner" in reason.params
        and "page" in reason.params
        for reason in conflicts
    )
    moved = [reason for reason in paper.findings if reason.code == "once.moved"]
    assert len(moved) == len({reason.params["item"] for reason in moved})
    moved_items = {reason.params["item"] for reason in moved}
    assert paper.ledger is not None
    for number in paper.ledger.numbers.values():
        if number.destination == "More":
            assert not (set(number.item_ids) & moved_items)
