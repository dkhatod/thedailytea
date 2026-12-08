"""Retention cannot delete another live worker's data."""

import fcntl
import os
import time

from app.telemetry_retention import prune_inactive


def test_prunes_old_inactive_database_but_not_live_database(tmp_path):
    old = tmp_path / "a000000000000001.duckdb"
    live = tmp_path / "a000000000000002.duckdb"
    old.write_bytes(b"old")
    live.write_bytes(b"live")
    stale = time.time() - 100
    os.utime(old, (stale, stale))
    os.utime(live, (stale, stale))
    lease = (tmp_path / "a000000000000002.lease").open("a+b")
    fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        prune_inactive(tmp_path, older_than=time.time() - 10)
        assert not old.exists()
        assert live.read_bytes() == b"live"
    finally:
        lease.close()


def test_capacity_prunes_oldest_inactive_first(tmp_path):
    first = tmp_path / "a000000000000001.duckdb"
    second = tmp_path / "a000000000000002.duckdb"
    first.write_bytes(b"x" * 10)
    second.write_bytes(b"y" * 10)
    os.utime(first, (1, 1))
    os.utime(second, (2, 2))
    prune_inactive(tmp_path, older_than=0, max_bytes=10)
    assert not first.exists()
    assert second.exists()


def test_prune_ignores_unrecognized_files(tmp_path):
    foreign = tmp_path / "important.duckdb"
    foreign.write_bytes(b"keep")
    prune_inactive(tmp_path, older_than=time.time() + 10)
    assert foreign.read_bytes() == b"keep"
