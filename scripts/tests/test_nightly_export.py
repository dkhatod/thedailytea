"""Focused tests for the nightly export's date and status boundaries.

Run from the worktree root:
    python3 -m unittest discover -s scripts/tests -p test_nightly_export.py
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import nightly_export as export  # pyrefly: ignore[missing-import]
from nightly_export import (  # pyrefly: ignore[missing-import]
    _capture,
    as_of,
    brief_error,
    build_status,
    capture_window,
    connect_with_retry,
    engine_worktree,
    fetched_range,
    measure_printed,
    mornings_between,
    pending_mornings,
    predated,
    review_morning,
    stated_source_desks,
    summarize_days,
)


class NightlyExportTest(unittest.TestCase):
    def test_review_morning_strips_the_day_prefix(self) -> None:
        self.assertEqual(review_morning("day-2026-11-30"), "2026-11-30")

    def test_engine_worktree_defaults_to_integration_sibling(self) -> None:
        self.assertEqual(engine_worktree(None, {}).name, "integration")
        self.assertEqual(
            engine_worktree(None, {}),
            Path(__file__).resolve().parents[3] / "integration",
        )

    def test_engine_worktree_argument_beats_environment(self) -> None:
        base = Path(__file__).resolve().parents[3]
        environ = {"TDT_ENGINE_WORKTREE": str(base / "env-engine")}
        self.assertEqual(engine_worktree(None, environ), base / "env-engine")
        self.assertEqual(engine_worktree(str(base / "arg-engine"), environ), base / "arg-engine")

    def test_morning_as_of_is_local_05_30_in_utc(self) -> None:
        self.assertEqual(
            as_of(date(2026, 11, 28)).isoformat(),
            "2026-11-28T10:30:00+00:00",
        )
        self.assertEqual(
            as_of(date(2026, 7, 15)).isoformat(),
            "2026-07-15T09:30:00+00:00",
        )

    def test_capture_window_end_is_serializable_text(self) -> None:
        start, end, pictureless = capture_window(date(2026, 11, 28))
        self.assertIsNone(start)
        self.assertEqual(end, "2026-11-28T10:30:00+00:00")
        self.assertIs(pictureless, False)
        json.dumps({"window": {"end": end}})

    def test_fetched_counts_cover_the_whole_local_day(self) -> None:
        start, end = fetched_range(date(2026, 11, 29))
        self.assertEqual(start.isoformat(), "2026-11-27T05:00:00+00:00")
        self.assertEqual(end.isoformat(), "2026-11-30T05:00:00+00:00")

    def test_mornings_between_are_inclusive(self) -> None:
        self.assertEqual(
            mornings_between(date(2026, 11, 28), date(2026, 11, 30)),
            [date(2026, 11, 28), date(2026, 11, 29), date(2026, 11, 30)],
        )

    def test_pending_mornings_start_at_newest_exported_day(self) -> None:
        names = ["live-2026-11-28.json", "day-2026-11-28.json", "export-status.json"]
        self.assertEqual(pending_mornings(names, date(2026, 11, 29)), [date(2026, 11, 29)])

    def test_pending_mornings_start_at_ruling_date_without_exports(self) -> None:
        self.assertEqual(
            pending_mornings([], date(2026, 11, 29)),
            [date(2026, 11, 28), date(2026, 11, 29)],
        )

    def test_summarize_days_reads_existing_day_files(self) -> None:
        documents = [
            {
                "name": "day-2026-11-29",
                "window": {"end": "2026-11-29T10:30:00+00:00"},
                "counts": {"items": 2, "by_plugin": {"rss": 2}},
            }
        ]
        self.assertEqual(
            summarize_days(documents),
            [
                {
                    "morning": "2026-11-29",
                    "as_of": "2026-11-29T10:30:00+00:00",
                    "items": 2,
                    "by_plugin": {"rss": 2},
                }
            ],
        )

    def test_stated_desks_are_scoped_to_the_reader_and_his_paper(self) -> None:
        class Rows:
            def fetchall(self) -> list[tuple[str, str | None]]:
                return [("s1", "news"), ("s2", None), ("s3", "watching")]

        class Connection:
            def __init__(self) -> None:
                self.sql = ""
                self.params: dict[str, str] = {}

            def execute(self, statement: str, params: dict[str, str]) -> Rows:
                self.sql = statement
                self.params = params
                return Rows()

        conn = Connection()
        desks = stated_source_desks(conn, user_id="u1", profile_id="p1")
        self.assertEqual(desks, {"s1": "news", "s3": "watching"})
        self.assertIn("s.user_id = %(user)s", conn.sql)
        self.assertIn("ps.profile_id = %(profile)s", conn.sql)
        self.assertEqual(conn.params, {"user": "u1", "profile": "p1"})

    def test_capture_writes_the_stated_desks_into_the_day_file(self) -> None:
        class Connection:
            def __enter__(self) -> Connection:
                return self

            def __exit__(self, *_exc: object) -> bool:
                return False

            def execute(self, _statement: str, _params: object = None) -> Connection:
                return self

        previous = export.NIGHTLY
        with tempfile.TemporaryDirectory() as directory:
            export.NIGHTLY = Path(directory)
            try:

                def write_day(_argv: list[str]) -> None:
                    export.NIGHTLY.mkdir(parents=True, exist_ok=True)
                    (export.NIGHTLY / "day-2026-11-30.json").write_text(
                        json.dumps({"counts": {"items": 1}, "window": {"end": "now"}})
                    )

                tool = SimpleNamespace(
                    OUT=None,
                    WINDOWS={},
                    SQL="SELECT 1",
                    psycopg=SimpleNamespace(connect=lambda *_a, **_kw: Connection()),
                    main=write_day,
                )
                counts = _capture(tool, date(2026, 11, 30), {"s1": "news"})
                document = json.loads((export.NIGHTLY / "day-2026-11-30.json").read_text())
                self.assertEqual(counts, {"items": 1})
                self.assertEqual(document["source_desks"], {"s1": "news"})
            finally:
                export.NIGHTLY = previous

    def test_a_database_that_answers_late_is_waited_for_and_reported(self) -> None:
        """A DNS outage at 05:30 costs waits, not the paper; the page hears how long."""
        waits: list[int] = []
        calls: list[int] = []

        def connect(_url: str, **_kw: object) -> object:
            calls.append(1)
            if len(calls) < 3:
                raise export.psycopg.OperationalError("dns lookup failed")
            return "connection"

        connection, stated = connect_with_retry(
            "postgresql://reader@localhost/tdt",
            schedule=(5, 10, 20),
            connect=connect,
            pause=waits.append,
        )
        self.assertEqual(connection, "connection")
        self.assertEqual(waits, [5, 10])
        self.assertEqual(stated["attempts"], 3)
        self.assertTrue(stated["answered"])
        self.assertIn("waited_seconds", stated)

    def test_a_database_that_never_answers_states_its_last_error_and_stops(self) -> None:
        """After the schedule the job says so; it does not hang and it does not lie."""
        waits: list[int] = []

        def connect(_url: str, **_kw: object) -> object:
            raise export.psycopg.OperationalError("could not translate host name")

        connection, stated = connect_with_retry(
            "postgresql://reader@db.internal/tdt",
            schedule=(1, 2),
            connect=connect,
            pause=waits.append,
        )
        self.assertIsNone(connection)
        self.assertFalse(stated["answered"])
        self.assertEqual(stated["attempts"], 3)
        self.assertEqual(waits, [1, 2])
        self.assertIn("could not translate host name", stated["error"])

    def test_an_error_states_no_address_and_no_credential(self) -> None:
        """The page is printed and shared: a driver error may not carry the connection string."""
        stated = brief_error(
            export.psycopg.OperationalError(
                "connection to postgresql://reader:hunter2@db.internal:5432/tdt failed"
            )
        )
        self.assertNotIn("hunter2", stated)
        self.assertIn("connection to postgresql://", stated)
        self.assertLessEqual(len(stated), 160)

    def test_a_measure_that_declines_returns_a_stated_refusal_not_an_exception(self) -> None:
        """Fail-soft: the morning still prints a paper, and the page says which pass it is."""
        with tempfile.TemporaryDirectory() as scratch:
            absent = Path(scratch) / "engine-that-is-not-there"
            stated = measure_printed(
                absent,
                "day-2026-12-01",
                plan=absent / "plan.json",
                corpus=absent / "corpus",
                out=absent / "out",
                max_requests=1,
                max_bytes=1,
            )
        self.assertFalse(stated["ok"])
        self.assertTrue(stated["error"], "a refusal states a reason")
        self.assertNotIn("Traceback", stated["error"])
        self.assertIn("seconds", stated)

    def test_status_has_counts_and_no_item_text(self) -> None:
        status = build_status(
            days=[{"morning": "2026-11-28", "items": 3, "by_plugin": {"rss": 3}}],
            fetched_at_by_day={"2026-11-27": 0, "2026-11-28": 3},
            missing_days=["2026-11-27"],
        )
        encoded = json.dumps(status, sort_keys=True)
        self.assertEqual(json.loads(encoded), status)
        self.assertEqual(status["fetched_at_by_day"]["2026-11-28"], 3)
        self.assertEqual(status["missing_days"], ["2026-11-27"])
        self.assertEqual(
            status["alerts"],
            [
                {
                    "kind": "ingest_empty",
                    "code": "zero_fetched",
                    "params": {"morning": "2026-11-27"},
                }
            ],
        )
        self.assertNotIn("title", encoded)
        self.assertNotIn("payload", encoded)


class PrintedPicturesTest(unittest.TestCase):
    """NX2: the counter walks the whole primitive tree and names what it could not show."""

    def test_a_nested_picture_is_counted_and_named_by_title_and_desk(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            reel = root / "reel"
            cache = root / "cache"
            corpus = root / "corpus"
            reel.mkdir()
            cache.mkdir()
            corpus.mkdir()
            cached_src = "https://example.invalid/cached.jpg"
            nested_src = "https://example.invalid/nested.jpg"
            (cache / (hashlib.sha256(cached_src.encode()).hexdigest() + ".jpg")).write_bytes(b"x")
            (cache / "warm-manifest.json").write_text(
                json.dumps(
                    {
                        "failures": [
                            {
                                "id": hashlib.sha256(nested_src.encode()).hexdigest()[:16],
                                "cause": "http-404",
                            }
                        ]
                    }
                )
            )
            (corpus / "day-2026-12-01.json").write_text(
                json.dumps(
                    {"items": [{"item_id": "i1", "title": "The real reason", "desk": "news"}]}
                )
            )
            plan = {
                "pages": [
                    {
                        "n": 8,
                        "desk": "news",
                        "section": "exhibit",
                        "primitives": [
                            {"type": "text", "lines": []},
                            {
                                "type": "picture",
                                "src": cached_src,
                                "item_id": "i0",
                            },
                            {
                                "type": "regions",
                                "children": [
                                    {
                                        "type": "picture",
                                        "src": nested_src,
                                        "picture_item_id": "i1",
                                    }
                                ],
                            },
                        ],
                    }
                ]
            }
            (reel / "day-2026-12-01-a4.json").write_text(json.dumps(plan))

            counted = export.printed_pictures(reel, ["day-2026-12-01"], cache, corpus=corpus)

            self.assertEqual(counted["draws"], 2, "the nested picture prints too")
            self.assertEqual(counted["missing"], 1)
            row = counted["pages"]["a4:8"][0]
            self.assertEqual(row["title"], "The real reason")
            self.assertEqual(row["desk"], "news")
            self.assertEqual(row["cause"], "http-404")


class WarmSummaryTest(unittest.TestCase):
    def test_the_warm_states_a_cause_per_address_it_could_not_fetch(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            self.assertEqual(export.warm_summary(cache), {"stated": False})

            (cache / "warm-manifest.json").write_text(
                json.dumps(
                    {
                        "urls": 3,
                        "fetched": 2,
                        "reused": 0,
                        "failures": [{"id": "abc123", "cause": "timeout"}],
                    }
                )
            )
            summary = export.warm_summary(cache)

            self.assertTrue(summary["stated"])
            self.assertEqual((summary["urls"], summary["fetched"], summary["failed"]), (3, 2, 1))
            self.assertEqual(summary["causes"], [{"id": "abc123", "cause": "timeout"}])


if __name__ == "__main__":
    unittest.main()

    def test_the_status_states_the_fields_a_stored_version_predates(self) -> None:
        """A version is append-only: the status says which field it predates, once (G19)."""
        from app.curated.contracts.common import Reason

        reason = Reason(
            kind="facts",
            code="fact.absent",
            params={
                "field": "native",
                "source": "anilist",
                "version_predates": "2026-11-28",
                "versions": 2,
            },
        )
        status = build_status([], {}, [], absent=[reason])
        self.assertEqual(
            status["alerts"],
            [
                {
                    "kind": "facts",
                    "code": "fact.absent",
                    "params": {
                        "field": "native",
                        "source": "anilist",
                        "version_predates": "2026-11-28",
                        "versions": 2,
                    },
                }
            ],
        )

    def test_a_predating_version_two_days_share_is_counted_once(self) -> None:
        """The store is the subject, not a day: thirty of November's poster is one version."""
        item = {
            "item_id": "a",
            "version_id": "v-a",
            "plugin": "anilist",
            "payload": {"media_id": 195516, "episode": 9},
        }
        found = predated(
            [{"items": [item]}, {"items": [item]}, {"items": []}],
            clock_map={"v-a": datetime(2026, 11, 28, 19, 56, 44, tzinfo=UTC)},
        )
        self.assertEqual(len(found), 2)  # `native` and `image_extra_large`, the two rows
        native = next(one for one in found if one.params["field"] == "native")
        self.assertEqual(native.params["versions"], 1)
        self.assertEqual(native.params["version_predates"], "2026-11-28")
