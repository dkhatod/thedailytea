"""Consumer hygiene: local artifacts stay ignored and product paths stay committable."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402


def _ignored(path: str) -> bool:
    return proc.run(["git", "-C", str(ROOT), "check-ignore", "-q", path], timeout=30).code == 0


@pytest.mark.parametrize(
    "path",
    [
        "evidence/worklogs/lane.md",
        "reports/lane.md",
        "reviews/lane.md",
        "worklogs/note.md",
        "scratch/probe.py",
        "mockups/design.html",
        "frontend/static/beat/mo-songs-2.jpg",
        "backend/app/core/models/u2netp.onnx",
        "harness-local/corpus/day.json",
    ],
)
def test_local_artifacts_are_ignored(path: str) -> None:
    assert _ignored(path), path


@pytest.mark.parametrize(
    "path",
    [
        "docs/mockups/curated-edition/edition.html",
        "backend/tests/page_compositions_baseline.json.gz",
        "frontend/static/fonts/curated/newsreader-400-opsz16.woff2",
        "backend/migrations/versions/0001_baseline.py",
        "uv.lock",
        "docs/README.md",
    ],
)
def test_product_paths_stay_tracked_eligible(path: str) -> None:
    assert not _ignored(path), path


def test_core_weights_are_fetched_not_tracked() -> None:
    listed = proc.run(
        ["git", "-C", str(ROOT), "ls-files", "backend/app/core/models/*.onnx"], timeout=30
    )
    assert listed.code == 0
    assert listed.stdout == ""
