"""Focused guard for the form memo (PERF, slot 2).

The reel proves byte identity on ten real days; this test pins the boundary the reel
cannot isolate: a form memo that reads exactly the fields the form rule reads.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts import form as form_contract
from app.curated.contracts.form import form_of, judge_form
from tests.curated_fixture import load_facts


def test_a_form_memo_reads_the_fields_the_rule_reads(monkeypatch: Any) -> None:
    """Repeat hits; the same version id with a changed judged field misses."""
    facts = load_facts()
    # A new version id keeps this probe independent of earlier tests in the same process.
    item = next(
        one
        for one in facts.values()
        if judge_form(
            title=one.title,
            deck=one.deck,
            body=one.body,
            kind=one.kind,
            platform=one.source_id,
            length=one.length,
            url=one.url,
        ).form
        == "article"
    ).model_copy(update={"version_id": "perf-form-probe-v1"})
    expected = judge_form(
        title=item.title,
        deck=item.deck,
        body=item.body,
        kind=item.kind,
        platform=item.source_id,
        length=item.length,
        url=item.url,
    ).form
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
