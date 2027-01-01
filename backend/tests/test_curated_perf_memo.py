"""Focused guards for the form memo (PERF, slot 2).

The reel proves byte identity on ten real days; these tests pin the boundary the reel
cannot isolate: a form memo that reads exactly the fields the form rule reads.
"""

from __future__ import annotations

import inspect
from typing import Any

from app.curated.contracts import form_memo as form_contract
from app.curated.contracts.facts import ItemFacts, Length
from app.curated.contracts.form import form_of, judge_form
from tests.curated_fixture import load_facts

#: The judge's parameter name -> the facts field the memo key must carry.
_JUDGE_PARAM_TO_FACT = {
    "title": "title",
    "deck": "deck",
    "body": "body",
    "kind": "kind",
    "platform": "source_id",
    "length": "length",
    "url": "url",
    "declared_form": "form",
}


def _changed(item: ItemFacts, field: str) -> ItemFacts:
    """One honest change to one judged field, with the item version held fixed."""
    changes: dict[str, Any] = {
        "title": item.title + "?",
        "deck": (item.deck or "") + "?",
        "body": (*item.body, item.body[0]),
        "kind": "video" if item.kind != "video" else "article",
        "source_id": item.source_id + "-probe",
        "length": Length(value=99, unit="watch", source="counted"),
        "url": (item.url or "https://example.test/") + "?probe",
        "form": "event" if item.form != "event" else "article",
    }
    return item.model_copy(update={field: changes[field]})


def _judged(item: ItemFacts) -> Any:
    """The form judge over one item's judged fields, declared form included."""
    return judge_form(
        title=item.title,
        deck=item.deck,
        body=item.body,
        kind=item.kind,
        platform=item.source_id,
        length=item.length,
        url=item.url,
        declared_form=item.form,
    ).form


def test_form_key_covers_every_judge_parameter() -> None:
    """A new judge parameter must fail this guard until the memo key names it."""
    assert set(inspect.signature(judge_form).parameters) == set(_JUDGE_PARAM_TO_FACT)
    item = next(one for one in load_facts().values() if one.body)
    base = form_contract._form_key(item)
    for parameter, field in _JUDGE_PARAM_TO_FACT.items():
        changed = _changed(item, field)
        assert changed.version_id == item.version_id
        assert form_contract._form_key(changed) != base, f"the key omits {parameter} ({field})"


def test_a_form_memo_reads_the_fields_the_rule_reads(monkeypatch: Any) -> None:
    """Repeat hits; the same version id with a changed judged field misses."""
    # A new version id keeps this probe independent of earlier tests in the same process.
    item = next(
        one for one in load_facts().values() if one.body and _judged(one) == "article"
    ).model_copy(update={"version_id": "perf-form-probe-v1"})
    expected = _judged(item)
    calls: list[Any] = []
    original = form_contract.judge_form

    def spy(*args: Any, **kwargs: Any) -> Any:
        calls.append(kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(form_contract, "judge_form", spy)
    assert form_of(item) == expected
    assert form_of(item) == expected
    assert len(calls) == 1, f"an unchanged item must hit the form memo: {len(calls)} judgements"
    changed = item.model_copy(update={"kind": "video"})
    assert changed.version_id == item.version_id
    assert form_of(changed) == "video", "a reused version id must not hide a changed body field"
    assert len(calls) == 2, f"a changed item must miss the form memo: {len(calls)} judgements"
