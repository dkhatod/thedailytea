"""Focused tests for the nightly export's date and status boundaries.

Run from the worktree root:
    python3 -m unittest discover -s scripts/tests -p test_nightly_export.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import nightly_export as export  # pyrefly: ignore[missing-import]
from nightly_export import (  # pyrefly: ignore[missing-import]
    _capture,
    as_of,
    build_status,
    capture_window,
    engine_worktree,
    fetched_range,
    mornings_between,
    pending_mornings,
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


if __name__ == "__main__":
    unittest.main()
