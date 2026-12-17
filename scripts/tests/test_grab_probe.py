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
from typing import Any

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


# --- Completeness scorecard (brief grab-completeness-2) ------------------------------------


def test_the_completeness_scorecard_states_each_source_and_the_paper() -> None:
    """Per source offered/stored/invalid/skipped/owed/deferred/next_check; paper completeness."""
    from datetime import UTC, datetime, timedelta

    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    when = now + timedelta(seconds=30)
    per_source = {
        "a": {
            "offered": 10,
            "stored_new": 8,
            "invalid": 1,
            "skipped_by_budget": 2,
            "owed": 2,
            "next_check_at": when.isoformat(),
            "status": "ok",
            "cadence_s": 3600.0,
            "last_ok_age_s": 100.0,
        },
        "b": {
            "offered": 5,
            "stored_new": 0,
            "invalid": 0,
            "skipped_by_budget": 0,
            "owed": 0,
            "next_check_at": None,
            "status": "failed",
            "cadence_s": 600.0,
            "last_ok_age_s": 2000.0,
        },
        "c": {
            "offered": 0,
            "stored_new": 0,
            "invalid": 0,
            "skipped_by_budget": 0,
            "owed": 0,
            "next_check_at": None,
            "status": "ok",
            "cadence_s": None,
            "last_ok_age_s": None,
        },
    }
    score = gp.completeness_scorecard(per_source, now=now, cancelled_sources=1)
    assert score["sources"]["a"] == {
        "offered": 10,
        "stored_new": 8,
        "invalid": 1,
        "skipped_by_budget": 2,
        "owed": 2,
        "deferred_s": 30,
        "next_check_at": when.isoformat(),
        "completeness": 0.8,
    }
    assert score["sources"]["c"]["completeness"] == 1.0
    assert score["paper"] == {
        "offered": 15,
        "stored": 8,
        "owed": 2,
        "completeness": 0.8,
        "cancelled_sources": 1,
        "sources_failed_past_2x_cadence": ["b"],
    }


def test_probe_scorecard_reads_the_persisted_deferral_from_source_state() -> None:
    """A source cut at the deadline has no IngestResult: source_state.next_fetch_at names it."""
    from datetime import UTC, datetime, timedelta

    from app.services.completeness import probe_scorecard

    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    when = now + timedelta(seconds=300)
    per_source: dict[str, dict[str, Any]] = {
        "sid": {"label": "feed:x", "status": "ok", "error_code": None, "ingest_result": {}}
    }
    debt = {
        "last_ok_of": {"sid": now - timedelta(minutes=5)},
        "moments": {},
        "pending_of": {},
        "owed_pics_of": {},
        "next_fetch_of": {"sid": when},
    }
    probe_scorecard(per_source, debt=debt, cancelled_sources=0, now=now)
    row = per_source["sid"]
    assert row["state"] == "deferred", row
    assert row["completeness"]["deferred_s"] == 300
    assert row["completeness"]["next_check_at"] == when.isoformat()


def test_probe_scorecard_prefers_the_persisted_deferral_and_falls_back_to_the_result() -> None:
    """A past persisted time is ok; without one the plugin's pending next_check_at still reads."""
    from datetime import UTC, datetime, timedelta

    from app.services.completeness import probe_scorecard

    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    per_source: dict[str, dict[str, Any]] = {
        "past": {"label": "feed:past", "status": "ok", "error_code": None, "ingest_result": {}},
        "pending": {
            "label": "feed:pending",
            "status": "ok",
            "error_code": None,
            "ingest_result": {"next_check_at": (now + timedelta(seconds=45)).isoformat()},
        },
    }
    debt = {
        "last_ok_of": {},
        "moments": {},
        "pending_of": {},
        "owed_pics_of": {},
        "next_fetch_of": {"past": now - timedelta(seconds=10)},
    }
    probe_scorecard(per_source, debt=debt, cancelled_sources=0, now=now)
    assert per_source["past"]["state"] == "ok"
    assert per_source["past"]["completeness"]["deferred_s"] == 0
    assert per_source["pending"]["state"] == "deferred"
    assert per_source["pending"]["completeness"]["deferred_s"] == 45
