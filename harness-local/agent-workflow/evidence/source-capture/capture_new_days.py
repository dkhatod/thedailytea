"""Capture two frozen days without editing the shared freeze tool.

Reads the dev DB through harness-local/freeze/capture_day.py, with only its
WINDOWS table and output path overridden in memory. Existing corpus files are
read-only symlinks; the two new files are written in this worktree.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import psycopg

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
TOOL = REPO / "harness-local/freeze/capture_day.py"
PROFILE_FROM_CORPUS = REPO / "harness-local/corpus/real/watching-2026-11-15.json"

spec = importlib.util.spec_from_file_location("capture_day_lane", TOOL)
assert spec is not None and spec.loader is not None
capture_day = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = capture_day
spec.loader.exec_module(capture_day)

capture_day.OUT = REPO / "harness-local/corpus/real"
capture_day.WINDOWS = {
    "live-2026-11-28": (None, None, False),
    "watching-2026-11-28": (
        "2026-11-28T00:00:00+00:00",
        "2026-11-29T00:00:00+00:00",
        False,
    ),
}

with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as connection:
    user_id = connection.execute(
        "SELECT id::text FROM users WHERE username = 'dk0368'"
    ).fetchone()[0]
os.environ["DKT_USER_ID"] = user_id
os.environ["DKT_PROFILE_ID"] = json.loads(PROFILE_FROM_CORPUS.read_text())["profile_id"]

raise SystemExit(capture_day.main(["live-2026-11-28", "watching-2026-11-28"]))
