"""A stored measurement from another shape is a miss, and an overlay is never another lane's.

Ruling (manager, 1 Dec 2026): a lane rewrote `corpus/measured/heavy-2026-11-14.json` with fields
an older build forbade, and every real-day reader in that build raised. Two rules follow, and
these are their falsifiers:

1. an unknown key in a stored measurement leaves the picture unmeasured, never raises;
2. an overlay's file name carries the shape it was measured under, and a writer refuses to
   replace a file it did not write.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.facts.pictures import sized
from app.curated.probes import measured, review

#: A stored measurement as a *newer* build writes it: one key this contract does not declare.
FUTURE = {
    "capacity": {"px_w": 1200, "px_h": 800, "a_field_from_tomorrow": 1},
    "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
}

#: The one a future build adds beside a value this contract does read.
FUTURE_BESIDE_KNOWN = {
    "capacity": {"px_w": 1200, "px_h": 800, "measured_by_tomorrow": "a probe"},
    "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
}


def test_an_unknown_key_in_a_stored_measurement_leaves_the_picture_unmeasured() -> None:
    """Forward compatibility: tomorrow's file must not fail today's compose."""
    picture = sized(url="https://cdn.test/a.jpg", picture_facts=FUTURE)
    assert picture is not None
    assert picture.facts.capacity.px_w is None, "a measurement from another shape is not mine"
    assert picture.facts.affordance.measured is False


def test_an_unknown_key_beside_a_known_one_is_still_a_miss() -> None:
    """Not a partial read: half a measurement from an unknown shape is a guess."""
    picture = sized(url="https://cdn.test/a.jpg", picture_facts=FUTURE_BESIDE_KNOWN)
    assert picture is not None
    assert picture.facts.capacity.px_w is None


def test_a_measurement_this_contract_states_is_read_whole() -> None:
    """Positive control: the rule must not throw away a file that fits."""
    stored = {
        "capacity": {"px_w": 1200, "px_h": 800},
        "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
    }
    picture = sized(url="https://cdn.test/a.jpg", picture_facts=stored)
    assert picture is not None
    assert (picture.facts.capacity.px_w, picture.facts.capacity.px_h) == (1200, 800)
    assert picture.facts.affordance.measured is True


def test_an_overlay_is_named_for_the_shape_it_was_measured_under(tmp_path: Path) -> None:
    written = measured.write(tmp_path, "heavy-2026-11-14.json", {"name": "heavy"})
    assert written.name == f"heavy-2026-11-14@{measured.digest()}.json"


def test_a_writer_never_replaces_another_run_s_overlay(tmp_path: Path) -> None:
    measured.write(tmp_path, "heavy-2026-11-14.json", {"name": "first"})
    with pytest.raises(FileExistsError):
        measured.write(tmp_path, "heavy-2026-11-14.json", {"name": "second"})
    again = measured.write(tmp_path, "heavy-2026-11-14.json", {"name": "third"}, replace=True)
    assert json.loads(again.read_text())["name"] == "third"


def test_a_reader_takes_its_own_shape_then_a_pre_digest_file(tmp_path: Path) -> None:
    (tmp_path / "day-1.json").write_text('{"name": "day-1", "items": []}')
    assert measured.overlay(tmp_path, "day-1.json") == tmp_path / "day-1.json"
    measured.write(tmp_path, "day-1.json", {"name": "own"})
    assert measured.overlay(tmp_path, "day-1.json") == tmp_path / measured.named("day-1.json")
    assert measured.overlay(tmp_path, "day-2.json") is None


def test_a_reader_keeps_the_picture_lane_s_newest_measurement_readable(
    tmp_path: Path,
) -> None:
    """`<day>-<content>.json` is another lane's name; it stays evidence, newest first."""
    older = tmp_path / "day-1-aaaaaaaaaaaa.json"
    newer = tmp_path / "day-1-bbbbbbbbbbbb.json"
    older.write_text("{}")
    newer.write_text("{}")
    stamp = older.stat().st_mtime
    import os

    os.utime(newer, (stamp + 10, stamp + 10))
    assert measured.overlay(tmp_path, "day-1.json") == newer
    newer.unlink()
    assert measured.overlay(tmp_path, "day-1.json") == older, "the other lane's file is still read"


def test_a_day_that_only_starts_with_this_day_s_name_is_not_its_overlay(tmp_path: Path) -> None:
    """`fullstory-2026-11-16-refetched.json` is another day: taking it would pour the wrong one."""
    (tmp_path / "day-1.json").write_text('{"name": "day-1", "items": []}')
    (tmp_path / "day-1-refetched.json").write_text('{"name": "day-1", "items": []}')
    (tmp_path / "day-1-1.json").write_text('{"name": "day-1", "items": []}')
    assert measured.overlay(tmp_path, "day-1.json") == tmp_path / "day-1.json"


def test_a_measured_day_prefers_its_own_shape_and_falls_back_to_the_capture(
    tmp_path: Path,
) -> None:
    capture = tmp_path / "real" / "day-1.json"
    capture.parent.mkdir()
    capture.write_text(json.dumps({"name": "day-1", "items": []}))
    measured_dir = tmp_path / "measured"
    measured.write(measured_dir, "day-1.json", {"name": "overlay", "items": []})
    assert review.measured_day(capture, measured_dir) == measured_dir / measured.named("day-1.json")
    # An overlay that is not a day document at all is a miss, not a crash.
    (measured_dir / measured.named("day-1.json")).write_text(json.dumps({"unrelated": True}))
    assert review.measured_day(capture, measured_dir) == capture
    (measured_dir / measured.named("day-1.json")).unlink()
    assert review.measured_day(capture, measured_dir) == capture, "no overlay, the capture itself"


def test_a_stale_overlay_is_stated_with_both_shapes(tmp_path: Path) -> None:
    """The corpus's overlaid days are named for an old digest; that miss must be loud (NR1c)."""
    (tmp_path / "day-1@00000000aaaa.json").write_text(json.dumps({"name": "day-1", "items": []}))
    reason = measured.stale(tmp_path, "day-1.json")
    assert reason is not None, "an overlay from another shape is a miss, and a miss is stated"
    assert reason["kind"] == "facts"
    assert reason["code"] == "measured.stale"
    assert reason["params"] == {
        "day": "day-1",
        "overlay_digest": "00000000aaaa",
        "code_digest": measured.digest(),
    }
    assert measured.overlay(tmp_path, "day-1.json") is None, "the reader still misses it"


def test_a_pre_digest_overlay_from_another_shape_is_stale_too(tmp_path: Path) -> None:
    """The picture lane's `-<digest>.json` name is evidence, not this build's measurement."""
    (tmp_path / "day-1-bbbbbbbbbbbb.json").write_text(json.dumps({"name": "day-1", "items": []}))
    reason = measured.stale(tmp_path, "day-1.json")
    assert reason is not None
    assert reason["params"]["overlay_digest"] == "bbbbbbbbbbbb"


def test_an_overlay_of_this_shape_is_not_stale(tmp_path: Path) -> None:
    """The positive control: the rule must not cry stale over a file this build reads."""
    measured.write(tmp_path, "day-1.json", {"name": "day-1", "items": []})
    assert measured.stale(tmp_path, "day-1.json") is None
    assert measured.stale(tmp_path, "day-2.json") is None, "no overlay at all is not stale"


def test_the_station_states_the_stale_day_in_its_index(tmp_path: Path) -> None:
    """The census carries the reason where the owner reads it, not only in a log."""
    (tmp_path / "day-1@00000000aaaa.json").write_text(json.dumps({"name": "day-1", "items": []}))
    state = review.measured_state(tmp_path / "day-1.json", tmp_path)
    assert state is not None and state["code"] == "measured.stale"
    index = review.index_of(
        {
            "day-1": {
                "edition_id": "day-1",
                "label": "News",
                "date": "2026-12-01",
                "kind": "real",
                "frames": [],
                "badness": None,
                "measured": state,
                "findings": [],
                "critic": {"status": "ok"},
            }
        }
    )
    assert index["measured_stale"] == [state]
    assert index["editions"][0]["measured"] == state


def test_the_measure_tool_writes_the_shape_named_overlay(tmp_path: Path) -> None:
    """One writer, one name: the tool and the reader agree through `measured.py`."""
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "scripts" / "corpus_measure.py"
    spec = importlib.util.spec_from_file_location("corpus_measure", path)
    assert spec is not None and spec.loader is not None
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    written = tool.out_path(tmp_path, "heavy-2026-11-14.json")
    assert written.name.split("@")[0] == "heavy-2026-11-14"
    assert written.name.endswith(".json")
