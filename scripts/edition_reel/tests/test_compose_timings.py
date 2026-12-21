"""Strictness of the bundle cache's input key: one entry can answer one policy only."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_helpers as h  # pyrefly: ignore[missing-import]


@pytest.mark.parametrize("variant", ["", "rest_sheet"])
def test_a_lenient_finding_never_answers_a_strict_cache_read(tmp_path, monkeypatch, variant):
    h.need_corpus()
    style = h.refused_style()
    monkeypatch.setattr(h.compose_days, "load_style", lambda: style)
    calls = []
    original = h.compose_days.compose_one

    def spy(*args, **kwargs):
        calls.append(bool(kwargs.get("strict", True)))
        return original(*args, **kwargs)

    monkeypatch.setattr(h.compose_days, "compose_one", spy)
    options = h.cache_options(tmp_path, variant=variant)
    lenient = h.cached_compose(h.DAY, strict=False, **options)
    assert lenient["cache_hit"] is False
    assert h.UNKNOWN_RULE_TONE in h.codes(lenient["bundle"])
    hit = h.cached_compose(h.DAY, strict=False, **options)
    assert hit["cache_hit"] is True
    before = sorted(entry.name for entry in options["cache_dir"].iterdir())
    with pytest.raises(h.FlowError):
        h.cached_compose(h.DAY, strict=True, **options)
    assert calls == [False, True]
    assert sorted(entry.name for entry in options["cache_dir"].iterdir()) == before


def test_strict_success_does_not_mask_a_lenient_finding(tmp_path, monkeypatch):
    h.need_corpus()
    refused = h.refused_style()
    house = h.load_style()
    options = h.cache_options(tmp_path)
    monkeypatch.setattr(h.compose_days, "load_style", lambda: refused)
    lenient = h.cached_compose(h.DAY, strict=False, **options)
    assert h.UNKNOWN_RULE_TONE in h.codes(lenient["bundle"])
    monkeypatch.setattr(h.compose_days, "load_style", lambda: house)
    strict = h.cached_compose(h.DAY, strict=True, **options)
    assert strict["cache_hit"] is False
    assert h.UNKNOWN_RULE_TONE not in h.codes(strict["bundle"])
    assert strict["input_key"] != lenient["input_key"]
    monkeypatch.setattr(h.compose_days, "load_style", lambda: refused)
    again = h.cached_compose(h.DAY, strict=False, **options)
    assert again["cache_hit"] is True
    assert h.UNKNOWN_RULE_TONE in h.codes(again["bundle"])
