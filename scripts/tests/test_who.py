"""`make who NAME=<fact>`: one name, every role it plays, and the three ways such a map lies.

Every claim here is measured on this checkout, because the whole point of the tool is this tree's
own indexes: a fixture could agree with a wrong query. The one exception is the empty-table case —
a real lake cannot be made to hold zero rows on demand — so that single test builds a DuckDB with
`route_owners` empty and nothing else.

What must not happen, in the order the brief names them:

1. an empty table reads as `0` instead of `NOT MEASURED`;
2. a fact counted in one spelling only (14 files instead of 17 for `last_success_at`);
3. an edge no index holds (who *renders* a component) silently credited to its importers.

Two of these counts are facts about today's tree, so a commit that adds a file naming
`last_success_at` moves them: re-measure with `make who NAME=last_success_at` before reading a red
here as a defect in the tool.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import who  # noqa: E402  # pyrefly: ignore[missing-import]

ROOT = SCRIPTS.parent


def text_of(*args, **kwargs) -> str:
    """The tool's product is its text: assert on what a reader sees, not on its internals."""
    _code, lines = who.report(*args, **kwargs)
    return "\n".join(lines)


# --- 2. a fact has more than one spelling ------------------------------------


def test_last_success_at_is_counted_in_every_spelling_on_the_real_tree():
    """14 files carry the snake name; the camel hop adds 3, and one of them is an asserter."""
    out = text_of("last_success_at", lake=ROOT / ".cache/tdt-visibility/visibility.duckdb")
    assert "17 file(s) name it" in out, out
    # The four spellings the study found, each discovered by a different rule.
    for spelling in ("last_success_at", "lastSuccessAt", "success_at", "lastSuccessText"):
        assert spelling in out, f"{spelling} missing from the names line:\n{out}"
    # Six asserters, not five: the camel hop's extra test file is the one a snake-only grep loses.
    assert "asserter  6 file(s)" in out, out
    assert "frontend/src/lib/settings/setup-card.render.test.ts" in out


def test_the_hop_reaches_the_sql_alias_the_wire_name_cannot():
    """`last_success_at=record["success_at"]` is the one rename a name-grep cannot cross."""
    out = text_of("last_success_at", lake=ROOT / ".cache/tdt-visibility/visibility.duckdb")
    assert "backend/app/repositories/sources.py:314" in out
    assert "AS success_at" in out


def test_a_generic_renamed_key_is_named_and_not_merged_into_the_map():
    """`user_id=row["id"]` is a real rename; following it makes the map 1 066 files and useless."""
    out = text_of("user_id")
    assert "not followed  id (" in out, out
    assert "names a column, not this fact" in out, out
    # Without that guard the union of `user_id` and `id` is over a thousand files.
    assert int(out.split("file(s) name it")[0].split("— ")[-1]) < 600, out


# --- 3. an edge no index holds is unproved, never a count --------------------


def test_a_component_names_the_render_edge_as_unproved():
    """The real chain is *page renders card with prop*; no index here holds a render tree."""
    out = text_of("SourceSettingsCard")
    assert "unproved (no render-tree index)" in out, out
    assert "renderer  3 file(s)" in out, out
    assert "NO seam" in out, out


# --- 1. an empty table must never read as absence ---------------------------


@pytest.fixture()
def empty_lake(tmp_path: Path) -> Path:
    duckdb = pytest.importorskip("duckdb")
    lake = tmp_path / "visibility.duckdb"
    conn = duckdb.connect(str(lake))
    conn.execute("create table route_owners (route varchar, method varchar, source_file varchar)")
    conn.execute("create table test_results (run_id varchar, file varchar, outcome varchar)")
    conn.execute("create table runs (run_id varchar)")
    conn.close()
    return lake


def test_an_empty_route_table_prints_not_measured_and_never_zero(empty_lake: Path):
    out = text_of("last_success_at", lake=empty_lake)
    assert "NOT MEASURED" in out, out
    assert "route_owners has 0 row" in out, out
    # The grep still measured 17 files: the empty table costs one column, never the map.
    assert "17 file(s) name it" in out


def test_a_missing_lake_is_unmeasured_rather_than_clean(tmp_path: Path):
    out = text_of("SourceSettingsCard", lake=tmp_path / "absent.duckdb")
    assert "NOT MEASURED" in out
    assert "no lake at" in out


# --- the four questions of the tool itself ----------------------------------


def test_a_name_nobody_carries_exits_1_and_says_what_it_searched():
    code, lines = who.report("no_such_fact_zzqx")
    assert code == 1
    out = "\n".join(lines)
    assert "0 file(s)" in out
    assert "searched" in out


def test_usage_without_a_name_exits_2(capsys):
    assert who.main([]) == 2


def test_the_cost_is_printed_in_seconds_and_megabytes():
    """STANDARD §4: a clock with no unit-stable measure beside it is not evidence; print both."""
    cost = text_of("SourceSettingsCard").strip().splitlines()[-2]
    assert re.search(r"\d+\.\d+s", cost) and " MB peak" in cost, cost


def test_the_blind_spot_is_named_last():
    """Studio §3: a tool that cannot name what it cannot see has not been looked at."""
    out = text_of("SourceSettingsCard")
    assert out.strip().splitlines()[-1].lstrip().startswith("not seen")
