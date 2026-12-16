"""The preview of a curated paper (ADR-0088 am.09 step 2; ADR-0089 §1).

**Written before the implementation** (TDD). Marked `slow`: the claim is that a curated
paper's preview is the paper the scheduler would print, drawn from the same run.

One endpoint answers every paper (`app/api/v1/editions.py` is curated-only), and a paper
answers with its own material: the a4 page plan the run decided, one placement-less row per
printed item, and one fill line per desk. A paper has no layout to draft, so a request that
carries one is refused rather than answered with a paper nobody asked for; `sketch` is no
longer a preview question and is refused as an unknown mode.

The rows a preview must not write are proved in `test_edition_preview_writes_nothing.py`.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.editor.desks import open_desks
from app.curated.styles import load_style
from app.services.compose import ComposeService
from app.services.curated_compose import CuratedQuestionRefused
from app.services.paper_desks import followed_style
from tests.preview_fixtures import LAYOUT, NOW, auth_cookie, curated_paper
from tests.preview_fixtures import client as client
from tests.support import make_user

pytestmark = pytest.mark.slow

#: A desk the style really prints, so a refusal is about the question and not the name.
DESK = load_style().desks[0].id

#: The legacy placement fields a curated row does not carry (ADR-0089 §5).
_DROPPED = {
    "page", "row", "col", "col_span", "row_span", "block_key", "role", "part", "parts",
    "continues_on_page", "continued_from_page", "block_start", "block_end", "lines",
    "display", "facets",
}  # fmt: skip


async def preview(
    client: httpx.AsyncClient, profile: uuid.UUID, body: dict[str, object]
) -> httpx.Response:
    return await client.post(f"/v1/profiles/{profile}/editions/preview", json=body)


async def test_a_curated_paper_previews_the_paper_it_would_print(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A curated paper asks the endpoint nothing but "today", and gets its own plan.

    Written first: today the request fails before the engine is chosen, because the
    preview validates a layout a curated paper never has (`422 invalid_layout`).
    """
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)

    response = await preview(client, profile, {})
    assert response.status_code == 200, response.text
    body = response.json()

    assert response.headers["cache-control"] == "no-store"
    assert (body["id"], body["number"], body["status"]) == ("", 0, "preview")
    assert body["profile_id"] == str(profile)
    assert body["mode"] == "today"
    assert body["composer_version"].startswith("curated/")
    assert body["frozen_layout"]["engine"] == "curated"
    # The plan the reader draws, for the frame the edition counts its pages on.
    assert set(body["page_plans"]) == {"a4"}
    assert body["page_count"] == len(body["page_plans"]["a4"]["pages"])
    assert len(body["items"]) == 2


async def test_a_curated_preview_refuses_a_draft_layout(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A curated paper has no layout to draft: its paper is the style and the day.

    The refusal is about the field, not the value: a layout that would save is refused
    exactly like one that would not, because neither is what decides this paper.
    """
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)

    for draft in (LAYOUT, {}):
        response = await preview(client, profile, {"layout": draft})
        assert response.status_code == 422, response.text
        assert response.json()["code"] == "preview_layout_unsupported"


async def test_a_curated_preview_refuses_a_desk_it_does_not_print(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A question about one desk names a desk the style prints, or it names nothing."""
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)

    response = await preview(client, profile, {"mode": "fullest", "section": "no_such_desk"})
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "preview_section_unknown"


async def test_a_preview_refuses_sketch_as_an_unknown_mode(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Sketch is gone end-to-end (ADR-0088 am.09; S2): it is not a preview question."""
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)

    response = await preview(client, profile, {"mode": "sketch", "section": DESK})
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "invalid_preview_mode"


async def test_a_curated_preview_carries_the_record_a_curated_edition_carries(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The other fields are the curated record's, not the legacy page's.

    A curated edition's row is placement-less and its detail carries no item text
    (ADR-0089 §5, ADR-0090), so its preview names each item and nothing else. It cuts
    nothing and claims nothing seen, it has no legacy geometry, and its page is the plan,
    so the ceiling is the plan's own last page.
    """
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)

    body = (await preview(client, profile, {})).json()

    for item in body["items"]:
        assert not set(item) & _DROPPED, sorted(set(item) & _DROPPED)
        assert (item["summary"], item["body"], item["author"], item["image"]) == (None,) * 4
        assert item["section_key"] in {"read", "watch", "listen", "ahead"}
        assert item["title"] and item["url"]
    assert (body["cut_window_count"], body["cut_seen_count"], body["ceiling_cuts"]) == (0, 0, 0)
    assert (body["geometry"], body["type_spec"], body["notes"]) == ({}, {}, [])
    assert body["plan_index_rows"] is None
    assert body["page_ceiling"] == body["page_count"]


async def test_a_curated_preview_names_every_desks_fill(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """One line per desk the style prints: what it may spend, spent, placed and could hold.

    A legacy section states its allowance as the pages it authored; a curated desk states
    it as the `page_cap` a designer tuned (None = as long as its reading is). A desk that
    placed nothing is quiet, and the preview says which desks those were.
    """
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)

    body = (await preview(client, profile, {})).json()
    fill = {line["section_key"]: line for line in body["fill"]}

    # Only the desks this paper prints, in its own style: a wire desk is a section when the
    # reader follows a topic that makes it one, and an opt-in desk nobody asked for takes no
    # share (ADR-0100), so it prints nothing and spends nothing.
    style = await followed_style(session, user_id=user, profile_id=profile)
    printed_desks = {row.id for row in open_desks(style)}
    assert set(fill) == printed_desks
    assert all(line["starts_on"] is None for line in body["fill"]), "a curated page has no letter"
    placed = sum(line["items_placed"] for line in body["fill"])
    assert placed == len(body["items"]), "every printed item is one desk's"
    assert [line["section_key"] for line in body["fill"] if line["items_placed"]] != []
    assert all(line["quiet"] == (line["items_placed"] == 0) for line in body["fill"]), (
        "a desk that placed nothing is quiet"
    )
    assert {section["section_key"] for section in body["quiet_sections"]} == {
        line["section_key"] for line in body["fill"] if line["quiet"]
    }
    assert all(section["empty"] and section["title"] for section in body["quiet_sections"])
    page_caps = {row.id: row.page_cap for row in style.desks}
    for key, line in fill.items():
        assert line["pages_allowance"] == page_caps[key]
        assert 0 <= line["pages_used"] <= (line["pages_allowance"] or line["pages_used"])
        assert line["items_available"] >= line["items_placed"]


def _feats(plan: dict) -> set[str]:
    """The items the plan gives room to as features (its own page records say so)."""
    return {item for page in plan["pages"] for item in page["feats"]}


def _without_edition(plan: dict) -> str:
    """One page plan as bytes, with the edition id blanked: the only input two differ in.

    `critic.score_binding.binding` is a hash of that same edition id, so it is blanked too:
    the paper is the claim, and the binding is the edition's witness, not a second paper.
    """
    text = json.dumps({**plan, "edition_id": ""}, sort_keys=True)
    return re.sub(r'"binding": "[0-9a-f]+"', '"binding": ""', text)


async def test_the_preview_draws_the_page_the_compose_prints(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The fidelity lock: a preview of a curated paper is the paper, not a lookalike.

    A preview is a promise about the next edition (ADR-0043), so for a curated paper the
    promise is the whole plan: the a4 frame the reader draws, and the placement-less rows
    the detail names. The edition id and the critic's binding are the only fields two
    otherwise identical papers may differ in.
    """
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)

    previewed = (await preview(client, profile, {})).json()

    # The preview predicts the *next* edition, so it runs first.
    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()
    detail = await client.get(f"/v1/editions/{edition_id}")
    assert detail.status_code == 200, detail.text
    stored = await client.get(f"/v1/editions/{edition_id}/plan?frame=a4")
    assert stored.status_code == 200, stored.text

    assert _without_edition(previewed["page_plans"]["a4"]) == _without_edition(
        stored.json()["page_plan"]
    ), "the preview must draw the plan the compose stores"
    assert previewed["items"] == detail.json()["items"], "the same rows, field for field"


async def test_the_fullest_view_drops_one_desks_history_and_no_others(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The second question, for the engine that answers it one desk at a time.

    `fullest` here is the desk shown without the paper's memory of it: the stories the paper
    already gave room to may be featured again by *that* desk, and no other desk forgets
    anything. The carry-over window is untouched — this drops history, not the window.
    """
    user = await make_user(session)
    # Inside the carry-over window and older than today: the pool may still use them, so
    # only the paper's memory decides whether they can be featured again.
    profile = await curated_paper(session, user, ago=timedelta(days=2))
    await auth_cookie(client, session, user)

    # The paper prints them once, and remembers what it gave room to.
    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()
    stored = await session.scalar(
        text("SELECT composer_plan -> 'editorial' FROM editions WHERE id = :e"), {"e": edition_id}
    )
    featured = {feature["item_id"] for feature in stored["features"]}
    assert featured, "the paper must give one of them room, or there is no memory to drop"
    desk = next(row["desk_id"] for row in stored["desks"] if featured & set(row["item_ids"]))

    today = (await preview(client, profile, {})).json()
    fullest = (await preview(client, profile, {"mode": "fullest", "section": desk})).json()
    neighbour_key = next(
        line["section_key"] for line in today["fill"] if line["section_key"] != desk
    )
    neighbour = (
        await preview(client, profile, {"mode": "fullest", "section": neighbour_key})
    ).json()

    assert fullest["mode"] == "fullest"
    assert not featured & _feats(today["page_plans"]["a4"]), "the paper remembers"
    assert featured & _feats(fullest["page_plans"]["a4"]), "its own desk forgets"
    assert _without_edition(neighbour["page_plans"]["a4"]) == _without_edition(
        today["page_plans"]["a4"]
    ), "another desk's fullest view is today's paper"


async def test_a_fullest_question_names_the_desk_it_asks_about(session: AsyncSession) -> None:
    """The trap: `fullest` answered with today's paper, which looks right and says nothing.

    For a curated paper `fullest` is one desk's history dropped and the rest of the paper
    left as it stands, so a question that names no desk has no answer the engine could give.
    A caller that reaches the service directly (not through the route, which refuses the
    request with `422 preview_section_unknown`) is told so instead of being handed today.
    """
    user = await make_user(session)
    profile = await curated_paper(session, user)

    with pytest.raises(CuratedQuestionRefused) as refused:
        await ComposeService(session).plan(profile, now=NOW, trigger="preview", fullest=True)
    assert refused.value.question == "fullest"

    with pytest.raises(CuratedQuestionRefused) as refused:
        await ComposeService(session).plan(profile, now=NOW, trigger="preview", sketch=True)
    assert refused.value.question == "sketch"
    assert refused.value.reason == {
        "kind": "composer",
        "code": "curated-question-refused",
        "params": {"question": "sketch"},
    }

    with pytest.raises(CuratedQuestionRefused) as refused:
        await ComposeService(session).plan(
            profile, now=NOW, trigger="preview", layout={"schema": 3, "sections": []}
        )
    assert refused.value.reason == {
        "kind": "composer",
        "code": "curated-question-refused",
        "params": {"question": "layout"},
    }
