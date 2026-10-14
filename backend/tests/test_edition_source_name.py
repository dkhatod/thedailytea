"""Source-name resolution for edition items (ADR-0010).

`_source_name` maps the `matched_feed` reason's alias to the source's
display name from the frozen source snapshot.
"""

from __future__ import annotations

from app.api.v1.editions import _source_name

REASONS: list[dict[str, object]] = [
    {
        "kind": "include",
        "code": "matched_feed",
        "params": {"alias": "alpha"},
    }
]


def test_name_from_frozen_source() -> None:
    frozen: dict[str, object] = {"alpha": {"name": "Interconnects", "plugin": "rss"}}
    assert _source_name(REASONS, frozen) == "Interconnects"


def test_falls_back_to_alias_without_a_name() -> None:
    frozen: dict[str, object] = {"alpha": {"plugin": "rss"}}
    assert _source_name(REASONS, frozen) == "alpha"


def test_falls_back_to_alias_not_in_snapshot() -> None:
    assert _source_name(REASONS, {}) == "alpha"


def test_no_matched_feed_reason() -> None:
    reasons: list[dict[str, object]] = [
        {"kind": "include", "code": "rank_top", "params": {}}
    ]
    assert _source_name(reasons, {"alpha": {"name": "X"}}) is None


def test_malformed_params_are_none() -> None:
    reasons: list[dict[str, object]] = [
        {"kind": "include", "code": "matched_feed", "params": "nope"}
    ]
    assert _source_name(reasons, {"alpha": {"name": "X"}}) is None
