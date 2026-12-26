"""The fixture pack memo: content keys, immutable hits, mutation isolation and refusals."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.curated.editor import PRESETS, Edition, edit
from app.curated.probes import pack_cache
from app.curated.probes.fixture_inputs import fixture_facts
from app.curated.styles import load_style


def _inputs():
    facts = fixture_facts()
    style = load_style()
    edition = Edition(
        edition_id="cache-fixture",
        date=date(2026, 12, 1),
        pool=list(facts.values()),
        reader_name="Cache",
        facts_version="fixture-1",
        preset=PRESETS["Weekend"],
        source_desks={},
    )
    editorial = edit(edition, cut_rule=style.body_cut, style=style)
    return style, editorial, facts


def test_the_key_changes_on_every_input_and_equal_copies_are_one_key() -> None:
    key = cast(Any, pack_cache.compose_key)
    style, editorial, facts = _inputs()
    base = key(style=style, editorial=editorial, facts=facts, frames=("a4",), goodbye="")
    equal = key(
        style=style.model_copy(deep=True),
        editorial=editorial.model_copy(deep=True),
        facts=dict(facts),
        frames=("a4",),
        goodbye="",
    )
    assert equal == base
    first_key = next(iter(facts))
    changed: dict[str, dict[str, Any]] = {
        "style": {"style": style.model_copy(update={"version": "9.9.9"})},
        "editorial": {"editorial": editorial.model_copy(update={"label": "another"})},
        "facts": {
            "facts": {
                **facts,
                first_key: facts[first_key].model_copy(update={"title": "Another title"}),
            }
        },
        "facts order": {"facts": dict(reversed(list(facts.items())))},
        "frames": {"frames": ("a4", "phone")},
        "goodbye": {"goodbye": "bye"},
    }
    for name, override in changed.items():
        args: dict[str, Any] = {
            "style": style,
            "editorial": editorial,
            "facts": facts,
            "frames": ("a4",),
            "goodbye": "",
            **override,
        }
        assert key(**args) != base, f"the key ignores {name}"


def test_identical_inputs_share_one_composition_and_return_isolated_copies(
    monkeypatch,
) -> None:
    cached = cast(Any, pack_cache.compose_cached)
    style, editorial, facts = _inputs()
    calls: list[str] = []

    def fake_compose(**kwargs):
        calls.append(kwargs["editorial"].edition_id)
        return SimpleNamespace(pages=["page"], facts=dict(kwargs["facts"]))

    monkeypatch.setattr(pack_cache, "compose_plans", fake_compose)
    pack_cache.clear()
    try:
        first = cached(style=style, editorial=editorial, facts=facts, frames=("a4",))
        second = cached(style=style, editorial=editorial, facts=facts, frames=("a4",))
        assert calls == ["cache-fixture"]
        assert first is not second and first.pages == second.pages
        first.pages.append("mutated")
        first.facts.clear()
        third = cached(style=style, editorial=editorial, facts=facts, frames=("a4",))
        assert calls == ["cache-fixture"], "a reused entry was recomputed"
        assert third.pages == ["page"] and len(third.facts) == len(facts), "mutation bled"
        fourth = cached(
            style=style.model_copy(update={"version": "9.9.9"}),
            editorial=editorial,
            facts=facts,
            frames=("a4",),
        )
        assert len(calls) == 2, "a changed style reused the old key"
        assert fourth is not third
        cached(
            style=style,
            editorial=editorial.model_copy(update={"label": "another"}),
            facts=facts,
            frames=("a4",),
        )
        assert len(calls) == 3
    finally:
        pack_cache.clear()


def test_stateful_observable_calls_bypass_the_memo_and_refusals_are_not_stored(
    monkeypatch,
) -> None:
    cached = cast(Any, pack_cache.compose_cached)
    style, editorial, facts = _inputs()
    calls: list[int] = []

    def fake_compose(**kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise ValueError("refused")
        return SimpleNamespace(pages=["page"])

    monkeypatch.setattr(pack_cache, "compose_plans", fake_compose)
    pack_cache.clear()
    try:
        with pytest.raises(ValueError):
            cached(style=style, editorial=editorial, facts=facts, frames=("a4",))
        composed = cached(style=style, editorial=editorial, facts=facts, frames=("a4",))
        assert composed.pages == ["page"] and len(calls) == 2, "a refusal left an entry behind"
        for override in (
            {"on_stage": object()},
            {"on_stage": object()},
            {"variants": (object(),)},
            {"executor": object()},
        ):
            cached(style=style, editorial=editorial, facts=facts, frames=("a4",), **override)
        assert len(calls) == 6, "an observable call was served from or stored in the memo"
        cached(style=style, editorial=editorial, facts=facts, frames=("a4",))
        assert len(calls) == 6
    finally:
        pack_cache.clear()
