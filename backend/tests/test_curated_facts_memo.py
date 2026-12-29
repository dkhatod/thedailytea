"""The facts memo: one build per exact content, bounded, refusals remembered.

`services.curated_facts.facts_with_memo` sits in front of `build_facts`: warm issues rebuild
the same stored versions' facts, and the answer is a pure function of the version and its
cross-item context. A hit must be the same facts a rebuild would state, and a change in any
input must miss; the store is bounded so a long-lived worker's memory stays a stated ceiling.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest

from app.curated.contracts.facts import ItemFacts
from app.curated.facts import FactsError, StoredVersion
from app.services import curated_facts


def _stored(**overrides) -> StoredVersion:
    base = {
        "item_id": "item-1",
        "version_id": "version-1",
        "source_id": "source-1",
        "plugin_id": "rss",
        "type": "article",
        "payload": {"title": "A title", "body": [{"kind": "paragraph", "text": "Words."}]},
        "title": "A title",
        "url": "https://example.test/a",
        "published_at": datetime(2026, 12, 1, tzinfo=UTC),
        "outlet": "The Outlet",
        "stated_name": None,
    }
    base.update(overrides)
    return StoredVersion(**base)


def _call(
    stored: StoredVersion,
    *,
    siblings: tuple[str, ...] = (),
    source_pictures: dict[str, dict[str, int]] | None = None,
    named_hosts: dict[str, str] | None = None,
) -> ItemFacts:
    return curated_facts.facts_with_memo(
        stored,
        siblings=siblings,
        source_pictures=source_pictures or {},
        named_hosts=named_hosts or {},
    )


def test_one_build_per_exact_content_and_a_miss_on_any_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    curated_facts._FACTS.clear()
    calls: list[str] = []
    real = curated_facts.build_facts

    def counting(stored, **kwargs):
        calls.append(stored.version_id)
        return real(stored, **kwargs)

    monkeypatch.setattr(curated_facts, "build_facts", counting)
    stored = _stored()
    first = _call(stored)
    second = _call(_stored())  # equal content, a new object
    assert first == second
    assert calls == ["version-1"], "the second warm issue must not rebuild the facts"
    changed = _stored(payload={**stored.payload, "title": "Another"})
    _call(changed)
    _call(stored, siblings=("Another outlet",))
    _call(stored, source_pictures={"source-1": {"photo": 3}})
    _call(stored, named_hosts={"example.test": "Example"})
    assert len(calls) == 5, "a change to the version or its context must miss"


def test_an_items_key_ignores_other_sources_and_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    curated_facts._FACTS.clear()
    calls: list[str] = []
    real = curated_facts.build_facts

    def counting(stored, **kwargs):
        calls.append(stored.version_id)
        return real(stored, **kwargs)

    monkeypatch.setattr(curated_facts, "build_facts", counting)
    stored = _stored()
    first = _call(
        stored,
        source_pictures={"source-1": {"logo": 3}, "source-2": {"other": 3}},
        named_hosts={"example.test": "Example", "other.test": "Other"},
    )
    second = _call(
        _stored(),
        source_pictures={"source-1": {"logo": 3}, "source-2": {"other": 4, "new": 3}},
        named_hosts={"example.test": "Example", "other.test": "Renamed", "new.test": "New"},
    )
    assert first.model_dump_json() == second.model_dump_json()
    assert calls == ["version-1"]
    _call(stored, source_pictures={"source-1": {"logo": 4}})
    _call(stored, named_hosts={"example.test": "Example Two"})
    assert calls == ["version-1"] * 3


def test_a_refusal_is_remembered_and_raised_as_facts_error(monkeypatch: pytest.MonkeyPatch) -> None:
    curated_facts._FACTS.clear()
    calls: list[str] = []

    def refusing(stored, **kwargs):
        calls.append(stored.version_id)
        raise FactsError("states no title")

    monkeypatch.setattr(curated_facts, "build_facts", refusing)
    stored = _stored(title=None, payload={"body": []})
    for _ in range(2):
        with pytest.raises(FactsError):
            _call(stored)
    assert calls == ["version-1"]


def test_the_store_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    memo = curated_facts._FactsMemo(limit=2)
    assert memo.get("a") is None
    memo.put("a", (True, 1))
    memo.put("b", (True, 2))
    memo.put("c", (True, 3))
    assert memo.get("a") is None
    assert memo.get("b") is not None and memo.get("c") is not None


def _pool_payload(title: str, *, image: str | None = None, source_name: str | None = None):
    payload: dict[str, object] = {
        "title": title,
        "summary": f"{title} summary",
        "author": "Ana Ruiz",
        "published_at": "2026-11-16T07:00:00+00:00",
        "body": [{"kind": "paragraph", "text": f"{title} body words. " * 12}],
    }
    if image is not None:
        payload["image"] = {"url": image, "width": 1200, "height": 800}
    if source_name is not None:
        payload["source_name"] = source_name
    return payload


def _candidate(source_id, alias: str, title: str, **kwargs):
    from app.core.item_ref import ItemRef
    from app.repositories.editions import PoolCandidate

    now = datetime(2026, 11, 16, tzinfo=UTC)
    payload = _pool_payload(title, **kwargs)
    return PoolCandidate(
        ref=ItemRef(uuid.uuid4(), uuid.uuid4(), None, now, now, alias, "article"),
        source_id=source_id,
        title=title,
        url=f"https://{alias}.example/{title.replace(' ', '-')}",
        payload=payload,
        content_hash=b"\x05" * 32,
    )


@pytest.mark.asyncio
async def test_an_unrelated_sources_context_change_rebuilds_no_unchanged_item(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock

    from app.repositories.editions import Source
    from app.services import curated_compose, curated_inputs

    monkeypatch.setattr(curated_inputs, "declarations_for_plugins", AsyncMock(return_value={}))
    curated_facts._FACTS.clear()
    calls: list[str] = []
    real = curated_facts.build_facts

    def counting(stored, **kwargs):
        calls.append(stored.item_id)
        return real(stored, **kwargs)

    monkeypatch.setattr(curated_facts, "build_facts", counting)
    alpha_id, beta_id, gamma_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    sources = [
        Source(alpha_id, "Alpha", "alpha", 1, ()),
        Source(beta_id, "Beta", "beta", 1, ()),
        Source(gamma_id, "Gamma", "gamma", 1, ()),
    ]
    service = curated_compose.CuratedComposeService(AsyncMock(), user_id=uuid.uuid4())
    service._plugins.plugins = AsyncMock(
        return_value={alpha_id: "rss", beta_id: "rss", gamma_id: "rss"}
    )
    logo = "https://pictures.example/beta-logo.jpg"
    alpha = [_candidate(alpha_id, "alpha", f"Alpha {n}") for n in range(2)]
    beta = [_candidate(beta_id, "beta", f"Beta {n}", image=logo) for n in range(3)]
    gamma = [_candidate(gamma_id, "gamma", "Gamma 0")]

    first, _ = await service.facts([*alpha, *beta, *gamma], sources)
    assert len(calls) == len(first) == 6
    alpha_bytes = {key: first[key].model_dump_json() for key in (str(c.ref.item_id) for c in alpha)}
    beta_bytes = {key: first[key].model_dump_json() for key in (str(c.ref.item_id) for c in beta)}
    gamma_ids = {str(c.ref.item_id) for c in gamma}
    beta_ids = {str(c.ref.item_id) for c in beta}
    alpha_ids = set(alpha_bytes)

    calls.clear()
    second, _ = await service.facts([*alpha, *beta, *gamma], sources)
    assert calls == [], "the unchanged warm issue must hit every item"
    assert all(second[key].model_dump_json() == value for key, value in alpha_bytes.items())

    calls.clear()
    gamma_named = [_candidate(gamma_id, "gamma", "Gamma 0", source_name="Gamma News")]
    named, _ = await service.facts([*alpha, *beta, *gamma_named], sources)
    assert set(calls) == {str(gamma_named[0].ref.item_id)}, calls
    assert all(named[key].model_dump_json() == value for key, value in alpha_bytes.items())
    assert all(named[key].model_dump_json() == value for key, value in beta_bytes.items())

    calls.clear()
    beta_extra = [_candidate(beta_id, "beta", "Beta 3", image=logo)]
    widened, _ = await service.facts([*alpha, *beta, *beta_extra, *gamma_named], sources)
    assert set(calls) == beta_ids | {str(beta_extra[0].ref.item_id)}, calls
    assert all(widened[key].model_dump_json() == value for key, value in alpha_bytes.items())
    assert (
        widened[str(gamma_named[0].ref.item_id)].model_dump_json()
        == named[str(gamma_named[0].ref.item_id)].model_dump_json()
    )
    assert alpha_ids.isdisjoint(beta_ids) and gamma_ids.isdisjoint(alpha_ids)
