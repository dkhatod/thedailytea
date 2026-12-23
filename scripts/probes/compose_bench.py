"""The compose bench: time the composer over a frozen pool on a throwaway database.

`make bench` answers "what does one issue cost, and did my lever move it?" by composing the same
frozen pool on a scratch database, one warm-up plus N issues, and reporting the **median**
compose span, every family row the tree measures, and the page-side identity
(`edition_items` hash + normalised `page_plan`).

Why each piece is here (perf-loop design §1b):

- **A frozen pool, never the network.** `--freeze-pool` copies the profile's sources, profile,
  items and item_versions out of the dev DB read-only into `harness-local/performance/bench/
  pool.sql` (gitignored), with a placeholder `users` row for the foreign keys and no username or
  password digest from the dev DB (`compose_bench_pool.USER_SELECT`). The bench seeds that file
  into `dailytea_bench_<pid>` (created, migrated by `scripts/migrate.py`, dropped unless
  `--keep`) and never fetches.
- **Pinned clock, never raw.** `load_pool` filters `event` items against the clock and ages
  articles by `published_at`. The pool carries a `snapshot_at` header -- the newest `fetched_at`
  in the pool, its live moment -- and the bench pins the worker tick's `now` to it, so a pool
  copied from a dev DB that last fetched days ago prints the day it was live and two runs on
  different days print the same paper. A pool with no snapshot header is refused.
  **Measured deviation (owner-reviewed 17 Dec):** with the clock pinned the re-date delta is zero,
  so `redate_sql` is a no-op in a bench run and is exercised pure in the tests; re-dating to
  `run_now` instead moved every `page_plan` digest and issue 1's `edition_items` hash across a
  local-midnight boundary. And the scheduler is parked **+3650 days** before every issue rather
  than set to null: `next_compose_at = null` let `schedule_due` seed a next slot and enqueue an
  ingest whose id won the tick's single claim, leaving the bench's compose pending (measured).
- **A throwaway recorder.** `TDT_TELEMETRY_DIR` points at `/tmp/bench/perf`, so bench spans
  never reach the lake or `compose-stages` (there is no `bench` label: job ids are decimal).
  The family shares come from that recorder's own rows for the run's job ids, never from the lake.
- **The machine is on the record.** `build_record` writes `profile` (the capacity profile the run
  was on), `workers` (the width the `auto` worker knob resolved to under that rung) and `cores`,
  beside `pool_sha`. No clock-derived field is in the committed record: the wall time lives in the
  per-run JSON under `harness-local/performance/bench/`.
- **Median, one bench per run, n >= 5 to record, a 5 % band.** Comparisons live in `band()`;
  `--record` refuses fewer than five issues and refuses a summary missing `n`, `pool_sha`, the
  capacity `profile` or the resolved `workers`.

The summariser (`median`, `band`, `summarize`, `edition_items_sha256`, `normalize_page_plan`,
`redate_sql`, `build_record`) is pure and unit-tested without a database in
`scripts/tests/test_compose_bench.py`. The runner below is thin on purpose.

Family rows are the eight `compose.<family>` stages of the perf-loop design §1a (`facts`,
`editorial`, `templates`, `arrangements`, `crowns`, `axes_trials`, `settle_pinned`, `critic`)
from lane A's `app.compose_families`. A measured row is `{measured: true, n, median_ms,
share_pct}` -- `share_pct` is 100 x family median / compose median, the `compose-families`
report's own arithmetic. Families are nested phases, not a partition, so the shares can add past
100 %. On a tree that records no family stage, every row is written `measured: false` with the
reason -- never a zero, never a guessed share. `edition_items.rows` and
`page_plan.normalized_bytes` are the **last** measured issue's, not a sum: `per_issue_sha256`
carries every issue's digest beside them.

Exit codes: 0 measured and written · 2 NOT MEASURED (a refusal: no pool, no snapshot, n < 5 with
`--record`, a failed or capped issue) · 1 unexpected failure. It decides nothing about the tree:
the answer is the JSON it writes and the table it prints.

    uv run python scripts/probes/compose_bench.py --freeze-pool     # once, from the dev DB
    make bench                                                     # 1 warm-up + 5 issues
    make bench ARGS="--record --label baseline"   # also write harness/perf/bench.json
    make bench ARGS="--dry-run"                                    # validate the pool, touch no DB
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import time
import uuid
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from compose_bench_pool import freeze_pool  # pyrefly: ignore[missing-import]
from compose_bench_summary import (  # pyrefly: ignore[missing-import]
    DEFAULT_RECORD,
    MIN_N,
    SCHEMA,
    Refusal,
    _pool_meta,
    build_record,
    edition_items_sha256,
    frames_plan_digest,
    pool_header,
    pool_sha256,
    pool_snapshot_at,
    redate_delta,
    redate_sql,
    resolve_workers,
    summarize,
    write_record,
)

ROOT = Path(__file__).resolve().parents[2]
for _path in (str(ROOT), str(ROOT / "backend"), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

DEFAULT_POOL = ROOT / "harness-local" / "performance" / "bench" / "pool.sql"
DEFAULT_OUT = ROOT / "harness-local" / "performance" / "bench"
DEFAULT_PERF_DIR = Path("/tmp/bench/perf")  # noqa: S108 — throwaway recorder, never the lake
#: The one env name `Settings` reads for the recorder's directory (`app/config_telemetry.py`).
#: `Settings` refuses any `TDT_` name it does not declare (`app/config_env.py`), so the bench's
#: old spelling made `scripts/migrate.py` fail and every bench refuse before measuring; this
#: module names no other `TDT_` variable.
TELEMETRY_DIR_ENV = "TDT_TELEMETRY_DIR"
#: The dev reader's 16-source paper the perf studies measured (`curated-prune-2026-12-16`).
DEFAULT_PROFILE = "8eb9da88-e051-4c0b-bf82-b9bbfbd8ad2a"


# ------------------------------------------------------------------------------- the runner


def _database_url() -> str:
    for name in ("DATABASE_DIRECT_URL", "DATABASE_URL"):
        value = os.environ.get(name)
        if value:
            return value
    from app.config import load_settings

    return str(load_settings().database_direct_url)


def _with_database(url: str, name: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, "/" + name, parts.query, parts.fragment))


def _create_db(base_url: str, name: str) -> None:
    import psycopg
    from psycopg import sql

    if not re.fullmatch(r"dailytea_bench_[0-9]+", name):
        raise Refusal(f"scratch database name {name!r} is not dailytea_bench_<pid>")
    with psycopg.connect(_with_database(base_url, "postgres"), autocommit=True) as conn:
        exists = conn.execute("select 1 from pg_database where datname=%s", (name,)).fetchone()
        if exists:
            raise Refusal(f"scratch database {name} already exists")
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def _drop_db(base_url: str, name: str) -> None:
    import psycopg
    from psycopg import sql

    with psycopg.connect(_with_database(base_url, "postgres"), autocommit=True) as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
        )


def _migrate(scratch_url: str, perf_dir: Path) -> None:
    env = dict(os.environ)
    env.update(
        {
            "DATABASE_URL": scratch_url,
            "DATABASE_DIRECT_URL": scratch_url,
            TELEMETRY_DIR_ENV: str(perf_dir),
        }
    )
    from harness.core import proc

    done = proc.run(
        (sys.executable, str(ROOT / "scripts" / "migrate.py")),
        cwd=ROOT,
        env=env,
        timeout=240,
    )
    if done.code != 0:
        last = str(done.stderr or done.stdout).strip().splitlines()[-3:]
        raise Refusal(f"migrations failed on the scratch DB: {' | '.join(last)}")


def _seed_pool(scratch_url: str, pool_text: str, snapshot_at: datetime, run_now: datetime) -> None:
    import psycopg

    delta = redate_delta(snapshot_at, run_now)
    with psycopg.connect(scratch_url) as conn:
        conn.execute(pool_text.encode("utf-8"))
        for statement in redate_sql(delta):
            conn.execute(statement.encode("utf-8"))
        conn.commit()


def _profile_from_pool(scratch_url: str, pool_text: str) -> tuple[uuid.UUID, uuid.UUID]:
    """The pool's own profile and user ids (its header names the profile when present)."""
    profile = pool_header(pool_text).get("profile")
    if not profile:
        raise Refusal("pool header names no profile")
    import psycopg

    with psycopg.connect(scratch_url) as conn:
        row = conn.execute("select user_id from papers where id=%s", (profile,)).fetchone()
    if row is None:
        raise Refusal(f"pool's profile {profile} is not in the seeded database")
    return uuid.UUID(profile), uuid.UUID(str(row[0]))


def _read_stage_ms(perf_dir: Path, worker_id: str, job_id: int) -> dict[str, float]:
    name = hashlib.sha256(worker_id.encode()).hexdigest()[:16]
    db = perf_dir / f"{name}.duckdb"
    if not db.exists():
        return {}
    import duckdb

    con = duckdb.connect(str(db), read_only=True)
    try:
        rows = con.execute(
            "select stage, duration_ms from spans where job_id = ?", [str(job_id)]
        ).fetchall()
    finally:
        con.close()
    stages: dict[str, float] = {}
    for stage, ms in rows:
        stages[str(stage)] = stages.get(str(stage), 0.0) + float(ms or 0.0)
    return stages


async def _one_issue(
    *,
    session_factory: Any,
    settings: Any,
    plugins: Mapping[str, Any],
    profile: uuid.UUID,
    user: uuid.UUID,
    slot: str,
    perf_dir: Path,
    issue_cap: float,
    render: Any,
    provider_apps: Any,
    bench_now: datetime,
) -> tuple[int, float, str]:
    """Enqueue one scheduled compose, run one worker tick, and return its job and worker id."""
    from sqlalchemy import text as sql

    from app.core.scheduler_policy import SchedulerPolicy
    from app.services.jobs import enqueue
    from app.telemetry import PerformanceRecorder
    from app.worker import work_tick

    worker_id = f"compose-bench-{os.getpid()}-{slot}"
    async with session_factory() as session:
        # Park the scheduler out of reach: `next_compose_at = null` makes `schedule_due` seed a
        # next slot and enqueue an ingest whose id wins the tick's single claim, leaving the
        # bench's own compose pending (measured: issue 1 ended `pending`).
        await session.execute(
            sql("update papers set next_compose_at = :far where id = :p"),
            {"p": profile, "far": bench_now + timedelta(days=3650)},
        )
        job_id = await enqueue(
            session,
            kind="compose",
            user_id=user,
            profile_id=profile,
            slot=slot,
            run_at=bench_now,
            payload={"trigger": "schedule"},
        )
        await session.commit()
    started = time.monotonic()
    telemetry = PerformanceRecorder(perf_dir, worker_id=worker_id)
    telemetry.start()
    try:
        await asyncio.wait_for(
            work_tick(
                session_factory,
                worker_id,
                now=bench_now,
                plugins=plugins,
                policy=SchedulerPolicy.from_settings(settings),
                secrets_key=settings.secrets_key.get_secret_value(),
                render=render,
                provider_apps=provider_apps,
                telemetry=telemetry,
            ),
            timeout=issue_cap,
        )
    except TimeoutError as exc:
        raise Refusal(f"issue `{slot}` exceeded the {issue_cap:g} s cap — NOT MEASURED") from exc
    finally:
        telemetry.close()
    wall_ms = (time.monotonic() - started) * 1000.0
    return job_id, wall_ms, worker_id


async def _measure_issue(
    *,
    session_factory: Any,
    job_id: int,
    perf_dir: Path,
    worker_id: str,
    issue: int,
    wall_ms: float,
) -> dict[str, Any]:
    from sqlalchemy import text as sql

    async with session_factory() as session:
        row = (
            await session.execute(
                sql("select state, error->>'code' as last_error, result from jobs where id=:i"),
                {"i": job_id},
            )
        ).one()
        state, last_error, result = row[0], row[1], row[2]
        placed = result if isinstance(result, dict) else json.loads(result or "{}")
        edition_id = placed.get("edition_id")
        if state != "succeeded" or not edition_id:
            raise Refusal(
                f"issue {issue} job {job_id} ended {state!r} ({last_error or 'no error row'})"
            )
        items = (
            await session.execute(
                sql(
                    "select position, item_version_id, section_key, display, block_key, role,"
                    " page, part, lines from edition_items where edition_id=:e order by position"
                ),
                {"e": edition_id},
            )
        ).all()
        plans = (
            await session.execute(
                sql(
                    "select frame_id, page_plan from edition_page_plans"
                    " where edition_id=:e order by frame_id"
                ),
                {"e": edition_id},
            )
        ).all()
    spans = _read_stage_ms(perf_dir, worker_id, job_id)
    compose_ms = spans.get("compose")
    if compose_ms is None:
        raise Refusal(f"issue {issue} job {job_id} recorded no `compose` span — NOT MEASURED")
    from app.core.storage_codec import unpack_json

    rows = [tuple(r) for r in items]
    plan_by_frame = {
        str(frame): unpack_json(bytes(plan)) if isinstance(plan, (bytes, bytearray)) else dict(plan)
        for frame, plan in plans
    }
    plan_bytes, plan_sha = frames_plan_digest(plan_by_frame)
    return {
        "index": issue,
        "job_id": job_id,
        "compose_ms": compose_ms,
        "wall_ms": round(wall_ms, 1),
        "stage_ms": spans,
        "edition_items_sha256": edition_items_sha256(rows),
        "edition_items_rows": len(rows),
        "page_plan_bytes": plan_bytes,
        "page_plan_sha256": plan_sha,
    }


async def _drive(
    *,
    profile: uuid.UUID,
    user: uuid.UUID,
    slots: Sequence[str],
    perf_dir: Path,
    issue_cap: float,
    bench_now: datetime,
) -> list[dict[str, Any]]:
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app import db
    from app.config import load_settings
    from app.fetch.render import RenderService
    from app.services.instance_app import load_provider_apps
    from app.worker import register_plugins

    settings = load_settings()
    loaded, _failed = register_plugins(ROOT / "plugins", settings.plugins_dir)
    plugins = {plugin.manifest.id: plugin for plugin in loaded}
    engine = db.create_async_engine_from_settings(settings)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    render = RenderService()
    provider_apps = await load_provider_apps(session_factory, settings)
    try:
        measured: list[dict[str, Any]] = []
        for index, slot in enumerate(slots):
            job_id, wall_ms, worker_id = await _one_issue(
                session_factory=session_factory,
                settings=settings,
                plugins=plugins,
                profile=profile,
                user=user,
                slot=slot,
                perf_dir=perf_dir,
                issue_cap=issue_cap,
                render=render,
                provider_apps=provider_apps,
                bench_now=bench_now,
            )
            record = await _measure_issue(
                session_factory=session_factory,
                job_id=job_id,
                perf_dir=perf_dir,
                worker_id=worker_id,
                issue=index,
                wall_ms=wall_ms,
            )
            measured.append(record)
            print(
                f"[bench] {slot}: compose={record['compose_ms']:.0f} ms"
                f" items={record['edition_items_rows']}"
                f" page_plan={record['page_plan_bytes']} B",
                flush=True,
            )
        return measured
    finally:
        await engine.dispose()


def _git_commit() -> str:
    from harness.core import proc

    done = proc.run(("git", "rev-parse", "HEAD"), cwd=ROOT, timeout=10)
    return str(done.stdout).strip() if done.code == 0 else ""


def _machine() -> dict[str, Any]:
    """The machine this run is on: capacity profile, resolved `auto` width, cores.

    The `auto` worker knob asks for every core and the capacity profile's rung caps it, the same
    resolution xdist's `-n auto` gets (`harness/core/capacity_profile.py`). Recorded so a band can
    name the rung it was calibrated on; the bench itself composes one issue in one process.
    """
    from harness.core.capacity import nproc
    from harness.core.capacity_profile import load_profile

    profile = load_profile()
    cores = nproc()
    workers = resolve_workers(cores=cores, width=profile.width)
    return {"profile": profile.name, "workers": workers, "cores": cores}


def _freeze_command(pool: Path) -> str:
    command = "uv run python scripts/probes/compose_bench.py --freeze-pool"
    if pool != DEFAULT_POOL:
        command += f" --pool {pool}"
    return command


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="compose_bench.py",
        description="The compose bench: median compose ms over a frozen pool on a throwaway DB.",
    )
    parser.add_argument(
        "--freeze-pool",
        action="store_true",
        help="write the frozen pool from the dev DB (read-only) and exit",
    )
    parser.add_argument(
        "--pool",
        type=Path,
        default=None,
        help=f"frozen pool SQL (default: {DEFAULT_POOL.relative_to(ROOT)})",
    )
    parser.add_argument(
        "--profile",
        default=DEFAULT_PROFILE,
        help="profile UUID to freeze from / run (default: the 16-source dev paper)",
    )
    parser.add_argument(
        "--source-db",
        default=None,
        help="dev DB URL for --freeze-pool (default: $SOURCE_DB_URL or DATABASE_DIRECT_URL)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help=f"where <label>.json is written (default: {DEFAULT_OUT.relative_to(ROOT)})",
    )
    parser.add_argument("--label", default="run", help="name of this run's JSON (default: run)")
    parser.add_argument(
        "--n", type=int, default=MIN_N, help=f"measured issues (default {MIN_N}; <=0 refused)"
    )
    parser.add_argument(
        "--warmup", type=int, default=1, help="warm-up issues before measuring (default 1)"
    )
    parser.add_argument(
        "--record",
        action="store_true",
        help=f"also write the committed {DEFAULT_RECORD.relative_to(ROOT)}",
    )
    parser.add_argument("--record-path", type=Path, default=None, help="override the record path")
    parser.add_argument(
        "--keep", action="store_true", help="keep the scratch DB instead of dropping it"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate the pool and print the plan; create no database",
    )
    parser.add_argument(
        "--perf-dir",
        type=Path,
        default=DEFAULT_PERF_DIR,
        help=f"throwaway {TELEMETRY_DIR_ENV} (default: {DEFAULT_PERF_DIR})",
    )
    parser.add_argument(
        "--issue-cap",
        type=float,
        default=180.0,
        help="seconds one issue may take before the bench refuses (default 180)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(list(argv) if argv is not None else None)
    try:
        return _run(args)
    except Refusal as exc:
        print(f"compose-bench: exit 2 — NOT MEASURED: {exc}", file=sys.stderr)
        return 2


def _run(args: argparse.Namespace) -> int:
    pool: Path = args.pool or DEFAULT_POOL
    if args.freeze_pool:
        source = args.source_db or os.environ.get("SOURCE_DB_URL") or _database_url()
        counts = freeze_pool(pool=pool, profile=args.profile, source_db=source)
        print(
            f"froze pool: {pool} — {counts['sources']} sources, {counts['items']} items,"
            f" {counts['versions']} versions"
        )
        return 0
    if args.n < 1:
        raise Refusal(f"refusing: n={args.n} — nothing to measure")
    if args.record and args.n < MIN_N:
        raise Refusal(f"refusing to record: n={args.n} — a record needs at least {MIN_N} issues")
    if not pool.exists():
        raise Refusal(
            f"no frozen pool at {pool} — NOT MEASURED. Freeze one from the dev DB (read-only):"
            f" {_freeze_command(pool)}"
        )
    text = pool.read_text(encoding="utf-8")
    sha = pool_sha256(pool.read_bytes())
    snapshot = pool_snapshot_at(text)
    header = pool_header(text)
    meta = _pool_meta(
        snapshot.isoformat(),
        header.get("profile", args.profile),
        int(header.get("sources", "0")),
        int(header.get("items", "0")),
    )
    out_dir: Path = args.out or DEFAULT_OUT
    machine = _machine()
    if args.dry_run:
        print(f"pool: {pool}")
        print(f"pool_sha: {sha}")
        print(f"snapshot_at: {snapshot.isoformat()}")
        print(
            f"profile: {machine['profile']} · workers: {machine['workers']}"
            f" (auto of {machine['cores']} cores)"
        )
        print(
            f"plan: 1 scratch DB dailytea_bench_{os.getpid()}, migrate, seed, run"
            f" {args.warmup} warm-up + {args.n} issues (cap {args.issue_cap:g} s each)"
        )
        print(f"out: {out_dir / (args.label + '.json')}")
        if args.record:
            print(f"record: {args.record_path or DEFAULT_RECORD}")
        return 0

    base_url = _database_url()
    db_name = f"dailytea_bench_{os.getpid()}"
    scratch = _with_database(base_url, db_name)
    if scratch == base_url:
        raise Refusal("refusing to run against the source database")
    perf_dir: Path = args.perf_dir
    perf_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    # The recorder refuses a directory another user can read; a shared /tmp parent is fine, the
    # leaf is ours.
    perf_dir.chmod(0o700)
    started = time.monotonic()
    _create_db(base_url, db_name)
    try:
        os.environ["DATABASE_URL"] = scratch
        os.environ["DATABASE_DIRECT_URL"] = scratch
        os.environ[TELEMETRY_DIR_ENV] = str(perf_dir)
        _migrate(scratch, perf_dir)
        # Pin the composer's clock to the pool's live moment (its `snapshot_at`). The worker's
        # tick clock is the injected `now` everywhere in compose (`worker.py:220`), so no
        # wall-clock read moves the paper: two runs on different days print the same issue.
        bench_now = snapshot
        _seed_pool(scratch, text, snapshot, bench_now)
        profile_id, user_id = _profile_from_pool(scratch, text)
        slots = [f"bench-warmup-{i}" for i in range(args.warmup)]
        slots += [f"bench-{i}" for i in range(1, args.n + 1)]
        all_issues = asyncio.run(
            _drive(
                profile=profile_id,
                user=user_id,
                slots=slots,
                perf_dir=perf_dir,
                issue_cap=args.issue_cap,
                bench_now=bench_now,
            )
        )
        issues = all_issues[args.warmup :]
        summary = summarize(issues)
        wall_s = time.monotonic() - started
        commit = _git_commit()
        run_doc = {
            **summary,
            "schema": SCHEMA,
            "label": args.label,
            "commit": commit,
            "warmup": args.warmup,
            "pool_sha": sha,
            "pool": meta,
            **machine,
            "wall_s": round(wall_s, 3),
            "issues": all_issues,
        }
        out_dir.mkdir(parents=True, exist_ok=True)
        run_path = out_dir / f"{args.label}.json"
        run_path.write_text(
            json.dumps(run_doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        record_path: Path | None = None
        if args.record:
            record = build_record(
                summary,
                label=args.label,
                commit=commit,
                pool_sha=sha,
                pool=meta,
                warmup=args.warmup,
                **machine,
            )
            record_path = write_record(record, args.record_path)
        _print_summary(summary, run_path, record_path, meta, sha, wall_s, machine)
        return 0
    finally:
        if not args.keep:
            _drop_db(base_url, db_name)
        else:
            print(f"kept scratch DB {db_name}")


def _print_summary(
    summary: Mapping[str, Any],
    run_path: Path,
    record_path: Path | None,
    meta: Mapping[str, Any],
    sha: str,
    wall_s: float,
    machine: Mapping[str, Any],
) -> None:
    p50 = summary["compose_p50_ms"]
    print(f"compose p50: {p50:.0f} ms ({p50 / 1000.0:.2f} s) over {summary['n']} issues")
    print("per issue ms: " + " ".join(f"{ms:.0f}" for ms in summary["compose_ms"]))
    for stage, row in summary["families"].items():
        if row["measured"]:
            print(f"  {stage}: median {row['median_ms']:.0f} ms, share {row['share_pct']:.1f} %")
        else:
            print(f"  {stage}: NOT MEASURED — {row['why']}")
    items = summary["edition_items"]
    plan = summary["page_plan"]
    print(
        f"edition_items: sha256 {items['sha256'][:16]} ({items['rows']} rows);"
        f" page_plan normalized {plan['normalized_bytes']} B ({plan['sha256'][:16]})"
    )
    print(f"pool_sha: {sha[:16]} ({meta['sources']} sources, {meta['items']} items)")
    print(
        f"profile: {machine['profile']} · workers: {machine['workers']}"
        f" (auto of {machine['cores']} cores)"
    )
    print(f"wrote {run_path}")
    if record_path is not None:
        print(f"wrote {record_path}")
    print(f"wall: {wall_s:.0f} s")


if __name__ == "__main__":
    sys.exit(main())
