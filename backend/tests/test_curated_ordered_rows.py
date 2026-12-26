"""The minimum honest ordered material: stated rows through facts and the rows part.

The material is the public iTunes listening fixture (MU0/D210): real releases with
ordered track rows and real timed programme rows (podcast episodes), each stating only
a title and, when the source states one, a duration.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.core.ingest_versions import STABLE_FIELDS, content_hash
from app.curated.contracts.block_language import Block
from app.curated.contracts.minutes import clock_text
from app.curated.contracts.ordered_rows import OrderedRow
from app.curated.contracts.rules import fact_slots
from app.curated.facts import StoredVersion, build_facts
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.measure.block_layout import render
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut

FIXTURE = (
    Path(__file__).parent / "fixtures" / "sources" / "itunes-listening" / "recorded-2026-12-02.json"
)


def _material() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _release(title: str = "Wuthering Heights") -> dict[str, Any]:
    return next(one for one in _material()["releases"] if one["title"] == title)


def _version(
    payload: dict[str, Any],
    *,
    item_type: str = "album",
    title: str = "Wuthering Heights",
) -> StoredVersion:
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id="public_lookup",
        type=item_type,
        payload=payload,
        title=title,
        url="https://example.test/release",
        outlet="Public Lookup",
    )


@cache
def _style() -> Any:
    return load_style()


@cache
def _cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in _style().fonts.values()}


def _with_block(name: str, nodes: list[dict[str, object]], needs: list[str]) -> Any:
    house = _style()
    blocks = dict(house.blocks)
    blocks[name] = Block.model_validate({"needs": needs, "primitives": nodes})
    return house.model_copy(update={"blocks": blocks})


def _rows_part(
    style: Any, rows: tuple[OrderedRow, ...], width_px: int, block: str = "ordered-rows"
) -> Any:
    parts = render(style, block, BlockContext(rows=rows), width_px, _cuts())
    return next((part for part in parts if part.type == "rows"), None)


def test_a_real_release_states_its_ordered_rows_with_stated_durations() -> None:
    release = _release()
    facts = build_facts(_version({"rows": release["tracks"]}))
    assert facts.kind == "album"
    assert [one.title for one in facts.rows] == [one["title"] for one in release["tracks"]]
    assert [one.duration_s for one in facts.rows] == [
        round(one["ms"] / 1000) for one in release["tracks"]
    ]
    assert facts.rows[0].model_dump() == {
        "title": release["tracks"][0]["title"],
        "duration_s": round(release["tracks"][0]["ms"] / 1000),
    }


def test_source_order_is_preserved_rather_than_sorted_by_title_or_duration() -> None:
    tracks = list(reversed(_release()["tracks"]))
    facts = build_facts(_version({"rows": tracks}))
    assert [one.title for one in facts.rows] == [one["title"] for one in tracks]
    assert facts.rows[0].title == tracks[0]["title"]


def test_missing_duration_stays_absent_and_never_prints_a_zero() -> None:
    rows = [
        {"title": "Stated", "ms": 185000},
        {"title": "Unstated"},
        {"title": "Zero", "ms": 0},
        {"title": "Negative", "ms": -1000},
        {"title": "   ", "ms": 1000},
    ]
    facts = build_facts(_version({"rows": rows}, item_type="article", title="A listing"))
    assert [(one.title, one.duration_s) for one in facts.rows] == [
        ("Stated", 185),
        ("Unstated", None),
        ("Zero", None),
        ("Negative", None),
    ]
    style = _with_block(
        "ordered-rows",
        [{"type": "rows", "style": "row", "gap_px": 12}],
        ["rows"],
    )
    part = _rows_part(style, facts.rows, 320)
    assert part is not None
    assert [line.tail for line in part.lines] == ["3:05", None, None, None]
    assert all("0:00" not in (line.tail or "") for line in part.lines)


def test_a_source_without_rows_keeps_them_absent_and_prints_no_rows_part() -> None:
    facts = build_facts(_version({"rows": []}, item_type="article", title="A listing"))
    assert facts.rows == ()
    style = _with_block(
        "ordered-rows",
        [{"type": "rows", "style": "row", "gap_px": 12}],
        ["rows"],
    )
    assert _rows_part(style, facts.rows, 320) is None


def test_an_album_with_no_stated_rows_is_refused() -> None:
    with pytest.raises(ValidationError):
        build_facts(_version({"rows": []}, item_type="album"))


def test_a_long_title_wraps_within_its_row_and_does_not_corrupt_following_rows() -> None:
    release = _release("GNX")
    tracks = release["tracks"][7:10]
    facts = build_facts(_version({"rows": tracks}, title="GNX"))
    style = _with_block(
        "ordered-rows",
        [
            {"type": "rows", "style": "row", "gap_px": 12},
            {"type": "text", "style": "body", "text": "AFTER"},
        ],
        ["rows"],
    )
    width_px = 210
    parts = render(style, "ordered-rows", BlockContext(rows=facts.rows), width_px, _cuts())
    rows_part = next(part for part in parts if part.type == "rows")
    after = next(part for part in parts if part.type == "text")
    assert len(tracks[0]["title"]) >= 60
    groups: list[list[Any]] = []
    current: list[Any] = []
    for line in rows_part.lines:
        current.append(line)
        if line.tail is not None:
            groups.append(current)
            current = []
    assert current == []
    assert [" ".join(line.text for line in group) for group in groups] == [
        one["title"] for one in tracks
    ]
    assert len(groups[0]) > 1
    assert all(len(group) >= 1 for group in groups)
    gap = 12
    for line in rows_part.lines:
        tail_w = line.tail_w_px if line.tail else 0
        assert line.width_px + tail_w + (gap if line.tail else 0) <= width_px
    assert all(line.tail is None for line in groups[0][:-1])
    assert rows_part.height_px == len(rows_part.lines) * int(float(rows_part.line_px))
    assert after.y_px >= rows_part.y_px + rows_part.height_px


def test_an_unrelated_timed_programme_uses_the_same_row_procedure_with_data_alone() -> None:
    episodes = _material()["episodes"][:4]
    rows = [dict(one) for one in episodes]
    del rows[1]["ms"]
    facts = build_facts(_version({"rows": rows}, item_type="podcast", title="The Programme"))
    assert facts.kind == "podcast"
    assert [one.title for one in facts.rows] == [one["title"] for one in rows]
    assert facts.rows[1].duration_s is None
    assert facts.rows[0].duration_s == round(rows[0]["ms"] / 1000)
    style = _with_block(
        "programme-rows",
        [{"type": "rows", "style": "row", "gap_px": 12}],
        ["rows"],
    )
    part = _rows_part(style, facts.rows, 900, "programme-rows")
    assert part is not None
    assert [line.text for line in part.lines] == [one.title for one in facts.rows]
    assert [line.tail for line in part.lines] == [
        clock_text(round(one["ms"] / 1000)) if "ms" in one else None for one in rows
    ]
    assert part.lines[1].tail is None


def test_the_rows_slot_is_the_ordered_rows_fact_and_tracks_is_gone() -> None:
    facts = build_facts(_version({"rows": [{"title": "One", "ms": 1000}]}))
    assert "rows" in fact_slots(facts)
    assert "tracks" not in fact_slots(facts)
    assert not hasattr(facts, "tracks")
    style = _style()
    assert all("tracks" not in block.needs for block in style.blocks.values())
    assert OrderedRow(title="One").duration_s is None


def test_every_source_adapter_receives_the_stated_rows() -> None:
    version = StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id="all_events",
        type="event",
        payload={"title": "A talk", "rows": [{"title": "One", "ms": 1000}]},
        title="A talk",
        url="https://example.test/event",
        outlet="Public Lookup",
    )
    facts = build_facts(version)
    assert [(one.title, one.duration_s) for one in facts.rows] == [("One", 1)]


def test_ordered_rows_are_content_that_versions() -> None:
    assert "rows" in STABLE_FIELDS
    assert content_hash({"title": "T", "rows": [{"title": "A", "ms": 1000}]}) != content_hash(
        {"title": "T", "rows": [{"title": "A", "ms": 2000}]}
    )
