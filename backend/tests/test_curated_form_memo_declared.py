"""Declared-form guard for the form memo: a changed declaration misses the memo."""

from __future__ import annotations

from typing import Any

from app.curated.contracts import form_memo as form_contract
from app.curated.contracts.form import form_of
from tests.curated_fixture import load_facts


def _spy(monkeypatch: Any) -> list[Any]:
    calls: list[Any] = []
    original = form_contract.judge_form

    def spy(*args: Any, **kwargs: Any) -> Any:
        calls.append(kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(form_contract, "judge_form", spy)
    return calls


def test_declared_form_change_misses_the_form_memo(monkeypatch: Any) -> None:
    """A source-declared form wins and a changed declaration misses the memo."""
    item = next(one for one in load_facts().values() if one.body).model_copy(
        update={"version_id": "perf-form-declared-probe-v1", "form": None}
    )
    calls = _spy(monkeypatch)
    first = form_of(item)
    assert form_of(item) == first
    assert len(calls) == 1, f"an unchanged item must hit the memo: {len(calls)} judgements"
    declared = item.model_copy(update={"form": "event"})
    assert declared.version_id == item.version_id
    assert form_of(declared) == "event", "the declared form must win over the heuristics"
    assert calls[-1]["declared_form"] == "event"
    assert len(calls) == 2, f"a declared_form change must miss the memo: {len(calls)} judgements"
    other = item.model_copy(update={"form": "commerce"})
    assert form_of(other) == "commerce"
    assert len(calls) == 3, f"a different declared_form must judge once: {len(calls)} judgements"
    assert form_of(other) == "commerce"
    assert len(calls) == 3, f"the declared item must hit its own memo entry: {len(calls)}"
