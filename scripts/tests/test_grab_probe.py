"""The source-grab probe's decomposition: the numbers the grab study reads.

`scripts/probes/grab_probe.py` prints one issue's per-source stages and its network-floor vs
local vs tail split. Those numbers are the evidence a 10x claim stands on, so the arithmetic is
guarded here: concurrent requests count once inside the union, the network floor is the slowest
source's union over all its HTTP (ranged header reads included, as the review followup noted), and
the tail is the slowest source's share of the wall.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))

import grab_probe as gp  # noqa: E402  # pyrefly: ignore[missing-import]


def _event(ms: float, t: float, *, ranged: bool = False) -> dict[str, object]:
    return {"ms": ms, "t_rel_ms": t, "ranged": ranged, "host": "h.test", "status": 200, "bytes": 1}


def test_union_counts_overlapping_requests_once() -> None:
    """Two range reads in flight together take 120 ms of the source's wall, not 200."""
    events = [_event(100.0, 0.0), _event(100.0, 20.0), _event(50.0, 150.0)]
    assert gp.union_ms(events) == 170.0
    assert gp.union_ms([]) == 0.0
    assert gp.union_ms([_event(30.0, 0.0)]) == 30.0


def test_decomposition_names_the_floor_the_tail_and_our_own_header_time() -> None:
    """The network floor is the slowest source's own request time; the tail is its share."""
    per_source = {
        "slow": {
            "source_ms": 1000.0,
            "http": [_event(600.0, 0.0), _event(200.0, 610.0, ranged=True)],
        },
        "quick": {
            "source_ms": 300.0,
            "http": [_event(250.0, 0.0)],
        },
    }
    split = gp.decompose(per_source, 1000.0)
    assert split["network_floor_ms"] == 800.0
    assert split["network_floor_source"] == "slow"
    assert split["header_union_ms"] == 200.0
    assert split["header_union_on_slowest_ms"] == 200.0
    assert split["slowest_source_ms"] == 1000.0
    assert split["tail_share"] == 1.0
    assert split["local_sum_ms"] == 250.0
    assert split["per_source_ms"]["quick"] == {
        "source_ms": 300.0,
        "net_ms": 250.0,
        "local_ms": 50.0,
        "header_ms": 0.0,
    }


def test_decomposition_is_empty_without_sources() -> None:
    assert gp.decompose({}, 10.0) == {}
