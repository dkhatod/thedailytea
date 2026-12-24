"""The read-only decision ledger: stored reasons and frozen metadata in a reader's words."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.curated.contracts.reason_text import ReasonText
from app.curated.styles import load_style
from app.repositories.edition_sources import Source
from app.services.decision_ledger import READER_CONTROLS, build_ledger, style_for_frozen
from app.services.edition_counts import frozen_sources

STYLE = load_style()
FROZEN_LAYOUT: dict[str, object] = {
    "engine": "curated",
    "style": {"name": STYLE.name, "version": STYLE.version},
    "frames": [],
}


def item(reasons: list[object], *, section: str = "read", position: int = 0) -> dict[str, object]:
    return {
        "item_id": "item-1",
        "item_version_id": "version-1",
        "section_key": section,
        "position": position,
        "title": "Harbour note",
        "url": "https://example.test/harbour",
        "reasons": reasons,
    }


def reason(
    code: str, params: dict[str, object] | None = None, kind: str = "editor"
) -> dict[str, object]:
    return {"kind": kind, "code": code, "params": params or {}}


def gap_codes(gaps: list[Any]) -> list[str]:
    return [gap.code for gap in gaps]


def test_stored_reasons_resolve_through_style_words_with_their_control_owner() -> None:
    ledger = build_ledger(
        [
            item(
                [
                    reason("favourite", {"who": "Mara Okonkwo"}, kind="signal"),
                    reason("freshness", {"when": "today"}),
                    reason(
                        "page.part",
                        {"desk": "Read", "part": "article", "frame": "a4", "item": "item-1"},
                    ),
                ]
            )
        ],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={},
        style=STYLE,
    )
    resolved = ledger.items[0].reasons
    assert [one.sentence for one in resolved] == [
        "You marked Mara Okonkwo as a favourite.",
        "Published today.",
        "Section Read prints style part article on page frame a4 for item item-1.",
    ]
    assert [one.control for one in resolved] == [
        "Favourites",
        "Lean",
        "The section row's page_parts.",
    ]
    assert [one.control_owner for one in resolved] == ["reader", "reader", "author"]
    assert all(one.gaps == [] for one in resolved)
    controls = {one.control: one for one in ledger.rules.controls}
    assert controls["Favourites"].owner == "reader"
    assert controls["Favourites"].codes == ["favourite"]
    assert controls["The section row's page_parts."].owner == "author"
    options = {one.option_id: one for one in ledger.rules.options}
    assert set(options) == {option.option_id for option in STYLE.options}
    assert options["look"].sentence == STYLE.options[0].sentence


def test_missing_params_are_a_typed_gap_never_a_literal_placeholder() -> None:
    ledger = build_ledger(
        [item([reason("freshness", {}), reason("cut.lead_reassigned", {"from": "A"})])],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={},
        style=STYLE,
    )
    resolved = ledger.items[0].reasons
    assert [one.sentence for one in resolved] == [None, None]
    assert gap_codes(resolved[0].gaps) == ["missing_params"]
    assert resolved[0].gaps[0].scope == "reason"
    assert resolved[0].gaps[0].params == {"code": "freshness", "missing": ["when"]}
    assert resolved[1].gaps[0].params == {"code": "cut.lead_reassigned", "missing": ["to"]}
    assert resolved[0].control == "Lean"
    assert resolved[0].control_owner == "reader"
    serialized = ledger.model_dump_json()
    assert "{when}" not in serialized
    assert "{to}" not in serialized


def test_unclassified_malformed_and_empty_reasons_are_kept_as_gaps() -> None:
    ledger = build_ledger(
        [
            item(
                [
                    reason("printed", {"section": "read"}),
                    "not an object",
                    {"kind": "editor", "params": {}},
                    {"kind": "editor", "code": "favourite", "params": "nope"},
                ]
            ),
            item([], position=1),
        ],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={},
        style=STYLE,
    )
    first, empty = ledger.items
    assert len(first.reasons) == 4
    assert first.reasons[0].code == "printed"
    assert first.reasons[0].params == {"section": "read"}
    assert first.reasons[0].sentence is None
    assert gap_codes(first.reasons[0].gaps) == ["no_style_words"]
    assert first.reasons[0].gaps[0].params == {"code": "printed"}
    assert first.reasons[0].control is None
    assert first.reasons[0].control_owner == "unstated"
    assert first.reasons[1].kind is None
    assert first.reasons[1].code is None
    assert first.reasons[1].params == {}
    assert gap_codes(first.reasons[1].gaps) == ["malformed_reason"]
    assert first.reasons[1].gaps[0].params == {"field": "not_object"}
    assert first.reasons[2].code is None
    assert "malformed_reason" in gap_codes(first.reasons[2].gaps)
    assert first.reasons[3].params == {}
    assert "malformed_reason" in gap_codes(first.reasons[3].gaps)
    assert empty.reasons == []
    assert gap_codes(empty.gaps) == ["no_reasons"]
    malformed = build_ledger(
        [{**item([]), "reasons": {"kind": "editor", "code": "favourite"}}],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={},
        style=STYLE,
    )
    assert "malformed_reasons" in gap_codes(malformed.items[0].gaps)
    empty_edition = build_ledger([], frozen_layout=FROZEN_LAYOUT, frozen_sources={}, style=STYLE)
    assert gap_codes(empty_edition.gaps) == ["no_items"]


def test_every_style_reason_word_resolves_and_has_a_known_control_owner() -> None:
    import re

    entries: list[object] = []
    for code, words in STYLE.reason_text.items():
        names = sorted(set(re.findall(r"\{([A-Za-z0-9_.]+)\}", words.says)))
        entries.append(reason(code, dict.fromkeys(names, "value")))
    ledger = build_ledger(
        [item(entries)], frozen_layout=FROZEN_LAYOUT, frozen_sources={}, style=STYLE
    )
    assert len(ledger.items[0].reasons) == len(STYLE.reason_text)
    assert all(one.sentence is not None for one in ledger.items[0].reasons)
    assert all("{" not in (one.sentence or "") for one in ledger.items[0].reasons)
    assert all(one.gaps == [] for one in ledger.items[0].reasons)
    for one in ledger.items[0].reasons:
        assert one.control is not None
        expected = "reader" if one.control in READER_CONTROLS else "author"
        assert one.control_owner == expected
    assert {"Time", "Lean", "Articles", "Favourites"} <= set(READER_CONTROLS)
    assert "Design" not in READER_CONTROLS
    assert "Layout" not in READER_CONTROLS


def test_source_facts_separate_reader_publisher_and_tea_without_leaking_snapshot_extras() -> None:
    snapshot = {
        "alpha": {
            "source_id": "src-1",
            "name": "Reader Label",
            "stated_name": "Publisher Label",
            "state": "failed",
            "reason": {"kind": "fetch", "code": "timeout", "params": {}},
            "fresh": False,
            "pending": 0,
            "owed_pictures": 2,
            "paywall": {"paid": 1, "unverified": 0},
            "next_check_at": "2026-12-24T12:00:00+00:00",
            "tags": ["private-tag"],
            "config": {"secret": "nope"},
        },
        "other": {"name": "Other Outlet", "tags": ["other-private"]},
    }
    ledger = build_ledger(
        [item([reason("matched_feed", {"alias": "alpha"}, kind="include")])],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources=snapshot,
        style=STYLE,
    )
    entry = ledger.items[0]
    assert entry.source is not None
    assert entry.source.alias == "alpha"
    assert entry.source.label == "Reader Label"
    assert entry.source.source_id == "src-1"
    facts = {(fact.owner, fact.field): fact for fact in entry.source.facts}
    assert facts[("reader", "label")].value == "Reader Label"
    assert facts[("reader", "label")].verified is False
    assert facts[("publisher", "stated_name")].value == "Publisher Label"
    assert facts[("publisher", "stated_name")].verified is False
    assert facts[("tea", "state")].value == "failed"
    assert facts[("tea", "state")].verified is True
    assert facts[("tea", "reason")].value == {"kind": "fetch", "code": "timeout", "params": {}}
    assert facts[("tea", "fresh")].value is False
    assert facts[("tea", "owed_pictures")].value == 2
    assert {
        "owner": "tea",
        "field": "paywall",
        "value": {"paid": 1, "unverified": 0},
        "verified": True,
    } in [fact.model_dump() for fact in entry.source.facts]
    assert "source_check_failed" in gap_codes(entry.gaps)
    failed = next(gap for gap in entry.gaps if gap.code == "source_check_failed")
    assert failed.params == {"kind": "fetch", "code": "timeout"}
    assert "source_not_fresh" in gap_codes(entry.gaps)
    serialized = ledger.model_dump_json()
    assert "private-tag" not in serialized
    assert "other-private" not in serialized
    assert "Other Outlet" not in serialized
    assert "nope" not in serialized
    assert all("Publisher Label" not in (one.sentence or "") for one in entry.reasons)


def test_source_uncertainty_is_explicit_for_every_missing_part() -> None:
    no_reason = build_ledger(
        [item([reason("freshness", {"when": "today"})])],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={"alpha": {"name": "Reader Label"}},
        style=STYLE,
    )
    assert no_reason.items[0].source is None
    assert "source_unstated" in gap_codes(no_reason.items[0].gaps)

    no_alias = build_ledger(
        [item([reason("matched_feed", {}, kind="include")])],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={"alpha": {"name": "Reader Label"}},
        style=STYLE,
    )
    assert no_alias.items[0].source is None
    assert "source_alias_unstated" in gap_codes(no_alias.items[0].gaps)

    missing_alias = build_ledger(
        [item([reason("matched_feed", {"alias": "beta"}, kind="include")])],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={"alpha": {"name": "Reader Label"}},
        style=STYLE,
    )
    assert missing_alias.items[0].source is None
    assert "source_not_in_snapshot" in gap_codes(missing_alias.items[0].gaps)

    bare = build_ledger(
        [item([reason("matched_feed", {"alias": "alpha"}, kind="include")])],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={"alpha": {"name": "Reader Label"}},
        style=STYLE,
    )
    assert bare.items[0].source is not None
    assert "publisher_label_unrecorded" in gap_codes(bare.items[0].gaps)
    assert "source_state_unstated" in gap_codes(bare.items[0].gaps)
    assert "source_freshness_unstated" in gap_codes(bare.items[0].gaps)
    freshness = next(gap for gap in bare.items[0].gaps if gap.code == "source_freshness_unstated")
    assert freshness.scope == "source"
    assert freshness.params == {}
    assert [fact.field for fact in bare.items[0].source.facts] == ["label"]


def test_style_version_mismatch_and_pack_mismatch_are_stated_not_hidden() -> None:
    matching = build_ledger(
        [item([reason("favourite", {"who": "Mara"})])],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources={},
        style=STYLE,
    )
    assert matching.style.words_basis == "frozen_style"
    assert matching.gaps == []
    assert matching.style.name == STYLE.name
    assert matching.style.version == STYLE.version
    assert matching.style.engine == "curated"

    other = build_ledger(
        [item([reason("favourite", {"who": "Mara"})])],
        frozen_layout={"engine": "curated", "style": {"name": STYLE.name, "version": "1"}},
        frozen_sources={},
        style=STYLE,
    )
    assert other.style.words_basis == "other_style_words"
    assert other.items[0].reasons[0].sentence == "You marked Mara as a favourite."
    mismatch = next(gap for gap in other.gaps if gap.code == "style_words_other")
    assert mismatch.scope == "style"
    assert mismatch.params == {
        "frozen_name": STYLE.name,
        "frozen_version": "1",
        "current_name": STYLE.name,
        "current_version": STYLE.version,
    }

    packed = build_ledger(
        [item([reason("favourite", {"who": "Mara"})])],
        frozen_layout={
            "engine": "curated",
            "style": {
                "name": STYLE.name,
                "version": STYLE.version,
                "pack": {"id": "essays", "version": "1", "digest": "sha256:abc"},
            },
        },
        frozen_sources={},
        style=STYLE,
    )
    assert packed.style.words_basis == "other_style_words"
    assert "style_pack_mismatch" in gap_codes(packed.gaps)

    unstated = build_ledger(
        [item([reason("favourite", {"who": "Mara"})])],
        frozen_layout={},
        frozen_sources={},
        style=None,
    )
    assert unstated.style.words_basis == "unstated"
    assert "style_unstated" in gap_codes(unstated.gaps)
    assert unstated.items[0].reasons[0].sentence is None
    assert gap_codes(unstated.items[0].reasons[0].gaps) == ["no_style_words"]

    unknown = build_ledger(
        [item([reason("favourite", {"who": "Mara"})])],
        frozen_layout={"engine": "curated", "style": {"name": "missing", "version": "1"}},
        frozen_sources={},
        style=None,
    )
    assert unknown.style.words_basis == "unstated"
    assert "style_words_unavailable" in gap_codes(unknown.gaps)
    assert style_for_frozen({"style": {"name": "missing", "version": "1"}}) is None
    assert style_for_frozen(FROZEN_LAYOUT) is not None


def test_data_only_word_change_changes_the_sentence_and_output_is_deterministic() -> None:
    reasons = [
        item(
            [
                reason("favourite", {"who": "Mara"}),
                reason("page.part", {"desk": "R", "part": "p", "frame": "a4", "item": "i1"}),
            ]
        )
    ]
    before = build_ledger(reasons, frozen_layout=FROZEN_LAYOUT, frozen_sources={}, style=STYLE)
    rewritten = STYLE.model_copy(
        update={
            "reason_text": {
                **STYLE.reason_text,
                "favourite": ReasonText(says="You starred {who}.", control="Favourites"),
            }
        }
    )
    after = build_ledger(reasons, frozen_layout=FROZEN_LAYOUT, frozen_sources={}, style=rewritten)
    assert before.items[0].reasons[0].sentence == "You marked Mara as a favourite."
    assert after.items[0].reasons[0].sentence == "You starred Mara."
    assert after.items[0].reasons[0].control == "Favourites"
    again = build_ledger(reasons, frozen_layout=FROZEN_LAYOUT, frozen_sources={}, style=STYLE)
    assert before.model_dump_json() == again.model_dump_json()
    assert set(before.model_dump()) == {"style", "rules", "items", "gaps"}
    assert set(before.items[0].model_dump()) == {
        "item_id",
        "item_version_id",
        "section_key",
        "position",
        "title",
        "url",
        "source",
        "reasons",
        "gaps",
    }
    forbidden = {"reads", "clicks", "views", "streak", "score", "unread", "attention", "count"}
    assert not forbidden & set(before.model_dump())
    assert not forbidden & set(before.items[0].model_dump())


def test_source_alias_falls_back_to_the_stable_source_id_in_the_snapshot() -> None:
    snapshot = {
        "alpha": {
            "source_id": "src-1",
            "name": "Reader Label",
            "state": "ok",
            "fresh": True,
        }
    }
    row = item([reason("printed", {"section": "read"})])
    row["item_source_id"] = "src-1"
    ledger = build_ledger([row], frozen_layout=FROZEN_LAYOUT, frozen_sources=snapshot, style=STYLE)
    assert ledger.items[0].source is not None
    assert ledger.items[0].source.alias == "alpha"
    assert ledger.items[0].source.label == "Reader Label"
    assert ledger.items[0].source.source_id == "src-1"
    assert "source_unstated" not in gap_codes(ledger.items[0].gaps)

    unknown = item([reason("printed", {"section": "read"})])
    unknown["item_source_id"] = "src-other"
    missing = build_ledger(
        [unknown], frozen_layout=FROZEN_LAYOUT, frozen_sources=snapshot, style=STYLE
    )
    assert missing.items[0].source is None
    gap = next(one for one in missing.items[0].gaps if one.code == "source_not_in_snapshot")
    assert gap.params == {"source_id": "src-other"}

    shared = {
        "alpha": {"source_id": "src-1", "name": "A", "state": "ok", "fresh": True},
        "beta": {"source_id": "src-1", "name": "B", "state": "ok", "fresh": True},
    }
    ambiguous = build_ledger([row], frozen_layout=FROZEN_LAYOUT, frozen_sources=shared, style=STYLE)
    assert ambiguous.items[0].source is None
    assert "source_alias_ambiguous" in gap_codes(ambiguous.items[0].gaps)


def test_frozen_sources_snapshot_records_publisher_label_and_failed_run() -> None:
    now = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
    failed = Source(
        source_id=uuid.uuid4(),
        name="Reader Label",
        alias="alpha",
        priority=2,
        tags=("tag",),
        stated_name="Publisher Label",
        last_status="failed",
        last_error="timeout",
    )
    snapshot = frozen_sources([failed], [], {}, now)
    assert snapshot["alpha"]["stated_name"] == "Publisher Label"
    assert snapshot["alpha"]["name"] == "Reader Label"
    assert snapshot["alpha"]["state"] == "failed"
    assert snapshot["alpha"]["reason"] == {"kind": "fetch", "code": "timeout"}
    plain = Source(
        source_id=uuid.uuid4(),
        name="Plain",
        alias="beta",
        priority=1,
        tags=(),
    )
    plain_snapshot = frozen_sources([plain], [], {}, now)
    assert "stated_name" not in plain_snapshot["beta"]
    assert plain_snapshot["beta"]["state"] == "ok"
    ledger = build_ledger(
        [item([reason("matched_feed", {"alias": "alpha"}, kind="include")])],
        frozen_layout=FROZEN_LAYOUT,
        frozen_sources=snapshot,
        style=STYLE,
    )
    assert ledger.items[0].source is not None
    assert {(fact.owner, fact.field): fact.value for fact in ledger.items[0].source.facts}[
        ("publisher", "stated_name")
    ] == "Publisher Label"
