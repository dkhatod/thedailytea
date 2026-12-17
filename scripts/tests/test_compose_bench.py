"""Falsifiers for the compose bench (`scripts/probes/compose_bench.py`, `make bench`).

The bench is a timer: its answer is a median and an equality claim, and every way it can lie is
cheap to test without a database. These tests pin the four rules the design names — median not
mean, a 5 % band, n >= 5 to record, a pool with a snapshot — plus the record's shape, the
`edition_items` hash, the normalised `page_plan` (edition id and cut ids never leak into equality)
and the re-date arithmetic. The one real run is the command's own proof, never a fixture here.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))
sys.path.insert(0, str(ROOT))

import compose_bench as bench  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_bench_pool as bench_pool  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_bench_summary as bench_summary  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

POOL_HEADER = (
    "-- tdt-bench-pool v1\n"
    "-- snapshot_at: 2026-12-17T00:00:00+00:00\n"
    "-- profile: 8eb9da88-e051-4c0b-bf82-b9bbfbd8ad2a\n"
    "-- sources: 16\n"
    "-- items: 726\n"
)


def _pool(tmp_path: Path, text: str = POOL_HEADER + "BEGIN;\nCOMMIT;\n") -> Path:
    path = tmp_path / "pool.sql"
    path.write_text(text, encoding="utf-8")
    return path


def _issue(
    index: int,
    compose_ms: float,
    *,
    stage_ms: dict[str, float] | None = None,
    items_sha: str = "a" * 64,
    items_rows: int = 73,
    plan_bytes: int = 4096,
    plan_sha: str = "b" * 64,
) -> dict[str, Any]:
    return {
        "index": index,
        "compose_ms": compose_ms,
        "stage_ms": dict(stage_ms or {}),
        "edition_items_sha256": items_sha,
        "edition_items_rows": items_rows,
        "page_plan_bytes": plan_bytes,
        "page_plan_sha256": plan_sha,
    }


def _summary(issues: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return bench_summary.summarize(
        issues
        or [
            _issue(1, 47000.0),
            _issue(2, 46000.0),
            _issue(3, 48000.0),
            _issue(4, 46500.0),
            _issue(5, 47500.0),
        ]
    )


# ------------------------------------------------------------------- the median and the band


def test_the_median_is_the_middle_and_never_the_mean() -> None:
    """One 90 ms outlier on 4 fast issues would make a mean report 60 % regression and a median
    the truth; the design names median because compose flaps on a shared laptop."""
    assert bench_summary.median([5, 1, 3, 2, 4]) == 3
    assert bench_summary.median([1, 2, 3, 4]) == 2.5
    assert bench_summary.median([10.0, 20.0, 90.0, 95.0, 100.0]) == 90.0
    with pytest.raises(bench_summary.Refusal):
        bench_summary.median([])


def test_the_five_percent_band_holds_the_edge_and_names_the_delta() -> None:
    """A raised median is inside the band up to +5 % and outside at 5 % plus a millisecond; the
    report has to say which and by how much, so a lane reading it never rounds by eye."""
    band = bench_summary.band(1050.0, 1000.0)
    assert band["within"] is True and band["delta_pct"] == pytest.approx(5.0)
    assert band["band_pct"] == 5.0
    assert bench_summary.band(1051.0, 1000.0)["within"] is False
    assert bench_summary.band(950.0, 1000.0)["within"] is True
    assert bench_summary.band(949.0, 1000.0)["within"] is False
    assert bench_summary.band(0.0, 0.0)["within"] is True


# ------------------------------------------------------------------------- the summariser


def test_the_summariser_takes_the_median_and_names_every_family() -> None:
    """All eight family rows always appear; a tree with no family stage says so, never invents a
    zero. The measured rows are medians with a share of the compose median."""
    summary = bench_summary.summarize(
        [
            _issue(1, 40000.0, stage_ms={"compose.templates": 19000.0}),
            _issue(2, 50000.0, stage_ms={"compose.templates": 24000.0}),
            _issue(3, 48000.0, stage_ms={"compose.templates": 22000.0}),
            _issue(4, 46000.0, stage_ms={"compose.templates": 23000.0}),
            _issue(5, 47000.0, stage_ms={"compose.templates": 21000.0}),
        ]
    )
    assert summary["n"] == 5
    assert summary["compose_p50_ms"] == 47000.0
    assert summary["compose_ms"] == [40000.0, 50000.0, 48000.0, 46000.0, 47000.0]
    assert set(summary["families"]) == set(bench_summary.FAMILY_STAGES)
    templates = summary["families"]["compose.templates"]
    assert templates["measured"] is True
    assert templates["median_ms"] == 22000.0
    # 100 x family median / compose median, one decimal: the report's own arithmetic
    # (`reports_sql/families.py`: `round(100.0 * st.median_ms / nullif(m.median_ms, 0), 1)`).
    assert templates["share_pct"] == 46.8
    assert "share" not in templates, "one key for the share, in percent, as the report prints it"
    for stage in bench_summary.FAMILY_STAGES:
        row = summary["families"][stage]
        if stage != "compose.templates":
            assert row["measured"] is False
            assert "no `compose.facts` span" not in row["why"] or stage == "compose.facts"
            assert row["why"], "an unmeasured family says why, never a zero"
            assert "share_pct" not in row and "median_ms" not in row


def test_a_family_missing_from_one_issue_is_not_measured() -> None:
    """A share from 4 of 5 issues is a different denominator; the row says how many it saw."""
    issues = [_issue(i, 47000.0 + i, stage_ms={"compose.facts": 2000.0}) for i in range(1, 5)]
    issues.append(_issue(5, 47000.0))
    row = bench_summary.summarize(issues)["families"]["compose.facts"]
    assert row["measured"] is False
    assert "4 of 5" in row["why"]


def test_no_family_span_at_all_is_measured_false_never_a_zero_share() -> None:
    """The tree that records no `compose.<family>` stage (lane A absent) must not read as eight
    families at 0 %: no stage, no share — every row `measured: false` with its reason."""
    families = _summary()["families"]
    assert set(families) == set(bench_summary.FAMILY_STAGES)
    assert all(row["measured"] is False for row in families.values())
    assert all("share_pct" not in row for row in families.values())
    assert all("no `compose." in row["why"] for row in families.values())


def test_the_auto_worker_knob_resolves_through_the_capacity_profile_rung() -> None:
    """The knob is `auto` (every core); the profile's rung caps it, and a rung that names no
    width (`ci`) caps nothing. The record carries the resolved width, never the word `auto`."""
    assert bench_summary.resolve_workers(cores=18, width=2) == 2
    assert bench_summary.resolve_workers(cores=2, width=2) == 2
    assert bench_summary.resolve_workers(cores=18, width=None) == 18
    assert bench_summary.resolve_workers(cores=18, width=4) == 4


# --------------------------------------------------------------------------- the refusals


def test_no_frozen_pool_refuses_with_the_exact_freeze_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bench without a pool is not measured, not zero; the refusal prints the one command
    that writes one. It refuses before any database exists."""
    missing = tmp_path / "missing" / "pool.sql"
    code = bench.main(["--pool", str(missing)])
    captured = capsys.readouterr()
    out = captured.out + captured.err
    assert code == 2
    assert "NOT MEASURED" in out
    assert "uv run python scripts/probes/compose_bench.py --freeze-pool" in out
    assert str(missing) in out


def test_a_pool_without_a_snapshot_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A raw dump ages: its event times pass and the composer's window drops items. No snapshot
    header means no base to re-date from, so the bench refuses rather than measures less."""
    pool = _pool(tmp_path, "BEGIN;\nCOMMIT;\n")
    code = bench.main(["--pool", str(pool), "--dry-run"])
    captured = capsys.readouterr()
    out = captured.out + captured.err
    assert code == 2
    assert "NOT MEASURED" in out
    assert "snapshot_at" in out


def test_recording_needs_five_issues(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`--record` writes the committed baseline C gates on; fewer than five issues cannot say a
    median, so it refuses before touching a database."""
    pool = _pool(tmp_path)
    code = bench.main(["--pool", str(pool), "--record", "--n", "4", "--out", str(tmp_path)])
    captured = capsys.readouterr()
    out = captured.out + captured.err
    assert code == 2
    assert "NOT MEASURED" in out
    assert "n=4" in out and "5" in out


def test_a_record_without_n_or_a_pool_digest_is_refused() -> None:
    """The committed record is the pin's input: a summary missing `n` or `pool_sha` is refused
    rather than written with a hole C would read as comparable."""
    machine = {"profile": "laptop-shared", "workers": 2, "cores": 18}
    record = bench_summary.build_record(
        _summary(),
        label="baseline",
        commit="c7178e1f5",
        pool_sha="c" * 64,
        pool=bench_summary._pool_meta("2026-12-17T00:00:00+00:00", "p", 16, 726),
        warmup=1,
        **machine,
    )
    for key in ("n", "pool_sha"):
        broken = dict(record)
        broken.pop(key)
        with pytest.raises(bench_summary.Refusal, match="refus"):
            bench_summary.validate_record(broken)
    with pytest.raises(bench_summary.Refusal):
        bench_summary.build_record(
            {**_summary(), "n": 4},
            label="baseline",
            commit="c7178e1f5",
            pool_sha="c" * 64,
            pool=record["pool"],
            warmup=1,
            **machine,
        )
    with pytest.raises(bench_summary.Refusal):
        bench_summary.build_record(
            _summary(),
            label="baseline",
            commit="c7178e1f5",
            pool_sha="",
            pool=record["pool"],
            warmup=1,
            **machine,
        )


def test_a_record_without_the_machine_is_refused() -> None:
    """The pin reads the record's `profile` and `workers` to know which machine the band was
    calibrated on: a record with a hole there is refused, never written for C to compare."""
    record = bench_summary.build_record(
        _summary(),
        label="baseline",
        commit="c7178e1f5",
        pool_sha="c" * 64,
        pool=bench_summary._pool_meta("2026-12-17T00:00:00+00:00", "p", 16, 726),
        warmup=1,
        profile="laptop-shared",
        workers=2,
        cores=18,
    )
    for key, word in (("profile", "profile"), ("workers", "workers")):
        broken = dict(record)
        broken.pop(key)
        with pytest.raises(bench_summary.Refusal, match=word):
            bench_summary.validate_record(broken)
    with pytest.raises(bench_summary.Refusal, match="profile"):
        bench_summary.validate_record({**record, "profile": ""})
    with pytest.raises(bench_summary.Refusal, match="workers"):
        bench_summary.validate_record({**record, "workers": 0})
    with pytest.raises(bench_summary.Refusal, match="workers"):
        bench_summary.validate_record({**record, "workers": "auto"})


# ---------------------------------------------------------------- the record and the hashes


def test_the_record_is_deterministic_and_carries_the_page_side_equality(tmp_path: Path) -> None:
    """Same summary and metadata, same bytes: the committed `bench.json` is a pin, not a log.
    It carries per-issue compose ms, the median, every family row, the `edition_items` hash and
    the normalised `page_plan` bytes."""
    summary = _summary()
    kwargs = {
        "label": "baseline",
        "commit": "c7178e1f5",
        "pool_sha": "c" * 64,
        "pool": bench_summary._pool_meta("2026-12-17T00:00:00+00:00", "p", 16, 726),
        "warmup": 1,
        "profile": "laptop-shared",
        "workers": 2,
        "cores": 18,
    }
    first = bench_summary.build_record(summary, **kwargs)
    second = bench_summary.build_record(summary, **kwargs)
    assert bench_summary.record_text(first) == bench_summary.record_text(second)
    assert json.loads(bench_summary.record_text(first)) == first
    assert first["schema"] == "tdt.bench.v2"
    assert first["profile"] == "laptop-shared"
    assert first["workers"] == 2 and first["cores"] == 18
    assert "wall_s" not in first, "a clock-derived field never sits in the committed record"
    assert "auto" not in json.dumps(first)
    assert first["n"] == 5 and first["warmup"] == 1
    assert first["compose_p50_ms"] == 47000.0
    assert len(first["compose_ms"]) == 5
    assert first["edition_items"]["sha256"] == "a" * 64
    assert first["edition_items"]["rows"] == 73
    assert first["page_plan"]["normalized_bytes"] == 4096
    assert first["page_plan"]["sha256"] == "b" * 64
    assert set(first["families"]) == set(bench_summary.FAMILY_STAGES)

    target = tmp_path / "bench.json"
    bench_summary.write_record(first, target)
    assert target.read_text(encoding="utf-8") == bench_summary.record_text(first)


def test_the_edition_items_hash_is_stable_and_order_sensitive() -> None:
    """Rows in printed order hash the same whatever the dict key order; a reordered or changed
    row is a different paper."""
    rows = [
        (1, "v1", "front", {"kind": "lead", "pages": 2}, "b1", "lead", "1", 1, 12),
        (2, "v2", "front", None, "b2", "brief", "1", 1, None),
    ]
    first = bench_summary.edition_items_sha256(rows)
    reordered_keys = [
        (1, "v1", "front", {"pages": 2, "kind": "lead"}, "b1", "lead", "1", 1, 12),
        (2, "v2", "front", None, "b2", "brief", "1", 1, None),
    ]
    assert bench_summary.edition_items_sha256(reordered_keys) == first
    assert bench_summary.edition_items_sha256(list(reversed(rows))) != first
    assert (
        bench_summary.edition_items_sha256(
            [(1, "v1", "front", {"kind": "lead"}, "b1", "lead", "1", 1, 12)]
        )
        != first
    )


def test_normalised_page_plan_forgets_the_edition_id_and_cut_ids() -> None:
    """A cut id is derived from the edition id (body_cut.cut_id), so two runs that print the same
    paper differ in both. Equality has to ignore them and keep everything else."""
    plan_a = {
        "schema_version": 3,
        "edition_id": "edition-one",
        "frame_id": "a4",
        "printed_bodies": {
            "item-1": {
                "item_id": "item-1",
                "item_version_id": "v1",
                "frame_id": "a4",
                "edition_id": "edition-one",
                "cut_id": "a" * 16,
                "cut": {"kind": "full"},
            }
        },
        "ledger": [{"ref": "a" * 16, "ms": 12}],
        "pages": [{"n": 1, "role": "cover"}],
    }
    plan_b = json.loads(json.dumps(plan_a))
    plan_b["edition_id"] = "edition-two"
    plan_b["printed_bodies"]["item-1"]["edition_id"] = "edition-two"
    plan_b["printed_bodies"]["item-1"]["cut_id"] = "b" * 16
    plan_b["ledger"][0]["ref"] = "b" * 16

    assert bench_summary.normalize_page_plan(plan_a) == bench_summary.normalize_page_plan(plan_b)
    assert bench_summary.page_plan_digest(plan_a) == bench_summary.page_plan_digest(plan_b)
    assert bench_summary.normalize_page_plan(plan_a)["edition_id"] == "edition"

    plan_c = json.loads(json.dumps(plan_b))
    plan_c["pages"][0]["role"] = "lead"
    assert bench_summary.page_plan_digest(plan_c)[1] != bench_summary.page_plan_digest(plan_b)[1]
    assert bench_summary.page_plan_digest(plan_a)[0] > 0


def test_normalised_page_plan_also_forgets_cut_ids_embedded_in_ledger_keys() -> None:
    """A cut id is not only a value: `item.<id>.cut.<cut_id>.total` is a key, and the ledger
    prices candidate cuts that were never printed (no body to digest). Both must normalise to
    the same id across runs, and a priced number that changed must still show."""

    def plan(
        edition: str, printed_cut: str, candidate_cut: str, minutes: float = 5.0
    ) -> dict[str, Any]:
        return {
            "edition_id": edition,
            "frame_id": "a4",
            "printed_bodies": {
                "item-1": {
                    "item_id": "item-1",
                    "item_version_id": "v1",
                    "frame_id": "a4",
                    "edition_id": edition,
                    "cut_id": printed_cut,
                    "cut": {"kind": "full"},
                    "total_number": {"key": f"item.item-1.cut.{printed_cut}.total", "value": 7.0},
                    "printed_number": {
                        "key": f"item.item-1.cut.{printed_cut}.printed",
                        "value": 1.75,
                    },
                }
            },
            "ledger": {
                "numbers": {
                    f"item.item-1.cut.{printed_cut}.total": {"value": 7.0},
                    f"item.item-2.cut.{candidate_cut}.total": {"value": minutes},
                }
            },
            "pages": [{"n": 1, "numbers": [{"key": f"item.item-1.cut.{printed_cut}.printed"}]}],
        }

    first = plan("ed-one", "a" * 16, "c" * 16)
    second = plan("ed-two", "b" * 16, "d" * 16)
    assert bench_summary.normalize_page_plan(first) == bench_summary.normalize_page_plan(second)
    assert bench_summary.page_plan_digest(first) == bench_summary.page_plan_digest(second)
    moved = plan("ed-two", "b" * 16, "d" * 16, minutes=6.0)
    assert bench_summary.normalize_page_plan(moved) != bench_summary.normalize_page_plan(second)
    both_frames = bench_summary.frames_plan_digest({"a4": first, "phone": second})
    other_frames = bench_summary.frames_plan_digest({"a4": second, "phone": first})
    assert both_frames == other_frames


# ------------------------------------------------------------------------------- the re-date


def test_the_pool_snapshot_line_is_required_and_parsed() -> None:
    snapshot = bench_summary.pool_snapshot_at(POOL_HEADER + "BEGIN;\nCOMMIT;\n")
    assert snapshot == dt.datetime(2026, 12, 17, tzinfo=dt.UTC)
    with pytest.raises(bench_summary.Refusal):
        bench_summary.pool_snapshot_at("-- tdt-bench-pool v1\nBEGIN;\nCOMMIT;\n")


def test_redate_shifts_every_snapshot_timestamp_by_the_same_delta() -> None:
    """The composer filters on the wall clock (`is_current`) and ages items by `published_at`;
    running a frozen pool tomorrow must print the paper it printed today, so every snapshot
    timestamp moves by `run_now - snapshot_at` and none is left behind."""
    snapshot = dt.datetime(2026, 12, 17, tzinfo=dt.UTC)
    run_now = dt.datetime(2026, 12, 20, 12, tzinfo=dt.UTC)
    delta = bench_summary.redate_delta(snapshot, run_now)
    assert delta == dt.timedelta(days=3, hours=12)
    statements = bench_summary.redate_sql(delta)
    text = "\n".join(statements)
    assert len(statements) == 3
    assert all(s.startswith("UPDATE ") for s in statements)
    assert "created_at = created_at +" in text
    assert "fetched_at = fetched_at +" in text
    assert "published_at = published_at +" in text
    assert "payload->>'starts_at'" in text and "type = 'event'" in text
    assert bench_summary.redate_sql(dt.timedelta(0)) == []


# --------------------------------------------------------------------------- the freeze path


def _fake_psycopg(monkeypatch: pytest.MonkeyPatch, executed: list[str]) -> None:
    """A psycopg stand-in that records every statement the freeze path runs and answers the rows.

    The freeze is one read-only transaction over six SELECTs; a fake cursor lets the owning test
    read the SQL and the emitted pool text with no database, so the `no secrets` claim is checked
    where it is made rather than trusted.
    """

    class _Cursor:
        def execute(self, statement: Any, _params: Any = None) -> None:
            executed.append(str(statement))
            self._text = str(statement)

        def fetchone(self) -> Any:
            if self._text.startswith("select id, timezone"):
                return _USER_ROW
            return _PROFILE_ROW

        def fetchall(self) -> list[Any]:
            if self._text.startswith("select profile_id"):
                return [_PROFILE_SOURCE_ROW]
            if self._text.startswith("select s.id"):
                return [_SOURCE_ROW]
            if self._text.startswith("select v.id"):
                return [_VERSION_ROW]
            return [_ITEM_ROW]

    class _Connection:
        def __enter__(self) -> _Connection:
            return self

        def __exit__(self, *_exc: object) -> bool:
            return False

        def cursor(self) -> _Cursor:
            return _Cursor()

    class _Psycopg:
        @staticmethod
        def connect(*_args: Any, **_kwargs: Any) -> _Connection:
            return _Connection()

    monkeypatch.setitem(sys.modules, "psycopg", _Psycopg)


_USER_ID = "11111111-1111-1111-1111-111111111111"
_PROFILE_ID = "8eb9da88-e051-4c0b-bf82-b9bbfbd8ad2a"
_SOURCE_ID = "22222222-2222-2222-2222-222222222222"
_ITEM_ID = "33333333-3333-3333-3333-333333333333"
_VERSION_ID = "44444444-4444-4444-4444-444444444444"
_FETCHED = dt.datetime(2026, 12, 17, 12, 30, tzinfo=dt.UTC)
#: The four identity columns the freeze reads from `users`; no credential among them.
_USER_ROW = (_USER_ID, "UTC", "user", None)
_PROFILE_ROW = (_PROFILE_ID, _USER_ID, "My paper", {}, {})
_SOURCE_ROW = (
    _SOURCE_ID,
    _USER_ID,
    "rss",
    "Feed",
    {},
    ["news"],
    True,
    False,
    None,
    None,
    None,
    "hash",
)
_PROFILE_SOURCE_ROW = (_PROFILE_ID, _SOURCE_ID, None, 1, False, _USER_ID, None, None)
_ITEM_ROW = (_ITEM_ID, _SOURCE_ID, "ext-1", _FETCHED, _USER_ID)
_VERSION_ROW = (
    _VERSION_ID,
    _ITEM_ID,
    "article",
    1,
    "Title",
    "https://example.test/a",
    "https://example.test/a",
    1,
    _FETCHED,
    {"body": "text"},
    b"digest",
    1,
    _FETCHED,
    _USER_ID,
    1,
)


def test_the_freeze_reads_no_username_or_password_hash_and_writes_no_credential(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pool is gitignored scratch, but its docstring claims `no secrets` and the dev user's
    `username`/`password_hash` are not the bench's business: the users SELECT names identity
    columns only, and the emitted `users` row is a placeholder that cannot authenticate."""
    executed: list[str] = []
    _fake_psycopg(monkeypatch, executed)
    pool = tmp_path / "pool.sql"
    counts = bench_pool.freeze_pool(pool=pool, profile=_PROFILE_ID, source_db="postgresql://x/y")
    text = pool.read_text(encoding="utf-8")
    assert counts == {"sources": 1, "items": 1, "versions": 1}
    for statement in executed:
        assert "password_hash" not in statement, statement
        assert "username" not in statement, statement
    user_statements = [statement for statement in executed if " from users " in statement]
    assert len(user_statements) == 1
    assert "timezone" in user_statements[0] and "role" in user_statements[0]
    assert "INSERT INTO users (" in text
    users_line = next(line for line in text.splitlines() if line.startswith("INSERT INTO users"))
    assert users_line.startswith(
        "INSERT INTO users (id, username, password_hash, timezone, role, onboarded_at) VALUES ("
    )
    assert bench_pool.POOL_USERNAME in users_line
    assert bench_pool.POOL_PASSWORD_HASH in users_line
    assert "-- snapshot_at: 2026-12-17T12:30:00+00:00" in text
    assert "password_hash" not in text.replace(users_line, "")


def test_the_pool_placeholder_user_satisfies_the_users_checks_without_a_credential() -> None:
    """The placeholder has to satisfy the users table's own constraints (the username format
    check, NOT NULL on both columns) while being no real credential: a pool that failed to seed
    would red every bench, and one carrying a hash would be the leak this fix removes."""
    assert bench_pool.POOL_USERNAME != "admin"
    assert 3 <= len(bench_pool.POOL_USERNAME) <= 24
    assert set(bench_pool.POOL_USERNAME) <= set("abcdefghijklmnopqrstuvwxyz0123456789_")
    assert bench_pool.POOL_PASSWORD_HASH and "$" not in bench_pool.POOL_PASSWORD_HASH


# ------------------------------------------------------------------------------ the dry run


def test_the_bench_names_only_tdt_env_vars_settings_declares() -> None:
    """`Settings` refuses any `TDT_` name it does not declare (`app/config_env.py`), so the
    recorder directory the bench hands `scripts/migrate.py` and its own process must be spelled
    the one name the app reads. A stale `TDT_PERFORMANCE_DIR` made migration fail and the bench
    refuse `NOT MEASURED` before a single issue ran — measured on this stack."""
    if str(ROOT / "backend") not in sys.path:
        sys.path.insert(0, str(ROOT / "backend"))
    from app.config import Settings  # noqa: PLC0415

    known = Settings.tdt_env_names()
    source = Path(bench.__file__).read_text(encoding="utf-8")
    named = set(re.findall(r"\bTDT_[A-Z0-9_]+\b", source))
    assert named, "the bench names the telemetry dir env var; a scan that finds none guards nothing"
    assert named <= known, f"{sorted(named - known)} is not a name Settings declares"
    assert bench.TELEMETRY_DIR_ENV in known


def test_dry_run_names_the_pool_sha_and_the_plan(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pool = _pool(tmp_path)
    code = bench.main(["--pool", str(pool), "--dry-run", "--n", "5"])
    out = capsys.readouterr().out
    assert code == 0
    assert "pool_sha" in out
    assert "1 warm-up + 5 issues" in out
    assert bench_summary.pool_sha256(pool.read_bytes()) in out
    # The machine the run would measure on: the capacity profile and the resolved worker width.
    assert "profile:" in out and "workers:" in out


# --------------------------------------------------------------------------- the make verb


def test_the_make_verb_passes_its_args_to_the_parser() -> None:
    """`make bench ARGS="--dry-run"` is the spelling; Make 3.81 exports command-line overrides
    into the recipe's environment, so the child's env is scrubbed of them first."""
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in {"ARGS", "MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKE_TERMOUT", "MAKE_TERMERR"}
    }
    done = proc_run(("make", "-n", "bench", "ARGS=--dry-run --n 3"), cwd=ROOT, env=env)
    assert done.code == 0, done.output
    assert "scripts/probes/compose_bench.py" in done.stdout
    assert "--dry-run --n 3" in done.stdout
