"""The reel's stage timings ride beside the bundle, never inside it.

`bundle_sha256` is the reel's change identity: a timing written into the bundle would make every
run look changed, and a lane that needs to know where a compose spent its seconds would pay a full
recompose to find out. So the timings are a sibling file, and the bundle's bytes do not depend on
how long they took.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from compose_days import write_bundle  # noqa: E402


def _result(timings: dict[str, float]) -> dict[str, Any]:
    """The shape `compose_one` hands to `write_bundle`: one day, one frame, its stages."""
    bundle = {
        "schema_version": "review/1",
        "frames": [
            {
                "frame": {"frame_id": "a4"},
                "plan": {"pages": [{"n": 1, "primitives": []}]},
                "refusal": None,
            }
        ],
    }
    return {"day": "day-1", "bundle": bundle, "timings": timings}


def test_the_timings_are_written_beside_the_bundle(tmp_path: Path) -> None:
    """A compose that states its stages leaves them where the next lane can read them."""
    timings = {"edit": 12.5, "compose_a4": 1.5, "critic_and_bundle": 0.2, "total": 14.2}
    written = write_bundle(tmp_path, _result(timings))
    assert json.loads((tmp_path / "day-1-timings.json").read_text()) == timings
    # The bundle itself is unchanged: no timing may reach the payload its sha is taken from.
    assert "timings" not in json.loads((tmp_path / "day-1.json").read_text())
    assert written["bundle_sha256"]


def test_the_bundle_identity_ignores_the_timings(tmp_path: Path) -> None:
    """Two runs of the same paper that took different times are the same revision."""
    slow = write_bundle(tmp_path / "slow", _result({"compose_a4": 9.5}))
    quick = write_bundle(tmp_path / "quick", _result({"compose_a4": 0.4}))
    assert slow == quick


def test_an_empty_timings_table_writes_no_file(tmp_path: Path) -> None:
    """The station's own composer states no stages; it must not leave an empty promise behind."""
    write_bundle(tmp_path, {**_result({}), "timings": {}})
    assert not (tmp_path / "day-1-timings.json").exists()
    assert (tmp_path / "day-1.json").is_file()
