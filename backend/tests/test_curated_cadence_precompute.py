"""ADR-0108: the editor measures the pool's cadence once, then uses that table.

The falsifier counts the real calls from `edit()` on an ordinary pool. A second test
pins the plan the reader receives, so the fix cannot buy one scan by changing the
features, their reasons, their weights, the order or the rundown. Neither test builds
a standing load case: scale evidence belongs to a harness, not to every fast gate.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import fields
from datetime import timedelta

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import JsonScalar
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.editor import edition_plan as editor_plan
from app.curated.editor import select as editor_select
from app.curated.editor import signals
from app.curated.editor.select import select
from app.curated.editor.signals import score
from tests.curated_editor_fixtures import WHEN, edit, edition, facts, house_bids

#: The plan of `_pool()` before cadence was precomputed. Any change to points,
#: reason kind/code/params, ordering keys or outputs changes this digest.
ORIGINAL_PLAN_DIGEST = "673330d0eaebb8c86308e3a6a9d8dfeaa2ebb553f0427e1ece74d3686d279081"


def _pool() -> list[ItemFacts]:
    """A few sources, a shared one with distinct days, and enough rows to hit the cap."""
    pool = [
        facts("shared0", minutes=3, published=WHEN),
        facts("shared1", minutes=3, published=WHEN - timedelta(days=7)),
        facts("shared2", minutes=3, published=WHEN - timedelta(days=14)),
        facts(
            "other0",
            minutes=4,
            source="src2",
            creator="Bea",
            published=WHEN,
        ),
        facts(
            "other1",
            minutes=4,
            source="src2",
            creator="Bea",
            published=WHEN - timedelta(days=30),
        ),
        facts("single", minutes=2, source="src3", creator="Cy", published=WHEN),
    ]
    pool += [
        facts(
            f"row{n:02d}",
            minutes=2,
            source=f"row{n % 3}",
            creator=f"Row {n % 3}",
            published=WHEN - timedelta(days=n % 5),
        )
        for n in range(26)
    ]
    return pool


def _plan_digest(plan: EditorialPlan) -> str:
    """The reader-visible decisions of a plan, in one comparable value."""
    answer: dict[str, object] = {
        "lead": plan.lead,
        "features": [
            {
                "id": feature.item_id,
                "mode": feature.mode,
                "weight": feature.weight,
                "reasons": [
                    [reason.kind, reason.code, _params(reason.params)] for reason in feature.reasons
                ],
            }
            for feature in plan.features
        ],
        "order": list(plan.order),
        "rundown": [[group.group_id, list(group.item_ids)] for group in plan.rundown],
        "more": [[row.source_id, list(row.item_ids)] for row in plan.rundown_more],
        "counts": [plan.counts.features, plan.counts.rundown],
        "extent": [plan.extent.read, plan.extent.watch, plan.extent.listen],
        "rarity": [
            [reason.kind, reason.code, _params(reason.params)]
            for feature in plan.features
            for reason in feature.reasons
            if reason.code == "rarity"
        ],
    }
    return hashlib.sha256(
        json.dumps(answer, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _params(params: dict[str, JsonScalar]) -> dict[str, JsonScalar]:
    return dict(params)


def test_edit_leaves_the_edition_unchanged() -> None:
    """The table lives for one edit, not as a field on the edition (ADR-0108)."""
    ed = edition(*_pool())
    edit(ed)
    assert set(ed.__dict__) == {field.name for field in fields(ed)}


def test_edit_measures_the_pool_once(monkeypatch) -> None:
    """One edit scans the pool once, however many candidates and rows it scores."""
    pool = _pool()
    calls: list[int] = []
    original = signals.pool_cadence

    def counting(scanned: Sequence[ItemFacts]) -> dict[str, int]:
        calls.append(len(scanned))
        return original(scanned)

    monkeypatch.setattr(editor_plan, "pool_cadence", counting)
    edit(edition(*pool))
    assert calls == [len(pool)]


def test_the_precomputed_table_keeps_the_reader_s_plan() -> None:
    """The old plan is the oracle: points, reasons, order, cap and totals stay put."""
    plan = edit(edition(*_pool()))
    assert _plan_digest(plan) == ORIGINAL_PLAN_DIGEST


def test_a_table_given_to_score_is_used_without_scanning_the_pool(monkeypatch) -> None:
    """The table is the authority for rarity once it has been measured."""
    item = facts("a", minutes=2, published=WHEN)

    def forbidden(pool: Sequence[ItemFacts]) -> dict[str, int]:
        pytest.fail(f"the pool was scanned again: {len(pool)} items")

    monkeypatch.setattr(signals, "pool_cadence", forbidden)
    _, reasons = score(item, edition(item), remaining=60, cadence={"src1": 30}, bids=house_bids())
    rarity = next(reason for reason in reasons if reason.code == "rarity")
    assert rarity.kind == "signal"
    assert rarity.params == {"who": "Harbour Notes", "every": "once a month"}


def test_select_forwards_the_table_to_its_scores(monkeypatch) -> None:
    """A caller that already measured the pool never pays for a second scan."""
    pool = [
        facts("a", minutes=2, published=WHEN),
        facts("b", minutes=2, published=WHEN - timedelta(days=1)),
    ]

    def forbidden(scanned: Sequence[ItemFacts]) -> dict[str, int]:
        pytest.fail(f"select scanned {len(scanned)} items despite being given a table")

    monkeypatch.setattr(editor_select, "pool_cadence", forbidden)
    placed = select(edition(*pool), cadence={"src1": 30}, cut_rule=HOUSE_RULE, bids=house_bids())
    assert placed
    assert any(reason.code == "rarity" for reason in placed[0].reasons)
    assert next(r for r in placed[0].reasons if r.code == "rarity").params == {
        "who": "Harbour Notes",
        "every": "once a month",
    }


def test_two_editions_keep_their_own_cadence() -> None:
    """No measurement outlives its edition: a different pool states a different rarity."""
    near = edition(
        facts("a", minutes=2, published=WHEN),
        facts("b", minutes=2, published=WHEN - timedelta(days=1)),
    )
    far = edition(
        facts("c", minutes=2, published=WHEN),
        facts("d", minutes=2, published=WHEN - timedelta(days=30)),
    )

    def rarity_words(plan: EditorialPlan) -> list[JsonScalar]:
        return [
            reason.params["every"]
            for feature in plan.features
            for reason in feature.reasons
            if reason.code == "rarity"
        ]

    assert rarity_words(edit(near)) == ["every day"]
    assert rarity_words(edit(far)) == ["once a month"]
