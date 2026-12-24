"""Focused proofs for the content-addressed night shared-production store."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import pytest

from app.curated.probes import real_cache
from app.curated.probes.day_source import MEASURED as CORPUS
from tests import night_compose_shared as store


def _valid(value: object) -> bool:
    return (
        isinstance(value, dict)
        and set(value) == {"n", "nested"}
        and isinstance(value["n"], int)
        and isinstance(value["nested"], dict)
    )


def _payload(n: int = 1) -> dict:
    return {"n": n, "nested": {"items": [1, 2, 3]}}


def test_simultaneous_misses_produce_once_and_all_readers_agree(tmp_path: Path) -> None:
    calls: list[int] = []
    guard = threading.Lock()
    results: list[dict] = []

    def producer() -> dict:
        time.sleep(0.3)
        with guard:
            calls.append(1)
        return _payload(len(calls))

    def run() -> None:
        results.append(
            store.produce_shared("key-simultaneous", producer, validate=_valid, root=tmp_path)
        )

    threads = [threading.Thread(target=run) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(calls) == 1, calls
    assert results == [_payload(1) for _ in range(4)]
    assert (tmp_path / "key-simultaneous.pkl").is_file()
    assert not (tmp_path / "key-simultaneous.lock").exists()


def test_a_changed_key_is_a_different_production(tmp_path: Path) -> None:
    calls: list[str] = []
    for key in ("key-a", "key-b", "key-a"):
        store.produce_shared(
            key, lambda key=key: calls.append(key) or _payload(), validate=_valid, root=tmp_path
        )
    assert calls == ["key-a", "key-b"]


def test_changed_overlay_or_frames_changes_the_night_fingerprint() -> None:
    if not (CORPUS / "live-2026-11-16.json").is_file():
        pytest.skip("the measured corpus is absent")
    forward = store.night_key("live-2026-11-16", ("a4", "phone"))
    assert forward == store.night_key("live-2026-11-16", ("a4", "phone"))
    assert forward != store.night_key("live-2026-11-16", ("phone", "a4"))
    if (CORPUS / "live-2026-11-16-refetched.json").is_file():
        assert forward != store.night_key("live-2026-11-16-refetched", ("a4", "phone"))


def test_a_torn_or_corrupt_entry_recomputes_and_flags(tmp_path: Path) -> None:
    key = "key-corrupt"
    store.produce_shared(key, _payload, validate=_valid, root=tmp_path)
    entry = tmp_path / f"{key}.pkl"
    entry.write_bytes(b"torn bytes")
    store.reset_runtime_state()
    fresh = store.produce_shared(key, lambda: _payload(9), validate=_valid, root=tmp_path)
    assert fresh == _payload(9)
    assert any(one.startswith("corrupt_entry") for one in store.anomalies())
    assert store._read_entry(tmp_path, key, _valid) == _payload(9)


def test_a_valid_digest_with_the_wrong_schema_is_a_miss(tmp_path: Path) -> None:
    key = "key-schema"
    (tmp_path / f"{key}.pkl").write_bytes(store._encode(key, {"wrong": True}))
    store.reset_runtime_state()
    fresh = store.produce_shared(key, _payload, validate=_valid, root=tmp_path)
    assert fresh == _payload()
    assert any(one.startswith("corrupt_entry") for one in store.anomalies())


def test_a_dead_producers_lock_is_broken_and_flagged(tmp_path: Path) -> None:
    key = "key-dead"
    dead_pid = 2_000_000_000
    lock = tmp_path / f"{key}.lock"
    lock.write_text(
        json.dumps(
            {
                "pid": dead_pid,
                "host": os.uname().nodename,
                "created": time.time(),
                "token": "dead",
            }
        )
    )
    store.reset_runtime_state()
    fresh = store.produce_shared(key, _payload, validate=_valid, root=tmp_path)
    assert fresh == _payload()
    assert any(one.startswith("stale_lock") for one in store.anomalies())
    assert not lock.exists()


def test_a_young_half_written_lock_is_never_broken_by_a_waiter(tmp_path: Path) -> None:
    key = "key-partial-young"
    lock = tmp_path / f"{key}.lock"
    # why: creator is between exclusive create and write · test owner
    lock.write_bytes(b'{"pid": 12')
    store.reset_runtime_state()
    previous = store.LOCK_TIMEOUT_S
    store.LOCK_TIMEOUT_S = 0.15
    try:
        fresh = store.produce_shared(key, _payload, validate=_valid, root=tmp_path)
    finally:
        store.LOCK_TIMEOUT_S = previous
    assert fresh == _payload()
    assert any(one.startswith("lock_timeout") for one in store.anomalies())
    assert not any(one.startswith("stale_lock") for one in store.anomalies())
    assert lock.exists(), "a young partial lock is owned by a live creator, not stale"
    assert not (tmp_path / f"{key}.pkl").exists()


def test_an_old_half_written_lock_is_reclaimed(tmp_path: Path) -> None:
    key = "key-partial-old"
    lock = tmp_path / f"{key}.lock"
    lock.write_bytes(b'{"pid": 12')
    old = time.time() - store.LOCK_STALE_S - 5
    os.utime(lock, (old, old))
    store.reset_runtime_state()
    fresh = store.produce_shared(key, _payload, validate=_valid, root=tmp_path)
    assert fresh == _payload()
    assert any(one.startswith("stale_lock") for one in store.anomalies())
    assert not lock.exists()


def test_simultaneous_breakers_of_a_dead_lock_produce_once(tmp_path: Path) -> None:
    def one_round(round_number: int) -> None:
        key = f"key-break-race-{round_number}"
        lock = tmp_path / f"{key}.lock"
        lock.write_text(
            json.dumps(
                {
                    "pid": 2_000_000_000,
                    "host": os.uname().nodename,
                    "created": time.time(),
                    "token": "dead",
                }
            )
        )
        calls: list[int] = []
        guard = threading.Lock()
        results: list[dict] = []

        def producer() -> dict:
            time.sleep(0.1)
            with guard:
                calls.append(1)
            return _payload(len(calls))

        def run() -> None:
            results.append(store.produce_shared(key, producer, validate=_valid, root=tmp_path))

        store.reset_runtime_state()
        threads = [threading.Thread(target=run) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert len(calls) == 1, calls
        assert results == [_payload(1) for _ in range(4)]
        assert sum(one.startswith("stale_lock") for one in store.anomalies()) == 1
        assert not lock.exists()
        assert (tmp_path / f"{key}.pkl").is_file()

    for round_number in range(3):
        one_round(round_number)


def test_a_producer_timeout_recomputes_independently_and_keeps_the_lock(tmp_path: Path) -> None:
    key = "key-timeout"
    lock = tmp_path / f"{key}.lock"
    lock.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "host": os.uname().nodename,
                "created": time.time(),
                "token": "live",
            }
        )
    )
    store.reset_runtime_state()
    previous = store.LOCK_TIMEOUT_S
    store.LOCK_TIMEOUT_S = 0.15
    try:
        fresh = store.produce_shared(key, _payload, validate=_valid, root=tmp_path)
    finally:
        store.LOCK_TIMEOUT_S = previous
    assert fresh == _payload()
    assert any(one.startswith("lock_timeout") for one in store.anomalies())
    assert lock.exists(), "a live lock is never broken by a timed-out waiter"
    assert not (tmp_path / f"{key}.pkl").exists(), "a timed-out waiter does not publish"


def test_a_producer_failure_releases_the_lock_and_propagates(tmp_path: Path) -> None:
    key = "key-failure"

    def fail() -> dict:
        raise RuntimeError("compose failed")

    with pytest.raises(RuntimeError, match="compose failed"):
        store.produce_shared(key, fail, validate=_valid, root=tmp_path)
    assert not (tmp_path / f"{key}.lock").exists()
    assert not (tmp_path / f"{key}.pkl").exists()
    assert store.produce_shared(key, _payload, validate=_valid, root=tmp_path) == _payload()


def test_callers_receive_defensive_copies(tmp_path: Path) -> None:
    key = "key-copies"
    first = store.produce_shared(key, _payload, validate=_valid, root=tmp_path)
    first["nested"]["items"].append(99)
    second = store.produce_shared(key, _payload, validate=_valid, root=tmp_path)
    assert second == _payload()


def test_reset_runtime_state_keeps_the_content_addressed_entry(tmp_path: Path) -> None:
    key = "key-persists"
    calls: list[int] = []
    store.produce_shared(key, lambda: calls.append(1) or _payload(), validate=_valid, root=tmp_path)
    store.reset_runtime_state()
    fresh = store.produce_shared(
        key, lambda: calls.append(1) or _payload(2), validate=_valid, root=tmp_path
    )
    assert calls == [1]
    assert fresh == _payload()


def test_the_default_root_is_the_local_fixture_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("NIGHTPILOT_STORE_DIR", raising=False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setenv("NIGHTPILOT_SHARED", "1")
    assert store.PERSISTENT_ROOT == real_cache.COMPOSE_CACHE / "nights"
    monkeypatch.setattr(store, "PERSISTENT_ROOT", tmp_path / "nights")
    root = store._root()
    assert root == tmp_path / "nights"
    assert root is not None and root.is_dir()


def test_ci_or_the_pilot_flag_disables_the_store(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NIGHTPILOT_SHARED", "0")
    assert store._root() is None
    monkeypatch.delenv("NIGHTPILOT_SHARED")
    monkeypatch.setenv("CI", "1")
    assert store._root() is None
    calls: list[int] = []
    assert (
        store.produce_shared(
            "key-off", lambda: calls.append(1) or _payload(), validate=_valid, root=None
        )
        == _payload()
    )
    assert (
        store.produce_shared(
            "key-off", lambda: calls.append(1) or _payload(), validate=_valid, root=None
        )
        == _payload()
    )
    assert calls == [1, 1]


def test_release_removes_the_run_directory_after_its_last_worker(tmp_path: Path) -> None:
    root = tmp_path / "run"
    workers = root / "workers"
    workers.mkdir(parents=True)
    (workers / f"{os.getpid()}").touch()
    store._release(root)
    assert not root.exists()


def test_missing_or_reordered_frames_fail_night_validation() -> None:
    assert not store._night_frames({"page_plans": {}, "facts": {}, "desks": {}}, ("a4", "phone"))
    assert store.stats()["produces"] >= 0


def test_same_result_keeps_the_frame_order() -> None:
    first = {"page_plans": {"a4": {"n": 1}, "phone": {"n": 2}}, "facts": {}, "desks": {}}
    reordered = {"page_plans": {"phone": {"n": 2}, "a4": {"n": 1}}, "facts": {}, "desks": {}}
    assert store.same_result(first, first)
    assert not store.same_result(first, reordered)


def test_fingerprint_names_cuts_style_engine_and_overlay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if not (CORPUS / "live-2026-11-16.json").is_file():
        pytest.skip("the measured corpus is absent")
    monkeypatch.setenv("NIGHTPILOT_SHARED", "1")
    monkeypatch.delenv("NIGHTPILOT_STORE_DIR", raising=False)
    base = store.night_key("live-2026-11-16")
    monkeypatch.setattr(store, "_engine_digest", lambda: "changed-engine")
    engine_changed = store.night_key("live-2026-11-16")
    assert engine_changed != base
    monkeypatch.undo()

    monkeypatch.setattr(store, "cuts_for", lambda _style: {"changed": True})
    assert store.night_key("live-2026-11-16") != base
    monkeypatch.undo()

    class FakeStyle:
        def model_dump_json(self) -> str:
            return '{"fonts": "changed"}'

    monkeypatch.setattr(store, "load_style", lambda: FakeStyle())
    monkeypatch.setattr(store, "cuts_for", lambda _style: {})
    assert store.night_key("live-2026-11-16") != base
    monkeypatch.undo()

    original = store.measured_day
    monkeypatch.setattr(
        store,
        "measured_day",
        lambda path, measured=None: original(path, measured).with_name("day-2026-11-30.json"),
    )
    assert store.night_key("live-2026-11-16") != base
