"""Source-name resolution for edition items (ADR-0010).

`source_name` maps the `matched_feed` reason's alias to the source's
display name from the frozen source snapshot. `source_id_of` maps the
same alias to the snapshot's stable id (slice D/G2) — identity never
comes from matching names.
"""

from __future__ import annotations

from app.services.edition_source_facts import source_id_of, source_name

REASONS: list[dict[str, object]] = [
    {
        "kind": "include",
        "code": "matched_feed",
        "params": {"alias": "alpha"},
    }
]


def test_name_from_frozen_source() -> None:
    frozen: dict[str, object] = {"alpha": {"name": "Interconnects", "plugin": "rss"}}
    assert source_name(REASONS, frozen) == "Interconnects"


def test_falls_back_to_alias_without_a_name() -> None:
    frozen: dict[str, object] = {"alpha": {"plugin": "rss"}}
    assert source_name(REASONS, frozen) == "alpha"


def test_falls_back_to_alias_not_in_snapshot() -> None:
    assert source_name(REASONS, {}) == "alpha"


def test_no_matched_feed_reason() -> None:
    reasons: list[dict[str, object]] = [{"kind": "include", "code": "rank_top", "params": {}}]
    assert source_name(reasons, {"alpha": {"name": "X"}}) is None


def test_malformed_params_are_none() -> None:
    reasons: list[dict[str, object]] = [
        {"kind": "include", "code": "matched_feed", "params": "nope"}
    ]
    assert source_name(reasons, {"alpha": {"name": "X"}}) is None


def test_id_from_frozen_source() -> None:
    frozen: dict[str, object] = {"alpha": {"name": "Interconnects", "source_id": "src-1"}}
    assert source_id_of(REASONS, frozen) == "src-1"


def test_reused_alias_keeps_each_printings_own_id() -> None:
    """Two outlets that held alias 'alpha' in different eras keep their
    own frozen ids — the alias is a label, never identity."""
    old: dict[str, object] = {"alpha": {"name": "Old Gazette", "source_id": "src-old"}}
    new: dict[str, object] = {"alpha": {"name": "New Gazette", "source_id": "src-new"}}
    assert source_id_of(REASONS, old) == "src-old"
    assert source_id_of(REASONS, new) == "src-new"


def test_id_absent_without_snapshot_or_reason() -> None:
    assert source_id_of(REASONS, {"alpha": {"name": "X"}}) is None
    assert source_id_of([], {"alpha": {"source_id": "src-1"}}) is None
