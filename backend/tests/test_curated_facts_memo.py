"""The facts memo: one build per exact content, bounded, refusals remembered.

`services.curated_facts.facts_with_memo` sits in front of `build_facts`: warm issues rebuild
the same stored versions' facts, and the answer is a pure function of the version and its
cross-item context. A hit must be the same facts a rebuild would state, and a change in any
input must miss; the store is bounded so a long-lived worker's memory stays a stated ceiling.
"""

from __future__ import annotations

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
    stored: StoredVersion, context_key: str = "ctx", siblings: tuple[str, ...] = ()
) -> ItemFacts:
    return curated_facts.facts_with_memo(
        stored,
        siblings=siblings,
        source_pictures={},
        named_hosts={},
        context_key=context_key,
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
    _call(stored, context_key="another-context")
    _call(stored, siblings=("Another outlet",))
    assert len(calls) == 4, "a change to the version or its context must miss"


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
