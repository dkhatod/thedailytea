"""Competing space-cut stories must share the receiving block's capacity."""

from datetime import timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

import app.composition.recovery as recovery_module
import app.services.compose as compose_module
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper
from tests.test_dk0164_hand_back_service import BIG, _cuts, _printed


@pytest.mark.parametrize("has_fresh", [False, True])
async def test_two_hand_backs_compete_for_one_spare_slot(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, has_fresh: bool
) -> None:
    plans = []

    def record(real):
        def record_solve(*args, **kwargs):
            plan = real(*args, **kwargs)
            plans.append(plan)
            return plan

        return record_solve

    # The paper's own solve lives in the service; the hand-back's one extra solve
    # lives in `app.composition.recovery`. Both must land in `plans`, in order.
    monkeypatch.setattr(compose_module, "solve", record(compose_module.solve))
    monkeypatch.setattr(recovery_module, "solve", record(recovery_module.solve))
    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Competing hand-backs",
        "sections": [
            {"key": "front", "title": "Front", "feed": {"aliases": ["alpha", "beta"]}, "pages": 1},
            {
                "key": "later",
                "title": "Later",
                "feed": {"aliases": ["alpha", "gamma"]},
                "blocks": [
                    {
                        "key": "one",
                        "max": 2 if has_fresh else 1,
                        "selection": {"feed": {"aliases": ["alpha", "gamma"]}},
                    }
                ],
            },
        ],
    }
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha", "beta", "gamma"], layout=layout
    )
    for index, title in enumerate(("Big one", "Big two")):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=title,
            title=title,
            url=f"https://example.com/big-{index}",
            published_at=NOW - timedelta(minutes=5 + index),
            payload={"body": [{"kind": "paragraph", "text": BIG}]},
        )
    ordinary = [("beta", "Small", 7)]
    if has_fresh:
        ordinary.append(("gamma", "Fresh", 1))
    for alias, title, minutes in ordinary:
        await seed_item(
            session,
            user_id=user,
            source_id=sources[alias],
            external_id=title,
            title=title,
            url=f"https://example.com/{title.lower()}",
            published_at=NOW - timedelta(minutes=minutes),
        )
    edition = await _compose(session, profile)
    printed = await _printed(session, edition)
    later = [title for section, title in printed if section == "later"]
    cuts = await _cuts(session, edition)
    assert ("Fresh" in later) == has_fresh
    front_cuts = [
        cut
        for cut in plans[0].cuts
        if cut.code == "cut_moved_for_space" and cut.params.get("section") == "front"
    ]
    assert len(front_cuts) >= 2, front_cuts
    assert len(plans) == 2
    before = {p.item_version_id for p in plans[0].placements}
    after = {p.item_version_id for p in plans[1].placements}
    assert before <= after, (before - after, printed)
    assert len(later) <= (2 if has_fresh else 1), (later, cuts)
    assert sum(title.startswith("Big") for title in later) == 1, (later, cuts)
    assert ("front", "cut_moved_for_space", "front_page") in cuts
