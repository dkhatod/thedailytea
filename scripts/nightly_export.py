"""Dev job: export the corpus reader's morning paper input and reel the newest days.

Read-only on the dev DB. Uses `harness-local/freeze/capture_day.py` in memory so
the bundle shape and projection stay in one place. A "day" is 05:30 in the
reader's morning timezone; the as-of cut is `fetched_at <= that instant`, which
matches the curated pool read (`repositories/editions.py:177-190`): latest
version per item, no time predicate. Generated files go to `corpus/nightly`; the
pinned `corpus/real` is never touched. Prints counts and file names only.

    uv run python scripts/nightly_export.py [--dry-run] [--no-reel] [--morning 2026-11-29]
    uv run python scripts/nightly_export.py [--engine PATH]

The reel warms pictures, then composes with the engine at `--engine` (or
`TDT_ENGINE_WORKTREE`, default `../integration`) and logs that worktree's HEAD.
The export itself is unchanged by the engine choice.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import psycopg

REPO = Path(__file__).resolve().parents[1]
PINNED = REPO / "harness-local" / "corpus" / "real"
NIGHTLY = REPO / "harness-local" / "corpus" / "nightly"
TOOL = REPO / "harness-local" / "freeze" / "capture_day.py"
PROFILE_FROM_CORPUS = PINNED / "watching-2026-11-15.json"
DEFAULT_ENGINE = REPO.parent / "integration"
REEL_OUT = REPO / "harness-local" / "evidence" / "edition-reel" / "nightly"
REVIEW_OUT = Path("/Users/dkat/Documents/cs/thedailytea/harness-local/evidence/morning-review")
REVIEW_WORDS = REPO / "backend" / "app" / "curated" / "styles" / "magazine" / "words.json"
CACHE = REPO / "harness-local" / "cache" / "edition-reel-pictures"
STATUS = NIGHTLY / "export-status.json"
READER = "dk0368"
TIMEZONE = ZoneInfo("America/New_York")
MORNING = time(5, 30)
FIRST_MORNING = date(2026, 11, 28)
DAY_FILE = re.compile(r"^day-(\d{4}-\d{2}-\d{2})\.json$")


def as_of(day: date) -> datetime:
    """The UTC instant of one local 05:30 morning."""
    return datetime.combine(day, MORNING, tzinfo=TIMEZONE).astimezone(UTC)


def engine_worktree(value: str | None, environ: dict[str, str]) -> Path:
    """The engine worktree: argument, then environment, then the integration default."""
    chosen = value or environ.get("TDT_ENGINE_WORKTREE")
    return Path(chosen).resolve() if chosen else DEFAULT_ENGINE


def capture_window(day: date) -> tuple[None, str, bool]:
    """The no-published-window tuple `capture_day.py` can serialize to JSON."""
    return None, as_of(day).isoformat(), False


def fetched_range(last: date) -> tuple[datetime, datetime]:
    """The full local days whose fetches count as ingest health."""
    start = datetime.combine(FIRST_MORNING - timedelta(days=1), time.min, tzinfo=TIMEZONE)
    end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=TIMEZONE)
    return start.astimezone(UTC), end.astimezone(UTC)


def last_morning(now: datetime | None = None) -> date:
    """The most recent 05:30 morning at or before now."""
    local = (now or datetime.now(UTC)).astimezone(TIMEZONE)
    return local.date() if local.time() >= MORNING else local.date() - timedelta(days=1)


def mornings_between(first: date, last: date) -> list[date]:
    """Inclusive local mornings from first to last."""
    days: list[date] = []
    current = first
    while current <= last:
        days.append(current)
        current += timedelta(days=1)
    return days


def pending_mornings(existing: Iterable[str], last: date) -> list[date]:
    """Mornings after the newest exported day, or after the ruling date."""
    exported = [date.fromisoformat(m.group(1)) for name in existing if (m := DAY_FILE.match(name))]
    first = max(exported) + timedelta(days=1) if exported else FIRST_MORNING
    return mornings_between(first, last)


def summarize_days(documents: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The status view of every exported day, newest first."""
    summaries = [
        {
            "morning": str(document["name"]).removeprefix("day-"),
            "as_of": document["window"]["end"],
            **document["counts"],
        }
        for document in documents
    ]
    return sorted(summaries, key=lambda entry: str(entry["morning"]), reverse=True)


def build_status(
    days: list[dict[str, Any]],
    fetched_at_by_day: dict[str, int],
    missing_days: list[str],
) -> dict[str, Any]:
    """One object of counts and alerts; no item text and no wall clock."""
    alerts = [
        {
            "kind": "ingest_empty",
            "code": "zero_fetched",
            "params": {"morning": day},
        }
        for day in sorted(
            set(missing_days)
            | {
                d
                for d, n in fetched_at_by_day.items()
                if n == 0 and date.fromisoformat(d) >= FIRST_MORNING
            }
        )
    ]
    return {
        "schema": 1,
        "name": "nightly-export",
        "reader": READER,
        "morning_timezone": str(TIMEZONE),
        "morning_local_time": MORNING.isoformat(),
        "pool_window": {
            "start": None,
            "end": "inclusive fetched_at <= local 05:30",
            "source": "backend/app/repositories/editions.py:177-190",
        },
        "days": days,
        "fetched_at_by_day": dict(sorted(fetched_at_by_day.items())),
        "missing_days": sorted(set(missing_days)),
        "alerts": alerts,
    }


def _database_url() -> str:
    match = re.search(r"^DATABASE_URL=(.+)$", (REPO / ".env").read_text(), re.M)
    if match is None:
        raise RuntimeError("DATABASE_URL is absent from .env")
    return match.group(1)


def _load_tool() -> Any:
    spec = importlib.util.spec_from_file_location("capture_day_nightly", TOOL)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load the capture tool at {TOOL}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class _AsOfConnection:
    """Inject the per-morning cut into the reused tool's parameter dict."""

    def __init__(self, connection: Any, instant: datetime) -> None:
        self._connection = connection
        self._instant = instant

    def __enter__(self) -> _AsOfConnection:
        self._connection.__enter__()
        self._connection.execute("SET TRANSACTION READ ONLY")
        return self

    def __exit__(self, *exc: object) -> Any:
        return self._connection.__exit__(*exc)

    def execute(self, statement: str, params: dict[str, Any]) -> Any:
        return self._connection.execute(statement, {**params, "asof": self._instant})


def stated_source_desks(conn: Any, *, user_id: str, profile_id: str) -> dict[str, str]:
    """The reader's stated source desks, scoped to his paper and his user."""
    rows = conn.execute(
        """
        SELECT s.id::text, ps.desk
          FROM profile_sources ps
          JOIN sources s ON s.id = ps.source_id AND s.user_id = ps.user_id
         WHERE ps.profile_id = %(profile)s AND s.user_id = %(user)s
           AND ps.desk IS NOT NULL
        """,
        {"user": user_id, "profile": profile_id},
    ).fetchall()
    return {str(row[0]): str(row[1]) for row in rows if str(row[1] or "").strip()}


def _capture(tool: Any, day: date, source_desks: Mapping[str, str]) -> dict[str, Any]:
    """Capture one as-of morning with the proven tool's shape and projection.

    The station must not guess desks: the export writes the reader's stated map
    into the day file beside the items it captured.
    """
    instant = as_of(day)
    name = f"day-{day.isoformat()}"
    tool.OUT = NIGHTLY
    tool.WINDOWS = {name: capture_window(day)}
    tool.SQL_LIVE = tool.SQL.replace(
        " AND v.published_at >= %(start)s AND v.published_at < %(end)s",
        " AND v.fetched_at <= %(asof)s",
    )
    connect = tool.psycopg.connect
    tool.psycopg.connect = lambda *a, **kw: _AsOfConnection(connect(*a, **kw), instant)
    try:
        tool.main([name])
    finally:
        tool.psycopg.connect = connect
    path = NIGHTLY / f"{name}.json"
    document = json.loads(path.read_text())
    document["source_desks"] = dict(source_desks)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    return dict(document["counts"])


def _fetched_counts(conn: Any, *, user_id: str, profile_id: str, last: date) -> dict[str, int]:
    """Versions fetched per local day, scoped to the corpus reader's profile."""
    start, end = fetched_range(last)
    rows = conn.execute(
        """
        SELECT (v.fetched_at AT TIME ZONE 'America/New_York')::date::text AS day,
               count(*) AS versions
          FROM item_versions v
          JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id
          JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id
          JOIN profile_sources ps ON ps.source_id = i.source_id AND ps.profile_id = %(profile)s
         WHERE i.user_id = %(user)s
           AND v.fetched_at >= %(start)s AND v.fetched_at < %(end)s
         GROUP BY 1
        """,
        {"user": user_id, "profile": profile_id, "start": start, "end": end},
    ).fetchall()
    counts = {str(row[0]): int(row[1]) for row in rows}
    days = mornings_between(FIRST_MORNING - timedelta(days=1), last)
    return {day.isoformat(): counts.get(day.isoformat(), 0) for day in days}


def _engine_sha(engine: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],  # noqa: S607 - git is on PATH
        cwd=engine,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def _load_reel(engine: Path) -> Any:
    """Import the chosen engine's reel so its backend, style and shooter are used."""
    path = engine / "scripts" / "edition_reel" / "reel.py"
    if not path.is_file():
        raise RuntimeError(f"no edition reel at {path}")
    spec = importlib.util.spec_from_file_location("engine_edition_reel", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load the engine reel at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_review() -> Any:
    """Import the review builder from this tree, once, with its sibling module visible."""
    folder = REPO / "scripts" / "morning_review"
    path = folder / "build.py"
    if not path.is_file():
        raise RuntimeError(f"no morning review builder at {path}")
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    spec = importlib.util.spec_from_file_location("morning_review_build", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load the review builder at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def review_morning(day_stem: str) -> str:
    """The ISO morning a reel day stem names (day-2026-11-30 -> 2026-11-30)."""
    return date.fromisoformat(day_stem.removeprefix("day-")).isoformat()


def _run_reel(engine: Path) -> int:
    exported = sorted(
        (path.stem for path in NIGHTLY.glob("day-*.json") if DAY_FILE.match(path.name)),
        reverse=True,
    )[:3]
    if not exported:
        print("reel skipped: no exported days")
        return 0
    print(f"engine: {_engine_sha(engine)} at {engine}")
    reel = _load_reel(engine)
    args = argparse.Namespace(
        out=str(REEL_OUT),
        previous=None,
        corpus=str(NIGHTLY),
        measured=str(PINNED.parent / "measured"),
        cache=str(CACHE),
        ledger=str(REPO / "harness-local" / "agent-workflow" / "evidence" / "taste-ledger"),
        days=",".join(exported),
        workers=2,
        port=os.environ.get("PREVIEW_PORT", "4693"),
        id=f"nightly-{exported[0]}",
        allow_missing_pictures=True,
    )
    CACHE.mkdir(parents=True, exist_ok=True)
    reel.warm(args)
    reel.run(args)
    review = _load_review()
    built = review.build(
        review_morning(exported[0]), REEL_OUT, REVIEW_OUT, json.loads(REVIEW_WORDS.read_text())
    )
    print(f"review: {built.interactive} ({len(built.spreads)} spreads)")
    return len(exported)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-reel", action="store_true")
    parser.add_argument("--morning", type=date.fromisoformat)
    parser.add_argument("--engine", help="engine worktree; overrides TDT_ENGINE_WORKTREE")
    args = parser.parse_args(argv)

    profile_id = json.loads(PROFILE_FROM_CORPUS.read_text())["profile_id"]
    url = _database_url()
    with psycopg.connect(url, connect_timeout=10) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        row = conn.execute(
            "SELECT id::text FROM users WHERE username = %(reader)s", {"reader": READER}
        ).fetchone()
        if row is None:
            raise RuntimeError(f"no corpus reader named {READER}")
        user_id = row[0]
        last = args.morning or last_morning()
        pending = pending_mornings([path.name for path in NIGHTLY.glob("*.json")], last)
        if args.dry_run:
            print(f"dry run: {[day.isoformat() for day in pending]} through {last.isoformat()}")
            return 0
        fetched = _fetched_counts(conn, user_id=user_id, profile_id=profile_id, last=last)
        desks = stated_source_desks(conn, user_id=user_id, profile_id=profile_id)

    os.environ["DATABASE_URL"] = url
    os.environ["DKT_USER_ID"] = user_id
    os.environ["DKT_PROFILE_ID"] = profile_id
    tool = _load_tool()
    missing: list[str] = []
    for day in pending:
        counts = _capture(tool, day, desks)
        path = NIGHTLY / f"day-{day.isoformat()}.json"
        if counts["items"] == 0:
            path.unlink()
            missing.append(day.isoformat())
            print(f"{day.isoformat()}: no paper input; no file written")
            continue
        print(f"{day.isoformat()}: {counts['items']} items -> {path.name}")

    documents = [json.loads(path.read_text()) for path in NIGHTLY.glob("day-*.json")]
    days = summarize_days(documents)
    status = build_status(days, fetched, missing)
    temporary = STATUS.with_name(STATUS.name + ".tmp")
    temporary.write_text(json.dumps(status, sort_keys=True, ensure_ascii=False) + "\n")
    temporary.replace(STATUS)
    print(
        f"status: {len(days)} exported, {len(missing)} empty, "
        f"{sum(fetched.values())} fetched versions -> {STATUS.name}"
    )
    if not args.no_reel:
        engine = engine_worktree(args.engine, dict(os.environ))
        print(f"reel: {_run_reel(engine)} newest exported days at {engine.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
