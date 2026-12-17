"""Probe: the source-grab journey, per source and per stage, through the worker path.

One issue = one manual "Generate now" press on a paper, claimed and run by `work_tick`
(`_run_compose` -> `_refresh` -> `refresh_profile_sources` -> `run_ingest`), with the
`PerformanceRecorder` on. `ComposeService.compose` is stubbed to a fresh id so the run pays
the grab and nothing else (pass `--full-compose` to pay the compose too).

Instrumentation is monkeypatching inside this process only; no tracked module changes.

What one issue records (`<out>/results.jsonl`, one row per issue):

- `wall_ms`: enqueue -> job finished, `refresh_ms`: the worker's `refresh` stage span.
- Per source: every local phase's ms (DB reads/writes, auth prepare, plugin state save,
  normalize loop, `store_batch` total and its parts, commit), the network requests it made
  (host, ms, status, bytes, whether it was a `Range` header read), picture-header budget
  stats, and the `IngestResult`.
- `decomposition_ms`: `network_floor` (the slowest source's origin time — all-parallel,
  zero local work), `local` (everything else on the wall), `tail` (the slowest source's
  share of the wall), plus the sums for reference.
- `items_fingerprint`: sha256 over every stored `(source, external_id, revision,
  content_hash, payload)` row of the paper — the identical-items proof.

Usage (scratch DB seeded from the dev pool, never the dev DB):

    DATABASE_URL=.../dailytea_rf1_1217 TDT_PERFORMANCE_DIR=/tmp/rf1/perf \\
        uv run python scripts/probes/grab_probe.py --profile <uuid> --issue 1 --out /tmp/rf1
"""

from __future__ import annotations

import argparse
import asyncio
import contextvars
import hashlib
import json
import os
import sys
import tempfile
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = ROOT / "plugins"
sys.path.insert(0, str(ROOT / "backend"))

#: Which source the current task is ingesting; set by the `run_ingest` wrapper.
CURRENT: contextvars.ContextVar[str] = contextvars.ContextVar("grab_source", default="-")

PHASES: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
CALLS: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
HTTP_EVENTS: list[dict[str, Any]] = []
HEADER_EVENTS: list[dict[str, Any]] = []
BUDGETS: list[Any] = []
INGEST_RESULTS: dict[str, dict[str, Any]] = {}
WAIT_INFO: dict[str, Any] = {}
CLOCK: dict[str, float] = {"t0": 0.0}
STALL: dict[str, float] = {"total_ms": 0.0, "max_ms": 0.0, "peak_http": 0.0, "_in_flight": 0.0}


def _add(label: str, ms: float) -> None:
    src = CURRENT.get()
    PHASES[src][label] += ms
    CALLS[src][label] += 1


def _wrap(obj: Any, name: str, label: str | None = None, *, capture: Any = None) -> None:
    """Time `obj.name` (sync or async) into PHASES for the current source."""
    label = label or name
    orig = getattr(obj, name)

    if asyncio.iscoroutinefunction(orig):

        async def timed(*a: Any, **k: Any) -> Any:
            t0 = time.perf_counter()
            try:
                return await orig(*a, **k)
            finally:
                _add(label, (time.perf_counter() - t0) * 1000.0)

    else:

        def timed(*a: Any, **k: Any) -> Any:
            t0 = time.perf_counter()
            try:
                out = orig(*a, **k)
            finally:
                _add(label, (time.perf_counter() - t0) * 1000.0)
            if capture is not None:
                capture(out)
            return out

    setattr(obj, name, timed)


def install_wrappers() -> None:
    """Patch the ingest path's phases, one label per stage the brief names."""
    import httpx

    import app.services.ingest as ingest_mod
    import app.services.ingest_store as store_mod
    import app.services.picture_sizes as sizes_mod
    import app.services.refresh as refresh_mod
    from app.repositories.pool import PoolRepository
    from app.repositories.source_names import SourceNameRepository
    from app.repositories.sources import SourceRepository

    orig_run_ingest = ingest_mod.run_ingest

    async def run_ingest_probe(*a: Any, **k: Any) -> Any:
        source_id = k.get("source_id")
        # Each source runs in its own task (`refresh.one`), whose context ends with it, so the
        # label stays set for the source's commit and outcome as well.
        CURRENT.set(str(source_id))
        t0 = time.perf_counter()
        try:
            result = await orig_run_ingest(*a, **k)
        finally:
            _add("run_ingest.total", (time.perf_counter() - t0) * 1000.0)
        next_check = getattr(result, "next_check_at", None)
        INGEST_RESULTS[str(source_id)] = {
            "status": result.status,
            "error_code": result.error_code,
            "items_seen": result.items_seen,
            "items_new": result.items_new,
            "items_invalid": result.items_invalid,
            "items_pending": getattr(result, "items_pending", 0),
            "pictures_skipped": getattr(result, "pictures_skipped", 0),
            "skipped_by_budget": getattr(result, "skipped_by_budget", 0),
            "state": getattr(result, "state", "ok"),
            "reason": getattr(result, "reason", None),
            "next_check_at": next_check.isoformat() if next_check is not None else None,
        }
        return result

    ingest_mod.run_ingest = run_ingest_probe
    refresh_mod.run_ingest = run_ingest_probe

    # Repository and service phases, in the order run_ingest calls them.
    _wrap(SourceRepository, "get", "db.source_get")
    _wrap(SourceRepository, "get_plugin_state", "db.plugin_state_get")
    _wrap(SourceRepository, "get_secrets", "db.secrets_get")
    _wrap(SourceRepository, "set_plugin_state", "db.plugin_state_set")
    _wrap(SourceRepository, "record_outcome", "db.record_outcome")
    _wrap(SourceNameRepository, "set_stated_name", "db.stated_name")
    _wrap(PoolRepository, "start_run", "db.start_run")
    _wrap(PoolRepository, "finish_run", "db.finish_run")
    _wrap(PoolRepository, "resolve_item_ids", "store.resolve_ids")
    _wrap(PoolRepository, "latest_hashes", "store.latest_hashes")
    _wrap(PoolRepository, "attempt_is_current", "store.fence")
    _wrap(PoolRepository, "lock_items", "store.lock")
    _wrap(PoolRepository, "head_revisions", "store.heads")
    _wrap(PoolRepository, "insert_versions", "store.insert")
    _wrap(ingest_mod, "prepare_for_plugin", "auth.prepare")
    _wrap(ingest_mod, "fetch_with_auth_retry", "fetch.plugin")
    ingest_mod._save_plugin_state = _timed(ingest_mod._save_plugin_state, "db.save_state")
    ingest_mod._plugin_config = _timed(ingest_mod._plugin_config, "db.plugin_config")
    ingest_mod.version_row = _timed_sync(ingest_mod.version_row, "normalise.version_row")
    ingest_mod.store_batch = _timed(ingest_mod.store_batch, "store.total")
    store_mod.fill_changed = _timed(store_mod.fill_changed, "store.fill_changed")
    sizes_mod.fill_changed = store_mod.fill_changed

    orig_budget_for = ingest_mod.budget_for
    ingest_mod.budget_for = lambda http: _capture(orig_budget_for(http), BUDGETS.append)

    # Every HTTP request the run makes: the origin's own time, by host, per source.
    orig_send = httpx.AsyncClient.send

    async def send_probe(self: Any, request: Any, *a: Any, **k: Any) -> Any:
        t0 = time.perf_counter()
        started_rel = (t0 - CLOCK["t0"]) * 1000.0
        ranged = "range" in {key.lower() for key in request.headers}
        STALL["_in_flight"] += 1
        STALL["peak_http"] = max(STALL["peak_http"], STALL["_in_flight"])
        try:
            response = await orig_send(self, request, *a, **k)
        except BaseException as exc:
            STALL["_in_flight"] -= 1
            HTTP_EVENTS.append(
                {
                    "source": CURRENT.get(),
                    "host": request.url.host,
                    "ms": round((time.perf_counter() - t0) * 1000.0, 1),
                    "status": None,
                    "bytes": 0,
                    "ranged": ranged,
                    "t_rel_ms": round(started_rel, 1),
                    "error": type(exc).__name__,
                }
            )
            raise
        ms = (time.perf_counter() - t0) * 1000.0
        STALL["_in_flight"] -= 1
        body = b""
        try:
            body = response.content
        except Exception:  # a streamed body is not read here
            body = b""
        event = {
            "source": CURRENT.get(),
            "host": request.url.host,
            "ms": round(ms, 1),
            "status": response.status_code,
            "bytes": len(body) or int(response.headers.get("content-length", 0) or 0),
            "ranged": ranged,
            "t_rel_ms": round(started_rel, 1),
        }
        HTTP_EVENTS.append(event)
        if ranged:
            HEADER_EVENTS.append(event)
        return response

    httpx.AsyncClient.send = send_probe

    # The commit and the wait are per source / the whole run.
    from sqlalchemy.ext.asyncio import AsyncSession

    _wrap(AsyncSession, "commit", "db.commit")

    orig_wait = refresh_mod.wait_for_sources

    async def wait_probe(tasks: list[Any], **k: Any) -> Any:
        t0 = time.perf_counter()
        out = await orig_wait(tasks, **k)
        WAIT_INFO.update(
            {
                "wait_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "tasks": len(tasks),
                "returned": len(out),
                "deadline_s": k.get("deadline_s"),
                "settle_after_s": k.get("settle_after_s"),
            }
        )
        return out

    refresh_mod.wait_for_sources = wait_probe

    orig_list = SourceRepository.list_for_profile

    async def list_probe(self: Any, *a: Any, **k: Any) -> Any:
        t0 = time.perf_counter()
        out = await orig_list(self, *a, **k)
        _add("db.list_for_profile", (time.perf_counter() - t0) * 1000.0)
        return out

    SourceRepository.list_for_profile = list_probe


def _capture(value: Any, sink: Any) -> Any:
    sink(value)
    return value


def _timed(fn: Any, label: str) -> Any:
    async def wrapped(*a: Any, **k: Any) -> Any:
        t0 = time.perf_counter()
        try:
            return await fn(*a, **k)
        finally:
            _add(label, (time.perf_counter() - t0) * 1000.0)

    return wrapped


def _timed_sync(fn: Any, label: str) -> Any:
    def wrapped(*a: Any, **k: Any) -> Any:
        t0 = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            _add(label, (time.perf_counter() - t0) * 1000.0)

    return wrapped


def read_spans(perf_dir: str, worker_id: str, job_id: int) -> list[dict[str, Any]]:
    name = hashlib.sha256(worker_id.encode()).hexdigest()[:16]
    db = Path(perf_dir) / f"{name}.duckdb"
    if not db.exists():
        return []
    import duckdb

    con = duckdb.connect(str(db), read_only=True)
    try:
        rows = con.execute(
            "select stage, duration_ms, outcome, source_id from spans where job_id = ?"
            " order by ended_unix_ms",
            [str(job_id)],
        ).fetchall()
    finally:
        con.close()
    return [{"stage": r[0], "ms": r[1], "outcome": r[2], "source_id": r[3]} for r in rows]


async def fingerprint(sf: Any, user_id: uuid.UUID) -> dict[str, Any]:
    """sha256 over every stored version row of the paper, plus counts."""
    from sqlalchemy import text as sql

    async with sf() as session:
        rows = (
            await session.execute(
                sql(
                    "select s.plugin_id, i.external_id, v.revision,"
                    " encode(v.content_hash, 'hex'), v.title, v.url,"
                    " md5(v.payload::text), v.content_hash_version"
                    " from item_versions v join items i on i.id = v.item_id"
                    " join sources s on s.id = i.source_id"
                    " where i.user_id = :u order by s.plugin_id, i.external_id, v.revision"
                ),
                {"u": user_id},
            )
        ).all()
    lines = ["\x1f".join("" if c is None else str(c) for c in r) for r in rows]
    digest = hashlib.sha256("\x1e".join(lines).encode()).hexdigest()
    return {"sha256": digest, "rows": len(rows), "lines": lines}


def union_ms(http: list[dict[str, Any]]) -> float:
    """Wall-clock time at least one request of this source was in flight."""
    spans = sorted((e["t_rel_ms"], e["t_rel_ms"] + e["ms"]) for e in http)
    total = 0.0
    cur_start: float | None = None
    cur_end: float | None = None
    for start, end in spans:
        if cur_end is None or start > cur_end:
            if cur_end is not None and cur_start is not None:
                total += cur_end - cur_start
            cur_start, cur_end = start, end
        else:
            cur_end = max(cur_end, end)
    if cur_end is not None and cur_start is not None:
        total += cur_end - cur_start
    return total


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


def _parse_when(stamp: object) -> datetime | None:
    if not isinstance(stamp, str) or not stamp:
        return None
    try:
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo is not None else when.replace(tzinfo=UTC)


def _seconds_until(stamp: object, now: datetime) -> int:
    """Seconds from `now` until an ISO instant, or 0 when it is absent or past."""
    if not isinstance(stamp, str) or not stamp:
        return 0
    try:
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return 0
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0, round((when - now).total_seconds()))


def completeness_scorecard(
    per_source: dict[str, dict[str, Any]], *, now: datetime, cancelled_sources: int = 0
) -> dict[str, Any]:
    """The honest completeness table: per source and per paper (brief grab-completeness-2).

    Per source: `offered`, `stored_new`, `invalid`, `skipped_by_budget` (header skips +
    capped stories + unread lengths + unverified archive rows), `owed` (queued stories +
    unmeasured pictures), `deferred_s` (wait to its next check), `next_check_at` and
    `completeness = stored_new / (stored_new + owed)`. Per paper the same sums plus
    `cancelled_sources` (must be 0 now the deadline defers) and the sources failing past
    twice their own observed cadence (`2 x span/(n-1)` of their stored items).
    """
    rows: dict[str, dict[str, Any]] = {}
    offered = stored = owed = 0
    failed_past: list[str] = []
    for sid, row in per_source.items():
        seen = int(row.get("offered") or 0)
        new = int(row.get("stored_new") or 0)
        invalid = int(row.get("invalid") or 0)
        skipped = int(row.get("skipped_by_budget") or 0)
        debt = int(row.get("owed") or 0)
        share = new / (new + debt) if (new + debt) else 1.0
        cadence = row.get("cadence_s")
        last_ok_age = row.get("last_ok_age_s")
        if (
            row.get("status") == "failed"
            and cadence is not None
            and (last_ok_age is None or last_ok_age > 2 * cadence)
        ):
            failed_past.append(sid)
        rows[sid] = {
            "offered": seen,
            "stored_new": new,
            "invalid": invalid,
            "skipped_by_budget": skipped,
            "owed": debt,
            "deferred_s": _seconds_until(row.get("next_check_at"), now),
            "next_check_at": row.get("next_check_at"),
            "completeness": round(share, 4),
        }
        offered += seen
        stored += new
        owed += debt
    total_share = stored / (stored + owed) if (stored + owed) else 1.0
    return {
        "sources": rows,
        "paper": {
            "offered": offered,
            "stored": stored,
            "owed": owed,
            "completeness": round(total_share, 4),
            "cancelled_sources": cancelled_sources,
            "sources_failed_past_2x_cadence": sorted(failed_past),
        },
    }


def decompose(per_source: dict[str, dict[str, Any]], wall_ms: float) -> dict[str, Any]:
    """Network floor vs local vs tail, in ms, from the per-source rows.

    `net_union_ms` is the time the source had at least one request in flight (concurrent
    requests counted once); `header_union_ms` is how much of that was ranged picture-header
    reads. `network_floor_ms` is the slowest source's `net_union_ms` over **all** its HTTP,
    ranged reads included: for the youtube tail (zero ranged reads) it is the origin floor,
    and for a picture-bearing tail it also carries our own header-read time (the review's
    followup named `feed_net_ms`, which this function does not compute or return).
    """
    if not per_source:
        return {}
    rows = []
    for sid, row in per_source.items():
        head = [e for e in row["http"] if e["ranged"]]
        net_union = union_ms(row["http"])
        head_union = union_ms(head)
        own = row["source_ms"] - net_union
        rows.append((sid, row["source_ms"], net_union, own, head_union))
    slowest = max(rows, key=lambda r: r[1])
    slowest_net = max(rows, key=lambda r: r[2])
    wall_source = max((r[1] for r in rows), default=0.0)
    return {
        "wall_ms": round(wall_ms, 1),
        "network_floor_ms": round(slowest_net[2], 1),
        "network_floor_source": slowest_net[0],
        "network_sum_ms": round(sum(r[2] for r in rows), 1),
        "header_union_ms": round(sum(r[4] for r in rows), 1),
        "header_union_on_slowest_ms": round(slowest[4], 1),
        "slowest_source_ms": round(wall_source, 1),
        "slowest_source": slowest[0],
        "tail_share": round(wall_source / wall_ms, 3) if wall_ms else None,
        "tail_ms": round(wall_ms - wall_source, 1),
        "local_sum_ms": round(sum(max(0.0, r[3]) for r in rows), 1),
        "local_on_slowest_ms": round(max(0.0, slowest[3]), 1),
        "per_source_ms": {
            r[0]: {
                "source_ms": round(r[1], 1),
                "net_ms": round(r[2], 1),
                "local_ms": round(r[3], 1),
                "header_ms": round(r[4], 1),
            }
            for r in rows
        },
    }


async def main(args: argparse.Namespace) -> None:
    from sqlalchemy import text as sql
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app import db
    from app.config import load_settings
    from app.fetch.render import RenderService
    from app.services.compose import ComposeService
    from app.services.instance_app import load_provider_apps
    from app.services.jobs import enqueue_compose
    from app.telemetry import PerformanceRecorder
    from app.worker import register_plugins, work_tick

    pid = uuid.UUID(args.profile)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240 - one directory before any work starts
    install_wrappers()

    if not args.full_compose:
        stub_id = uuid.uuid4()

        async def stub_compose(self: Any, *a: Any, **k: Any) -> uuid.UUID:
            return stub_id

        ComposeService.compose = stub_compose

    settings = load_settings()
    perf_dir = settings.performance_dir
    if not perf_dir:
        raise SystemExit("TDT_PERFORMANCE_DIR is not set")
    loaded, failed = register_plugins(PLUGINS, settings.plugins_dir)
    plugins = {p.manifest.id: p for p in loaded}
    engine = db.create_async_engine_from_settings(settings)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    wid = f"grab{args.issue}"

    async with sf() as session:
        user_id = (
            await session.execute(sql("select user_id from profiles where id=:p"), {"p": pid})
        ).scalar_one()
        await session.execute(sql("update profiles set next_compose_at = null"))
        if args.trigger == "manual" and not args.first_edition:
            await session.execute(
                sql("delete from profile_item_seen where profile_id=:p and user_id=:u"),
                {"p": pid, "u": user_id},
            )
        if args.trigger == "schedule":
            from app.services.jobs import enqueue

            job_id = await enqueue(
                session,
                kind="compose",
                user_id=user_id,
                profile_id=pid,
                slot=f"grab-issue-{args.issue}",
                run_at=datetime.now(UTC),
                payload={"trigger": "schedule"},
            )
        else:
            slot = "onboarding" if args.first_edition else f"grab-issue-{args.issue}"
            job_id = await enqueue_compose(
                session, user_id=user_id, profile_id=pid, slot=slot, now=datetime.now(UTC)
            )
        await session.commit()
    print(f"[issue {args.issue}] plugins={len(loaded)} failed={failed} job={job_id}", flush=True)

    telemetry = None if args.no_telemetry else PerformanceRecorder(Path(perf_dir), worker_id=wid)
    if telemetry is not None:
        telemetry.start()
    started = time.perf_counter()
    CLOCK["t0"] = started
    stop_stall = asyncio.Event()

    async def watch_loop() -> None:
        """Event-loop stalls: gaps the loop could not run awaitables for (CPU blocking)."""
        last = time.perf_counter()
        while not stop_stall.is_set():
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            gap = (now - last) * 1000.0 - 5.0
            if gap > 25.0:
                STALL["total_ms"] += gap
                STALL["max_ms"] = max(STALL["max_ms"], gap)
            last = now

    stall_task = asyncio.create_task(watch_loop())
    jobs = [job_id]
    reader_wait_ms: float | None = None
    provider_apps = await load_provider_apps(sf, settings)
    try:
        while True:
            await work_tick(
                sf,
                f"grab-worker-{args.issue}",
                plugins=plugins,
                lead=timedelta(minutes=settings.ingest_lead_time_minutes),
                secrets_key=settings.secrets_key.get_secret_value(),
                render=RenderService(),
                provider_apps=provider_apps,
                telemetry=telemetry,
            )
            if reader_wait_ms is None:
                # The reader's wait is the press's own compose job (ADR-0009 am. 01); a warm
                # press queues a background ingest job which this probe then drains.
                reader_wait_ms = (time.perf_counter() - started) * 1000.0
            async with sf() as session:
                queued = (
                    await session.execute(
                        sql(
                            "select id from jobs where user_id=:u and kind='ingest'"
                            " and state='pending' and payload->>'profile_id' = :p"
                            " order by id limit 1"
                        ),
                        {"u": user_id, "p": str(pid)},
                    )
                ).scalar_one_or_none()
            if queued is None or len(jobs) >= 2:
                break
            jobs.append(int(queued))
    finally:
        wall_ms = (time.perf_counter() - started) * 1000.0
        stop_stall.set()
        await stall_task
        if telemetry is not None:
            telemetry.close()

    spans = [s for one in jobs for s in read_spans(perf_dir, wid, one)]
    stage_ms: dict[str, int] = {}
    for s in spans:
        key = str(s["stage"]) if s["source_id"] is None else f"source:{s['stage']}"
        stage_ms[key] = stage_ms.get(key, 0) + int(s["ms"])

    async with sf() as session:
        job_row = (
            await session.execute(
                sql("select state, last_error from jobs where id=:i"), {"i": job_id}
            )
        ).one()
        runs = (
            await session.execute(
                sql(
                    "select source_id, status, error_code, items_seen, items_new,"
                    " items_invalid, duration_ms from source_runs"
                    " where user_id=:u and id in (select max(id) from source_runs"
                    " where user_id=:u group by source_id)"
                ),
                {"u": user_id},
            )
        ).all()
        names = (
            await session.execute(
                sql("select id, plugin_id, name from sources where user_id=:u"), {"u": user_id}
            )
        ).all()
        last_ok_rows = (
            await session.execute(
                sql(
                    "select source_id, max(finished_at) from source_runs"
                    " where user_id=:u and status in ('ok', 'partial') group by source_id"
                ),
                {"u": user_id},
            )
        ).all()
        from app.repositories.editions import EditionReadRepo
        from app.repositories.source_defer import SourceDeferRepository
        from app.services.edition_counts import source_counts

        source_ids = [r[0] for r in names]
        moments = await SourceDeferRepository(session, user_id=user_id).recent_published(
            source_ids, limit=50
        )
        reads = EditionReadRepo(session)
        paper_sources = await reads.load_sources(profile_id=pid, user_id=user_id)
        pool_read = await reads.load_pool(
            profile_id=pid,
            user_id=user_id,
            source_ids=[s.source_id for s in paper_sources],
            now=datetime.now(UTC),
        )
        pool_pending, pool_owed = source_counts(pool_read.candidates)
    fp = await fingerprint(sf, user_id)
    await engine.dispose()

    from app.services import source_state

    label_of = {str(r[0]): f"{r[1]}:{r[2]}" for r in names}
    alias_of = {str(s.source_id): s.alias for s in paper_sources}
    pending_of = {str(s.source_id): pool_pending.get(s.alias, 0) for s in paper_sources}
    owed_pics_of = {str(s.source_id): pool_owed.get(s.alias, 0) for s in paper_sources}
    last_ok_of = {str(r[0]): r[1] for r in last_ok_rows}
    now_at = datetime.now(UTC)

    def cadence_of(sid: str) -> float | None:
        dated = moments.get(uuid.UUID(sid)) if sid and _is_uuid(sid) else None
        if not dated or len(dated) < 2:
            return None
        span = (dated[0] - dated[-1]).total_seconds()
        return span / (len(dated) - 1)

    per_source: dict[str, dict[str, Any]] = {}
    for r in runs:
        sid = str(r[0])
        row = per_source.setdefault(sid, {"label": label_of.get(sid, sid)})
        row.update(
            {
                "status": r[1],
                "error_code": r[2],
                "items_seen": r[3],
                "items_new": r[4],
                "items_invalid": r[5],
                "run_ms": r[6],
            }
        )
    all_sources = sorted(set(per_source) | set(PHASES))
    for sid in all_sources:
        row = per_source.setdefault(sid, {"label": label_of.get(sid, sid)})
        row["phases_ms"] = {k: round(v, 1) for k, v in sorted(PHASES.get(sid, {}).items())}
        row["calls"] = dict(CALLS.get(sid, {}))
        row["http"] = [e for e in HTTP_EVENTS if e["source"] == sid]
        row["net_ms"] = round(union_ms(row["http"]), 1)
        row["net_sum_ms"] = round(sum(e["ms"] for e in row["http"]), 1)
        row["http_count"] = len(row["http"])
        row["header_reads"] = len([e for e in row["http"] if e["ranged"]])
        row["header_ms"] = round(union_ms([e for e in row["http"] if e["ranged"]]), 1)
        row["source_ms"] = round(
            sum(v for k, v in row["phases_ms"].items() if k == "run_ingest.total"), 1
        )
        row["ingest_result"] = INGEST_RESULTS.get(sid)
        result = row["ingest_result"] or {}
        next_check = result.get("next_check_at")
        waiting = pending_of.get(sid, 0)
        owed_pics = owed_pics_of.get(sid, 0)
        state_word, reason = source_state.persisted_state(
            last_status=row.get("status"),
            last_error=row.get("error_code"),
            next_fetch_at=_parse_when(next_check),
            pending=waiting,
            owed_pictures=owed_pics,
            now=now_at,
        )
        row["pending_stories"] = waiting
        row["owed_pictures"] = owed_pics
        row["cadence_s"] = cadence_of(sid)
        last_ok = last_ok_of.get(sid)
        row["last_ok_age_s"] = (now_at - last_ok).total_seconds() if last_ok else None
        row["state"] = state_word
        row["reason"] = reason
        row["completeness"] = {
            "offered": result.get("items_seen", 0),
            "stored_new": result.get("items_new", 0),
            "invalid": result.get("items_invalid", 0),
            "skipped_by_budget": result.get("skipped_by_budget", 0),
            "owed": waiting + owed_pics,
            "pending": result.get("items_pending", 0),
            "pictures_skipped": result.get("pictures_skipped", 0),
            "deferred_s": _seconds_until(next_check, now_at),
            "next_check_at": next_check,
            "state": state_word,
            **({"reason": reason} if reason is not None else {}),
        }
    # The source span the worker measured (on_source) is the wall's own per-source total.
    for s in spans:
        if s["source_id"] in per_source and s["stage"] in ("source", "fetch", "store"):
            per_source[s["source_id"]][f"span_{s['stage']}_ms"] = int(s["ms"])
    for _sid, row in per_source.items():
        row["source_ms"] = (
            row.get("span_source_ms")
            or row.get("run_ms")
            or round(row["phases_ms"].get("run_ingest.total", 0))
        )
        row["local_ms"] = round(row["source_ms"] - row["net_ms"], 1)
        other = sum(v for k, v in row["phases_ms"].items() if k != "run_ingest.total")
        row["unexplained_ms"] = round(row["source_ms"] - other, 1)

    budgets: dict[str, int] = {"reads": 0, "deduped": 0, "skipped": 0}
    for b in BUDGETS:
        for key, value in b.stats().items():
            budgets[key] = budgets.get(key, 0) + value
    budgets["peak"] = max((b.peak for b in BUDGETS), default=0)
    header_events = list(HEADER_EVENTS)
    deferred_sources = len(
        [s for s in spans if s["stage"] == "source" and s.get("outcome") == "deferred"]
    )
    cancelled_sources = len(
        [s for s in spans if s["stage"] == "source" and s.get("outcome") == "cancelled"]
    )
    scorecard_input = {
        sid: {
            **{
                key: (row.get("completeness") or {}).get(key)
                for key in (
                    "offered",
                    "stored_new",
                    "invalid",
                    "skipped_by_budget",
                    "owed",
                    "next_check_at",
                )
            },
            "status": row.get("status"),
            "cadence_s": row.get("cadence_s"),
            "last_ok_age_s": row.get("last_ok_age_s"),
        }
        for sid, row in per_source.items()
    }
    scorecard = completeness_scorecard(
        scorecard_input, now=now_at, cancelled_sources=cancelled_sources
    )
    for sid, scored in scorecard["sources"].items():
        if sid in per_source:
            per_source[sid]["completeness"].update(
                {
                    "deferred_s": scored["deferred_s"],
                    "completeness": scored["completeness"],
                }
            )
    completeness = {
        "sources_deferred": deferred_sources,
        "offered": sum(
            (row.get("completeness") or {}).get("offered") or 0 for row in per_source.values()
        ),
        "stored_new": scorecard["paper"]["stored"],
        "owed": scorecard["paper"]["owed"],
        "completeness": scorecard["paper"]["completeness"],
        "cancelled_sources": cancelled_sources,
        "sources_failed_past_2x_cadence": scorecard["paper"][
            "sources_failed_past_2x_cadence"
        ],
        "skipped_by_budget": sum(
            (row.get("completeness") or {}).get("skipped_by_budget") or 0
            for row in per_source.values()
        ),
        "pending": sum(
            row.get("completeness", {}).get("pending", 0) for row in per_source.values()
        ),
        "pictures_skipped": sum(
            row.get("completeness", {}).get("pictures_skipped", 0) for row in per_source.values()
        ),
    }
    record: dict[str, Any] = {
        "issue": args.issue,
        "warm": not args.cold,
        "trigger": args.trigger,
        "first_edition": args.first_edition,
        "full_compose": args.full_compose,
        "profile_id": str(pid),
        "job_id": job_id,
        "jobs": jobs,
        "job_state": job_row[0],
        "job_error": job_row[1],
        "wall_ms": round(wall_ms, 1),
        "reader_wait_ms": round(reader_wait_ms or 0.0, 1),
        "spans": dict(sorted(stage_ms.items())),
        "wait": dict(WAIT_INFO),
        "loop_stall": {
            "total_ms": round(STALL["total_ms"], 1),
            "max_ms": round(STALL["max_ms"], 1),
            "peak_http": STALL["peak_http"],
        },
        "budgets": budgets,
        "header_events": {
            "count": len(header_events),
            "sum_ms": round(sum(e["ms"] for e in header_events), 1),
            "hosts": sorted({e["host"] for e in header_events}),
        },
        "decomposition": decompose(per_source, wall_ms),
        "completeness": completeness,
        "sources": per_source,
        "items": {"sha256": fp["sha256"], "rows": fp["rows"]},
        "telemetry_dropped": telemetry.dropped if telemetry is not None else None,
    }
    with (out / "results.jsonl").open("a") as fh:
        fh.write(json.dumps(record) + "\n")
    (out / f"items_issue_{args.issue}.txt").write_text("\n".join(fp["lines"]) + "\n")
    d = record["decomposition"]
    print(
        f"[issue {args.issue}] wall={record['wall_ms']}ms reader={record['reader_wait_ms']}ms"
        f" refresh={stage_ms.get('refresh')}ms"
        f" floor={d.get('network_floor_ms')}ms slowest={d.get('slowest_source')}"
        f"({d.get('slowest_source_ms')}ms) tail_share={d.get('tail_share')}"
        f" local_sum={d.get('local_sum_ms')}ms items={fp['rows']} fp={fp['sha256'][:12]}"
        f" owed={completeness['owed']} completeness={completeness['completeness']:.4f}"
        f" deferred_sources={completeness['sources_deferred']}"
        f" cancelled={completeness['cancelled_sources']}"
        f" failed_2x={len(completeness['sources_failed_past_2x_cadence'])}"
    )
    for _sid, row in sorted(per_source.items(), key=lambda kv: -kv[1]["source_ms"]):
        comp = row.get("completeness") or {}
        print(
            f"  {row['label']:<34} {row.get('status', '-'):<8} {row['source_ms']:>6}ms"
            f" net={row['net_ms']:>6} local={row['local_ms']:>6}"
            f" hdr={row['header_reads']}({row['header_ms']}ms)"
            f" offered={comp.get('offered', 0)} stored={comp.get('stored_new', 0)}"
            f" invalid={comp.get('invalid', 0)}"
            f" skipped={comp.get('skipped_by_budget', 0)}"
            f" owed={comp.get('owed', 0)} deferred_s={comp.get('deferred_s', 0)}"
            f" next_check_at={comp.get('next_check_at') or '-'}"
            f" state={comp.get('state')}"
            f" err={row.get('error_code')}"
        )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", default=os.environ.get("GRAB_PROFILE", ""))
    p.add_argument("--issue", type=int, default=0)
    p.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "grab-probe"))
    p.add_argument("--trigger", choices=("manual", "schedule"), default="manual")
    p.add_argument("--first-edition", action="store_true")
    p.add_argument("--full-compose", action="store_true")
    p.add_argument("--no-telemetry", action="store_true")
    p.add_argument("--cold", action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    asyncio.run(main(parse_args()))
