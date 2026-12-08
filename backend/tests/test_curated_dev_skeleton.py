"""The dev fixture the reader draws: one committed page plan, and its drift test.

The reader route (plan step 1, interface item 6) reads a page plan from
`frontend/src/lib/curated/fixtures/`, so the fixture is a committed artifact. A
committed artifact that a command generates drifts the moment the engine changes,
so a test regenerates it in memory and compares: the fixture is the engine's output
or the test fails.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.page_plan import PagePlan
from app.curated.dev.skeleton import FIXTURE, build_fixture, write_fixture
from app.curated.typeset import MetricsError


def test_the_fixture_command_writes_the_committed_page_plan() -> None:
    """The committed fixture equals a fresh run: a drift test, not a golden file."""
    committed = json.loads(FIXTURE.read_text())
    assert committed == build_fixture()


def test_the_fixture_is_a_page_plan_the_reader_can_draw() -> None:
    """Its page, its lines and its colours are resolved, so the reader loads no style."""
    fixture = build_fixture()
    assert fixture["schema_version"] == SCHEMA_VERSION
    assert fixture["frame_id"] == "a4"
    assert len(fixture["pages"]) >= 2
    first = fixture["pages"][0]
    assert first["role"] == "body"
    assert {p["type"] for p in first["primitives"]} >= {"text", "picture"}
    line = next(p for p in first["primitives"] if p["type"] == "text")["lines"][0]
    # A line states its words and their measured width; `indent_px` carries the initial's box
    # when the type role reserves one (page-plan.ts reads it as optional).
    assert {"text", "width_px"} <= set(line) <= {"text", "width_px", "indent_px"}
    assert isinstance(line["width_px"], int)


def test_the_historical_v1_fixture_remains_readable() -> None:
    """Generating a current fixture does not overwrite the historical page plan."""
    historical = Path(__file__).parent / "curated_fixture" / "lead-v1.json"
    assert PagePlan.model_validate_json(historical.read_text()).schema_version == "1"


def test_the_committed_fixture_exists() -> None:
    """The route has a file to read; a missing fixture is the route's 500, not a 404."""
    assert FIXTURE.is_file(), f"run `uv run python -m app.curated.dev.skeleton` (wrote {FIXTURE})"


def test_the_command_refuses_a_cut_with_no_table(tmp_path: Path) -> None:
    """No table, no fixture: the engine never measures a font it does not have (§2.6)."""
    with pytest.raises(MetricsError):
        build_fixture(metrics_dir=tmp_path)


def test_writing_is_idempotent(tmp_path: Path) -> None:
    """The command is safe to re-run: the bytes it writes are the bytes it would write."""
    target = write_fixture(tmp_path / "lead.json")
    assert target.read_text() == write_fixture(target).read_text()
