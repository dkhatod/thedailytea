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

The morning composes twice when it can: a plan must exist before the pictures it prints can be
measured, and the judge can only see pixels once they are measured (`scripts/measure_printed.py`).
A measure that declines does not cost the reader his paper: the first compose is the page, and the
page says so (`scripts/morning_review/nightly.py`).

A database that is not answering yet (a DNS or network outage at 05:30) is waited for with
backoff for about twenty minutes. After that the paper is composed from the days already exported,
and the page states that too.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time as clock
from collections.abc import Iterable, Iterator, Mapping
from datetime import (
    UTC,
    date,
    datetime,
    time,
    timedelta,
)
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import psycopg

REPO = Path(__file__).resolve().parents[1]

# The export reads the engine's own policy rows and scan (`facts/predates.py`), so the status
# names exactly what the engine running beside it would re-fetch. This is this tree's backend:
# the reel's compose happens in `--engine`, but a policy is data, and both hosts read the one
# copy that sits beside the command.
for beside in (REPO / "backend", REPO / "scripts"):
    if str(beside) not in sys.path:
        sys.path.insert(0, str(beside))

from curated_store import clocks as version_clocks  # noqa: E402  # pyrefly: ignore[missing-import]
from curated_store import database_url  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.facts.predates import Stored, load_policy, pending  # noqa: E402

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
#: How long a morning waits for a database that is not answering: the waits, in seconds, between
#: attempts (~20 minutes with the 10 s connect timeout). A wait is stated, never silent.
RETRY_SCHEDULE: tuple[int, ...] = (5, 10, 20, 40, 80, 160, 300, 300, 300)
#: What one morning may spend measuring the pictures its paper prints (24 requests, 2.8 s, 922 MB
#: measured on the 1 December day). A run that would pass one of these writes nothing.
MEASURE_REQUESTS = 120
#: How many of each printed item's own pictures the measure step reads (D161: the accent reads
#: the story's photography). Bounded here, and by the request ceiling above.
MEASURE_PICTURES = 3
MEASURE_BYTES = 40_000_000
#: One day composes at a time: two composers beside the shooter took the tree to 1.3 GB on the
#: 1 December dry run, and a morning has no reason to be quick at that price.
WORKERS = 1
#: What a night's status may say about itself; the page prints it (`morning_review/nightly.py`).
USER_IN_ERROR = re.compile(r"://[^/@\s]*@")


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
    absent: Iterable[Any] = (),
) -> dict[str, Any]:
    """One object of counts and alerts; no item text and no wall clock.

    `absent` is what the stored versions predate (`facts/predates.py`, G19): a field the plugin
    began asking for after a version was stored is absent from it for ever, and the status
    states it as one `{kind, code, params}` alert per field — the paper's blank always has a
    stated cause.
    """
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
    alerts += [
        {"kind": reason.kind, "code": reason.code, "params": dict(reason.params)}
        for reason in absent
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
    return database_url(REPO / ".env")


def predated(documents: Iterable[dict[str, Any]], *, clock_map: Mapping[str, Any]) -> list[Any]:
    """The fields the stored versions in these days predate, one reason per field (G19).

    One scan over every version the days hold, deduplicated by version: the store is the
    subject, not a day, so a version two days share is counted once.
    """
    versions: dict[str, Any] = {}
    for document in documents:
        for item in document.get("items") or []:
            version_id = str(item.get("version_id") or "")
            if not version_id or version_id in versions:
                continue
            versions[version_id] = Stored(
                plugin=str(item.get("plugin") or ""),
                item_id=str(item.get("item_id") or ""),
                version_id=version_id,
                fetched_at=clock_map.get(version_id),
                payload=item.get("payload") or {},
            )
    return list(pending(versions.values(), load_policy()).findings)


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


#: How many missing pictures the morning states by name before it says "and N more".
NAMED_MISSING = 8


def _picture_sources(node: Any) -> Iterator[dict[str, Any]]:
    """Every picture primitive in one page's whole tree, at any depth.

    A picture may sit inside a block's own children (`primitives[].children`), where a scan of
    `page.primitives` never saw it: it printed and was neither warmed nor counted (NX2).
    """
    if isinstance(node, list):
        for one in node:
            yield from _picture_sources(one)
        return
    if not isinstance(node, dict):
        return
    src = node.get("src")
    if isinstance(src, str) and src.startswith(("http://", "https://")):
        yield node
    for value in node.values():
        if isinstance(value, (list, dict)):
            yield from _picture_sources(value)


def _warm_causes(cache: Path) -> dict[str, str]:
    """The cause each cached-failed picture address was given by the last warm, by hash prefix."""
    manifest = cache / "warm-manifest.json"
    if not manifest.is_file():
        return {}
    try:
        document = json.loads(manifest.read_text())
    except (OSError, ValueError):
        return {}
    causes: dict[str, str] = {}
    for failure in document.get("failures") or ():
        if isinstance(failure, dict) and failure.get("id") and failure.get("cause"):
            causes[str(failure["id"])] = str(failure["cause"])
    return causes


def warm_summary(cache: Path) -> dict[str, Any]:
    """What the last warm fetched and what it could not, with one cause per picture address.

    A cache that is one picture short says so here, by hash prefix and cause, long before the
    shoot turns it into an empty frame: the manifest is the warm's own record, not a guess.
    """
    manifest = cache / "warm-manifest.json"
    if not manifest.is_file():
        return {"stated": False}
    try:
        document = json.loads(manifest.read_text())
    except (OSError, ValueError):
        return {"stated": False}
    failures = [
        {"id": str(one.get("id") or ""), "cause": str(one.get("cause") or "")}
        for one in document.get("failures") or ()
        if isinstance(one, dict)
    ]
    return {
        "stated": True,
        "urls": int(document.get("urls") or 0),
        "fetched": int(document.get("fetched") or 0),
        "reused": int(document.get("reused") or 0),
        "failed": len(failures),
        "causes": failures[:NAMED_MISSING],
    }


def _day_names(corpus: Path, day: str) -> dict[str, tuple[str, str]]:
    """Each item's (title, desk) that day: a missing picture is named in the words it prints.

    The title is the corpus item's; the desk is the editor's own statement
    (`bundle["editorial"]["desks"]`), never the page's shape word — a page that continues an
    article states `section: article`, and "The real reason (article)" names the layout, not
    the desk (NX2).
    """
    path = corpus / f"{day}.json"
    if not path.is_file():
        return {}
    try:
        document = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    names: dict[str, tuple[str, str]] = {}
    for item in document.get("items") or ():
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("item_id") or "")
        if item_id:
            names[item_id] = (str(item.get("title") or "").strip(), "")
    return names


def _readable(title: str, desk: str, item: str) -> str:
    """One missing picture's name: its story's title and desk, or the id the plan states.

    One writer for the words: the morning's sentence and the spread's mark both print this.
    """
    if title:
        return f"{title} ({desk.replace('_', ' ').capitalize()})" if desk else title
    if item not in ("?", ""):
        return item
    return "a picture the plan does not name"


def _desk_of(reel_dir: Path, day: str) -> dict[str, str]:
    """Every item id the editor placed under a desk, by the desk's own id."""
    bundle = reel_dir / f"{day}.json"
    if not bundle.is_file():
        return {}
    try:
        document = json.loads(bundle.read_text())
    except (OSError, ValueError):
        return {}
    editorial = document.get("editorial") or {}
    desks: dict[str, str] = {}
    for desk in editorial.get("desks") or ():
        if not isinstance(desk, dict):
            continue
        desk_id = str(desk.get("desk_id") or "")
        for item_id in desk.get("item_ids") or ():
            desks[str(item_id)] = desk_id
    return desks


def _series_names(corpus: Path, day: str) -> dict[str, str]:
    """A show's own title by its source series id, for an entry id that names no item."""
    path = corpus / f"{day}.json"
    if not path.is_file():
        return {}
    try:
        document = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    titles: dict[str, str] = {}
    for item in document.get("items") or ():
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").split("?")[0]
        for part in url.split("/"):
            if part.isdigit():
                titles[f"anilist:{part}"] = str(item.get("title") or "").strip()
                break
    return titles


def printed_pictures(
    reel_dir: Path,
    days: Iterable[str],
    cache: Path = CACHE,
    *,
    corpus: Path | None = None,
) -> dict[str, Any]:
    """What the shoot drew, and which printed pictures were not in the warm cache.

    The shooter serves a picture from the cache by the hash of its address
    (`scripts/edition_reel/pictures.mjs`), and it aborts one it does not hold. So the question
    "did the owner judge an empty frame?" is answerable without a browser: every picture
    primitive in the plans the shoot draws — at any depth of the block tree — hashed, against
    the cache's files. A missing picture is named by its story's title and desk, and with the
    cause the warm gave it (`warm-manifest.json`), never by a uuid (NX2).

    Gate NX1: 1 Dec's 05:30 review carried 24 picture draws it could not show (12 per frame of
    three nights) and said nothing. This is the number that says it.
    """
    cached = {path.stem for path in cache.iterdir() if path.is_file()} if cache.is_dir() else set()
    causes = _warm_causes(cache)
    draws = 0
    pages: dict[str, list[dict[str, str]]] = {}
    named: list[str] = []
    for day in days:
        day_names = _day_names(corpus or NIGHTLY, day)
        desks = _desk_of(reel_dir, day)
        series = _series_names(corpus or NIGHTLY, day)
        for frame in ("a4", "phone"):
            plan_path = reel_dir / f"{day}-{frame}.json"
            if not plan_path.is_file():
                continue
            plan = json.loads(plan_path.read_text())
            for page in plan.get("pages") or ():
                desk = str(page.get("desk") or "").strip()
                for primitive in _picture_sources(page.get("primitives") or []):
                    src = str(primitive.get("src") or "")
                    draws += 1
                    digest = hashlib.sha256(src.encode()).hexdigest()
                    if digest in cached:
                        continue
                    item = str(primitive.get("picture_item_id") or primitive.get("item_id") or "?")
                    title, _ = day_names.get(item, ("", ""))
                    if not title:
                        title = series.get(":".join(item.split(":")[:2]), "")
                    item_desk = desks.get(item, "")
                    row = {
                        "item": item,
                        "title": title,
                        "desk": item_desk or desk,
                        "name": _readable(title, item_desk or desk, item),
                        "cause": causes.get(digest[:16], "not-warmed"),
                    }
                    key = f"{frame}:{page.get('n')}"
                    pages.setdefault(key, [])
                    if all(one["item"] != item for one in pages[key]):
                        pages[key].append(row)
                    if item not in named:
                        named.append(item)
    missing = sum(len(items) for items in pages.values())
    # The morning names a picture the way the page names its story: title and desk, never a uuid.
    labels: dict[str, str] = {}
    for rows in pages.values():
        for one in rows:
            labels.setdefault(one["item"], one["name"])
    ordered = [labels.get(item, item) for item in named]
    return {
        "draws": draws,
        "missing": missing,
        "pages": pages,
        "items": named[:NAMED_MISSING],
        "named": ordered[:NAMED_MISSING],
        "more": max(0, len(named) - NAMED_MISSING),
    }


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


def connect_with_retry(
    url: str,
    *,
    schedule: Iterable[int] = RETRY_SCHEDULE,
    connect: Any = None,
    pause: Any = None,
) -> tuple[Any | None, dict[str, Any]]:
    """A database connection, waiting out an outage; the waits and the outcome are stated.

    A DNS or network failure at 05:30 is not a reason to print no paper: the job waits, and after
    the schedule it composes from the days already exported and says so on the page. The error
    this states is the driver's first line, with any address credentials removed.
    """
    driver = connect or psycopg.connect
    sleeper = pause or clock.sleep
    started = clock.monotonic()
    attempts = 0
    last: Exception | None = None
    for wait in (0, *schedule):
        if wait:
            print(f"database: waiting {wait}s before attempt {attempts + 1}")
            sleeper(wait)
        attempts += 1
        try:
            connection = driver(url, connect_timeout=10)
        except psycopg.Error as error:
            last = error
            print(f"database: attempt {attempts} failed ({brief_error(error)})")
            continue
        return connection, {
            "attempts": attempts,
            "waited_seconds": round(clock.monotonic() - started, 1),
            "answered": True,
        }
    return None, {
        "attempts": attempts,
        "waited_seconds": round(clock.monotonic() - started, 1),
        "answered": False,
        "error": brief_error(last),
    }


def brief_error(error: BaseException | None) -> str:
    """One clause about what failed: the first line, no address, no credentials, no stack."""
    if error is None:
        return "no reason stated"
    text = str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
    text = USER_IN_ERROR.sub("://", text)
    return text[:160]


def _load_script(path: Path, name: str) -> Any:
    """One of the engine's own scripts, imported so the engine version is the one that runs."""
    if not path.is_file():
        raise RuntimeError(f"no script at {path}")
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def measure_printed(
    engine: Path,
    day: str,
    *,
    plan: Path,
    corpus: Path,
    out: Path,
    max_requests: int,
    max_bytes: int,
) -> dict[str, Any]:
    """Measure the pictures the day's plan prints, in the engine's own process.

    The measurement is the one tool (`scripts/measure_printed.py` in the engine worktree, so the
    budgets and the overlay's name come from the engine that composed the plan). It runs as its
    own process on purpose: the pass imports the picture desk and its subject model, and that
    resident memory must not sit beside the second compose (the dry run reached 1.2 GB when it
    did). A refusal is stated, never raised: a morning without measured pictures still prints a
    paper, and the page says which pass it is.
    """
    started = clock.monotonic()
    script = engine / "scripts" / "measure_printed.py"
    command = [
        sys.executable,
        str(script),
        "--day",
        day,
        "--plan",
        str(plan),
        "--corpus",
        str(corpus),
        "--out",
        str(out),
        "--max-requests",
        str(max_requests),
        "--max-bytes",
        str(max_bytes),
        "--pictures-per-item",
        str(MEASURE_PICTURES),
        "--replace",
        "--json",
    ]
    try:
        # A fixed argv built here, from the engine path the job chose: nothing is parsed.
        finished = subprocess.run(command, capture_output=True, text=True, cwd=str(engine))  # noqa: S603
    except OSError as refusal:
        return {"ok": False, "error": brief_error(refusal), "seconds": _elapsed(started)}
    stated = _stated_json(finished.stdout)
    if finished.returncode != 0 or not stated.get("ok"):
        reason = str(stated.get("error") or "") or _last_line(finished.stderr) or "no reason stated"
        return {"ok": False, "error": reason[:160], "seconds": _elapsed(started)}
    return {
        "ok": True,
        "pictures": int(stated.get("pictures") or 0),
        "requests": int(stated.get("requests") or 0),
        "seconds": float(stated.get("seconds") or _elapsed(started)),
        "overlay": str(stated.get("overlay") or ""),
        "stale": stated.get("stale") or None,
    }


def _elapsed(started: float) -> float:
    """Seconds since a step started, rounded for a page."""
    return round(clock.monotonic() - started, 1)


def _stated_json(stdout: str) -> dict[str, Any]:
    """The last JSON object a tool printed, or an empty answer (a tool may print more)."""
    for line in reversed(stdout.strip().splitlines()):
        try:
            found = json.loads(line)
        except ValueError:
            continue
        if isinstance(found, dict):
            return found
    return {}


def _last_line(text: str) -> str:
    """The last meaningful line of a tool's error output, without credentials."""
    lines = [line.strip() for line in (text or "").strip().splitlines() if line.strip()]
    return USER_IN_ERROR.sub("://", lines[-1]) if lines else ""


def _run_reel(
    engine: Path,
    *,
    reel_out: Path = REEL_OUT,
    review_out: Path = REVIEW_OUT,
    measure: bool = True,
    night: dict[str, Any] | None = None,
) -> int:
    """Reel the newest days, measure the printed pictures, compose again, build the review."""
    exported = sorted(
        (path.stem for path in NIGHTLY.glob("day-*.json") if DAY_FILE.match(path.name)),
        reverse=True,
    )[:3]
    if not exported:
        print("reel skipped: no exported days")
        return 0
    status: dict[str, Any] = {} if night is None else night
    sha = _engine_sha(engine)
    status["engine"] = {"sha": sha, "worktree": str(engine)}
    print(f"engine: {sha} at {engine}")
    reel = _load_reel(engine)
    args = argparse.Namespace(
        out=str(reel_out),
        previous=None,
        corpus=str(NIGHTLY),
        measured=str(PINNED.parent / "measured"),
        cache=str(CACHE),
        ledger=str(REPO / "harness-local" / "agent-workflow" / "evidence" / "taste-ledger"),
        days=",".join(exported),
        workers=WORKERS,
        port=os.environ.get("PREVIEW_PORT", "4693"),
        id=f"nightly-{exported[0]}",
        allow_missing_pictures=True,
        # ADR-0117: an edition invariant that cannot be reconciled is a finding in the morning,
        # never a 05:30 without a paper. Tests and dev keep the strict default.
        strict=False,
    )
    CACHE.mkdir(parents=True, exist_ok=True)
    # The picture cache is filled from the paper that is about to be shot, never from an earlier
    # one: a compose after the warm (the measured overlay's pass) states pictures nobody fetched
    # (NX2). So warm, shoot; measure; warm, shoot.
    reel.warm(args)
    status["warm"] = warm_summary(CACHE)
    reel.run(args)
    status["compose"] = {"passes": 1}
    morning = review_morning(exported[0])
    status["morning"] = morning
    if measure:
        status["measure"] = measure_printed(
            engine,
            exported[0],
            plan=reel_out / f"{exported[0]}-a4.json",
            corpus=PINNED.parent,
            out=PINNED.parent / "measured",
            max_requests=MEASURE_REQUESTS,
            max_bytes=MEASURE_BYTES,
        )
        print(f"measure: {status['measure']}")
        if status["measure"].get("ok"):
            # The overlay moved the compose key, so this pass composes the paper from the measured
            # pictures; the shoot follows it, so the page shows the paper that was judged. The
            # warmer runs first for the same reason as above: this is a different paper.
            reel.warm(args)
            status["warm"] = warm_summary(CACHE)
            reel.run(args)
            status["compose"] = {"passes": 2}
    else:
        status["measure"] = {"ok": False, "error": "not run (--no-measure)"}
    # The pictures the shoot could not show: a named count, never a silent empty frame (NX1).
    status["pictures"] = printed_pictures(reel_out, exported[:3])
    print(f"pictures: {status['pictures']['draws']} drawn, {status['pictures']['missing']} missing")
    review = _load_review()
    built = review.build(
        morning, reel_out, review_out, json.loads(REVIEW_WORDS.read_text()), status
    )
    print(f"review: {built.interactive} ({len(built.spreads)} spreads)")
    return len(exported)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-reel", action="store_true")
    parser.add_argument("--morning", type=date.fromisoformat)
    parser.add_argument("--engine", help="engine worktree; overrides TDT_ENGINE_WORKTREE")
    parser.add_argument(
        "--reel-out", type=Path, default=None, help="where the reel writes (a lane's dry run)"
    )
    parser.add_argument(
        "--review-out", type=Path, default=None, help="where the morning page writes"
    )
    parser.add_argument(
        "--no-measure", action="store_true", help="compose once, without measuring pictures"
    )
    parser.add_argument(
        "--retry-schedule",
        default=None,
        help="comma list of waits in seconds, for a dry run that must not wait twenty minutes",
    )
    args = parser.parse_args(argv)
    schedule = (
        tuple(int(part) for part in args.retry_schedule.split(",") if part.strip())
        if args.retry_schedule
        else RETRY_SCHEDULE
    )

    profile_id = json.loads(PROFILE_FROM_CORPUS.read_text())["profile_id"]
    url = _database_url()
    night: dict[str, Any] = {}
    connection, night["database"] = connect_with_retry(url, schedule=schedule)
    fetched: dict[str, int] = {}
    desks: dict[str, str] = {}
    missing: list[str] = []
    if connection is not None:
        with connection as conn:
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
        for day in pending:
            counts = _capture(tool, day, desks)
            path = NIGHTLY / f"day-{day.isoformat()}.json"
            if counts["items"] == 0:
                path.unlink()
                missing.append(day.isoformat())
                print(f"{day.isoformat()}: no paper input; no file written")
                continue
            print(f"{day.isoformat()}: {counts['items']} items -> {path.name}")
    else:
        print(
            "database: no connection after the retries; the paper reels the days already exported"
        )

    documents = [json.loads(path.read_text()) for path in NIGHTLY.glob("day-*.json")]
    days = summarize_days(documents)
    # The fields these stored versions predate (G19): stated in the status, never repaired here.
    # This job is read-only on the store, so the repair is `scripts/refetch_predating.py` beside
    # it — one policy, one scan, two hosts.
    absent: list[Any] = []
    clock_map = version_clocks(
        [
            str(item.get("version_id"))
            for document in documents
            for item in document.get("items") or []
        ]
    )
    if clock_map is None:
        print("predates: the store stated no clock, so no field is called predating")
    else:
        absent = predated(documents, clock_map=clock_map)
        for reason in absent:
            print(f"predates: {reason.code} {json.dumps(reason.params, ensure_ascii=False)}")
    status = build_status(days, fetched, missing, absent)
    temporary = STATUS.with_name(STATUS.name + ".tmp")
    temporary.write_text(json.dumps(status, sort_keys=True, ensure_ascii=False) + "\n")
    temporary.replace(STATUS)
    print(
        f"status: {len(days)} exported, {len(missing)} empty, "
        f"{sum(fetched.values())} fetched versions -> {STATUS.name}"
    )
    if not args.no_reel:
        engine = engine_worktree(args.engine, dict(os.environ))
        reeled = _run_reel(
            engine,
            reel_out=args.reel_out or REEL_OUT,
            review_out=args.review_out or REVIEW_OUT,
            measure=not args.no_measure,
            night=night,
        )
        print(f"reel: {reeled} newest exported days at {engine.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
