"""The registry that makes the hole countable: every row reads a source, or says why it cannot.

`scripts/denominator.py` is only worth its lines if each of these holds on a tree where the store is
absent, empty, or a lie. The seven rows are not the hard part; these are:

| rule | the accident it prevents |
| ---- | ------------------------ |
| absent store | a crash, or a `0/0 (0.0 %)` where nothing was tried |
| an empty store | `nothing eligible` printed as a confident zero |
| an unreadable store | permission denied read as an empty store -- absence as a measurement |
| a torn line | one good row + one torn row printing `1/1 (100.0 %)`, certified |
| a row with no callable | a name counted as an instrument because it is in a list |
| a contradiction | an instrument counting more items than the population holds, looking fine |
| a producer that raises | a crashed row printing a clean UNKNOWN at exit 0 |
| a row over the wrong population | `quick`'s 4/1241 over a population its instrument lacks |
| no age | a number that moved 100x in 14 minutes with no code change |
| a declared floor | one floor for seven instruments, so every tree printed 7 UNKNOWN |
| the real tree | a registry that is green because every row is UNKNOWN on any tree |
| the bare-rate ratchet | the eighth bare rate landing unwatched (ADR obligation 4) |
| the law fixture | a parse that counts headings instead of statuses |
| the claims fixture | a row that hard-codes 3/8 instead of reading the register |
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import scripts.denominator as registry  # noqa: E402

#: `make` on PATH, resolved once: a bare name is a partial executable path to a linter.
MAKE = shutil.which("make") or "make"


def _claims_register(path: Path, count: int, judged: int) -> None:
    """A register the real `claims.load` reads: predictions, then one judgement per resolved id."""
    rows = [
        {
            "id": f"c{index}",
            "lane": "lane-a",
            "claim": "x",
            "predicted": {"effect": "x", "confidence": 0.8},
            "falsifier": "y",
            "owner": "lane-a",
            "implements": [],
            "written": "2026-12-14T10:00Z",
            "expires": "2099-12-21",
        }
        for index in range(count)
    ] + [
        {
            "outcome_of": f"c{index}",
            "verdict": "held",
            "evidence": "e",
            "judged": "2026-12-14T12:00Z",
        }
        for index in range(judged)
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _pair(reading: registry.Reading) -> tuple[int | None, int | None]:
    """`Reading` carries the store's age too; a count test wants only the two numbers."""
    return (reading.measured, reading.eligible)


def _row(lines: list[str], name: str) -> str:
    return next(line for line in lines if line.startswith(name))


def _lake_at(root: Path, files: dict[str, list[str]]) -> Path:
    """A lake where the real queries run: runs with `collected_at`, coverage rows per source file."""
    import duckdb

    lake = root / ".cache" / "tdt-visibility" / "visibility.duckdb"
    lake.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(lake))
    conn.execute("CREATE TABLE coverage_runs(run_id TEXT, ok BOOLEAN, collected_at TIMESTAMP, runner TEXT)")
    conn.execute(
        "CREATE TABLE test_coverage(run_id TEXT, nodeid TEXT, source_file TEXT, line_ranges TEXT,"
        " sha TEXT, runner TEXT)"
    )
    conn.execute(
        "INSERT INTO coverage_runs VALUES ('r1', true, TIMESTAMP '2026-12-14 01:00:00', 'pytest'),"
        " ('r2', true, TIMESTAMP '2026-12-15 09:29:00', 'pytest')"
    )
    for source_file, nodeids in files.items():
        for nodeid in nodeids:
            conn.execute(
                "INSERT INTO test_coverage VALUES (?, ?, ?, '', 'abc123', 'pytest')",
                ["r1" if nodeid.endswith("::a") else "r2", nodeid, source_file],
            )
    conn.close()
    return lake


def test_every_row_on_an_empty_tree_is_unknown_with_a_reason_never_a_fraction(
    tmp_path: Path,
) -> None:
    """The store is absent on `tmp_path`: seven rows and seven reasons, and no invented zero."""
    for instrument in registry.INSTRUMENTS:
        assert instrument.read is not None, instrument.name
        reading = instrument.read(tmp_path)
        assert reading.measured is None and reading.eligible is None, instrument.name
        assert reading.reason, instrument.name


def test_an_empty_store_is_nothing_eligible_and_not_zero_percent(tmp_path: Path) -> None:
    """`claims.jsonl` that exists and holds no prediction: the defect ADR 0195 exists to kill."""
    (tmp_path / "claims.jsonl").write_text("", encoding="utf-8")
    reading = registry._claims(tmp_path)
    assert (reading.measured, reading.eligible) == (0, 0)
    lines, _code = registry.render(registry.INSTRUMENTS, tmp_path)
    claims_line = next(line for line in lines if line.startswith("claims"))
    assert "0/0 — UNKNOWN (nothing eligible)" in claims_line
    assert "0.0 %" not in "".join(lines)


def test_the_claims_row_reads_the_register_rather_than_a_constant(tmp_path: Path) -> None:
    """Two predictions, none judged: 0/2. Five with five judged: 5/5. A constant can do neither."""
    _claims_register(tmp_path / "claims.jsonl", 2, 0)
    assert _pair(registry._claims(tmp_path)) == (0, 2)
    _claims_register(tmp_path / "claims.jsonl", 5, 5)
    assert _pair(registry._claims(tmp_path)) == (5, 5)


def test_the_law_row_counts_enforceable_rules_from_the_page(tmp_path: Path) -> None:
    """A rule is enforceable when its status line is `LANDED @ <sha>`, not when a heading exists."""
    page = tmp_path / "docs" / "harness" / "LAW-QUEUE.md"
    page.parent.mkdir(parents=True)
    page.write_text(
        "# Rules\n\n"
        "## 1 · one\n**LANDED @ abc123**\n\nbody\n\n"
        "## 2 · two\n**PROSE**\n\nbody\n\n"
        "## 3 · three\n**UNMERGED @ lane/x**\n\nbody\n\n"
        "## 4 · four\n**PROSE**\n\nbody\n",
        encoding="utf-8",
    )
    assert _pair(registry._law(tmp_path)) == (1, 4)
    lines, code = registry.render((registry.INSTRUMENTS[3],), tmp_path)
    assert lines[1].endswith("1/4 — UNKNOWN (below 0.80)"), lines[1]
    assert code == 0


def test_a_name_with_no_callable_is_unregistered_and_red() -> None:
    """The first ratchet: a row the count gained without a way to compute its numbers is exit 1."""
    lines, code = registry.render((registry.Instrument("newgate", "rate", None),), ROOT)
    assert code == 1
    assert lines[0] == (
        "denominator: 1 instrument(s) · 0 DENOMINATED · 0 PARTIAL · 0 UNKNOWN"
        " · 1 UNREGISTERED · 0 CRASHED"
    )
    assert "UNREGISTERED" in lines[1]


def test_a_contradiction_is_red_and_not_counted_as_denominated() -> None:
    """An instrument that over-counts must not look fine: 16/15 is exit 1, not a 106 % rate."""
    over = registry.Instrument("over", "counted", lambda _root: registry.Reading(16, 15))
    lines, code = registry.render((over,), ROOT)
    assert code == 1
    assert lines[1].endswith("16/15 — CONTRADICTION"), lines[1]
    assert "0 DENOMINATED" in lines[0]


def test_the_real_tree_prints_a_denominator_or_a_reason_for_every_row() -> None:
    """On the tree this test runs in: seven rows, every one with a fraction or an UNKNOWN+reason."""
    lines, code = registry.render(registry.INSTRUMENTS, ROOT)
    assert code == 0, lines
    assert lines[0].startswith("denominator: 7 instrument(s) · ")
    assert "0 UNREGISTERED" in lines[0] and "0 CRASHED" in lines[0]
    rows = lines[1:-1]
    assert len(rows) == 7, lines
    for line in rows:
        assert "/" in line, line
        assert "UNKNOWN (" in line or "%) " in line, line
    counted = sum(int(part.split()[0]) for part in lines[0].split("·")[1:])
    assert counted == 7, lines[0]
    assert lines[-1].startswith("stores: measured tree "), lines[-1]


def test_the_gate_prints_the_header_and_the_rows_through_make() -> None:
    """One command, and it is `make denominator`: a registry nothing invokes nobody reads."""
    done = subprocess.run(  # noqa: S603 - fixed argv, no shell; make is on PATH
        [MAKE, "-s", "denominator"], cwd=ROOT, capture_output=True, text=True, timeout=300
    )
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.startswith("denominator: 7 instrument(s) · "), done.stdout[:400]
    assert "UNREGISTERED" in done.stdout


def test_an_unknown_name_is_refused_rather_than_a_quiet_empty_page() -> None:
    """`--only` with a name nothing registers is exit 2: a filter that prints nothing is green for
    the wrong reason, and `make selftest` needs this refusal to prove the instrument can refuse."""
    done = subprocess.run(
        [sys.executable, "scripts/denominator.py", "--only", "no-such-instrument"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert done.returncode == 2, done.stdout + done.stderr
    assert "no instrument named 'no-such-instrument'" in done.stderr
    assert "claims, reviews, receipts, law, trial, quick, lake" in done.stderr


def test_only_prints_the_one_row_asked_for() -> None:
    done = subprocess.run(
        [sys.executable, "scripts/denominator.py", "--only", "claims"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("denominator: 1 instrument(s) · "), done.stdout


# --- the eight findings of the review of `lane/denominator` ---------------------------------------


def test_the_quick_row_names_its_population_instead_of_printing_over_one(tmp_path: Path) -> None:
    """Finding 1: `4/1241` counted a harness file over `backend/app` + `frontend/src`.

    The ADR's row speaks for harness + scripts; `coverage_collect` speaks for the backend and the
    frontend. Two sets that do not contain each other cannot be one fraction, so the row says which
    two they are — and never prints `4/1241`.
    """
    (tmp_path / "harness" / "bin").mkdir(parents=True)
    (tmp_path / "harness" / "bin" / "tdt_test_visibility").mkdir(parents=True)
    gate = tmp_path / "harness" / "bin" / "tdt_test_visibility" / "coverage_collect.py"
    gate.write_text("x = 1\n", encoding="utf-8")
    backend = tmp_path / "backend" / "app"
    backend.mkdir(parents=True)
    (backend / "service.py").write_text("x = 1\n", encoding="utf-8")
    (backend / "other.py").write_text("x = 1\n", encoding="utf-8")
    _lake_at(
        tmp_path,
        {
            "harness/bin/tdt_test_visibility/coverage_collect.py": ["harness/bin/tdt_test_visibility/t.py::a"],
            "backend/app/service.py": ["backend/tests/test_service.py::b"],
        },
    )
    reading = registry._quick(tmp_path)
    assert (reading.measured, reading.eligible) == (None, None), reading
    assert "harness + scripts (1 recordable file(s) here)" in reading.reason, reading.reason
    assert "lake covers 1 of them" in reading.reason, reading.reason
    assert "speaks for 2 file(s) under backend/app + frontend/src" in reading.reason, reading.reason
    assert "2 run(s) and 1 sha(s)" in reading.reason, reading.reason
    assert reading.store == "newest row 2026-12-15 09:29:00", reading.store
    lines, _code = registry.render((registry.INSTRUMENTS[5],), tmp_path)
    assert _row(lines, "quick").startswith("quick        recordable   ? / ? — UNKNOWN ("), lines
    assert "1/2" not in lines[1], lines[1]


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root reads anything")
def test_an_unreadable_store_is_not_an_empty_store(tmp_path: Path) -> None:
    """Finding 2: `_jsonl` swallowed `OSError`, so permission denied printed `nothing eligible`."""
    register = tmp_path / "claims.jsonl"
    _claims_register(register, 2, 0)
    register.chmod(0o000)
    try:
        reading = registry._claims(tmp_path)
    finally:
        register.chmod(0o600)
    assert (reading.measured, reading.eligible) == (None, None), reading
    assert "unreadable" in (reading.reason or ""), reading.reason
    assert "nothing eligible" not in (reading.reason or ""), reading.reason


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root reads anything")
def test_an_unreadable_control_cut_is_not_a_cut_with_no_lane(tmp_path: Path) -> None:
    """The same lie in the trial row: `holds no lane` was printed for a file nobody could open."""
    cut = tmp_path / "evidence" / "trial" / "control.jsonl"
    cut.parent.mkdir(parents=True)
    cut.write_text(json.dumps({"lane": "lane-a", "routed_broad": True}) + "\n", encoding="utf-8")
    cut.chmod(0o000)
    try:
        reading = registry._trial(tmp_path)
    finally:
        cut.chmod(0o600)
    assert (reading.measured, reading.eligible) == (None, None), reading
    assert "unreadable" in (reading.reason or ""), reading.reason
    assert "holds no lane" not in (reading.reason or ""), reading.reason


def test_one_torn_line_plus_one_good_row_is_never_a_perfect_score(tmp_path: Path) -> None:
    """Finding 3: `1/1 (100.0 %)` landed DENOMINATED after `read_rows` reported a torn line."""
    runs = tmp_path / ".cache" / "tdt-visibility" / "runs"
    runs.mkdir(parents=True)
    (runs / "receipts.jsonl").write_text(
        json.dumps({"ts": "2026-12-15T01:00Z", "cpu_s": 1.5, "cmd": "pytest"}) + "\n"
        '{"ts": "2026-12-15T01:01Z", "cpu_s": 2.0, "cmd": "a half-writ\n',
        encoding="utf-8",
    )
    reading = registry._receipts(tmp_path)
    assert (reading.measured, reading.eligible) == (1, 1), reading
    assert "1 of 2 line(s) unreadable" in (reading.reason or ""), reading.reason
    lines, code = registry.render((registry.INSTRUMENTS[2],), tmp_path)
    assert "100.0 %" not in lines[1], lines[1]
    assert "1 of 2 line(s) unreadable" in lines[1], lines[1]
    assert "0 DENOMINATED" in lines[0], lines[0]
    assert code == 0, lines


def test_a_row_below_a_floor_it_did_not_declare_is_partial_and_not_a_failure() -> None:
    """Finding 4: 329/414 is 79.5 %, and it is a measurement when no floor was declared."""
    partial = registry.Instrument("partial", "counted", lambda _root: registry.Reading(329, 414))
    lines, code = registry.render((partial,), ROOT)
    assert lines[1].endswith("329/414 (79.5 %) — PARTIAL"), lines[1]
    assert "1 PARTIAL" in lines[0] and "0 UNKNOWN" in lines[0] and "0 DENOMINATED" in lines[0]
    assert code == 0, lines


def test_a_row_that_declares_its_floor_is_certified_at_80_and_refused_at_79_5() -> None:
    """The other half: a population that can change gets a verdict, and a floor is a floor."""
    below = registry.Instrument("below", "rules", lambda _root: registry.Reading(329, 414), 0.80)
    at = registry.Instrument("at", "rules", lambda _root: registry.Reading(332, 415), 0.80)
    lines, _code = registry.render((below,), ROOT)
    assert lines[1].endswith("329/414 — UNKNOWN (below 0.80)"), lines[1]
    lines, _code = registry.render((at,), ROOT)
    assert lines[1].endswith("332/415 (80.0 %)"), lines[1]


def test_the_registry_does_not_declare_one_floor_for_seven_instruments() -> None:
    """Two of the three kinds cannot reach a floor: append-only (`claims`, `receipts`) and
    undecidable (`reviews`, `lake`) declare none, and the enumerable pair declares `FLOOR`."""
    floors = {row.name: row.floor for row in registry.INSTRUMENTS}
    assert floors == {
        "claims": None,
        "reviews": None,
        "receipts": None,
        "law": registry.FLOOR,
        "trial": registry.FLOOR,
        "quick": None,
        "lake": None,
    }, floors


def test_a_producer_that_raises_is_not_measured_and_the_gate_is_red() -> None:
    """Finding 6: a dead row printed a clean UNKNOWN at exit 0, which is the one thing a gate is
    for. A crash is a bug in the row, not a measurement of absence."""
    def boom(_root: Path) -> registry.Reading:
        raise RuntimeError("store exploded")

    lines, code = registry.render((registry.Instrument("boom", "raises", boom),), ROOT)
    assert code == 1, lines
    assert "NOT MEASURED — the reading raised RuntimeError: store exploded" in lines[1], lines[1]
    assert "1 CRASHED" in lines[0], lines[0]


def test_every_row_that_reads_a_store_prints_the_store_age(tmp_path: Path) -> None:
    """Finding 7: `quick` moved 403/1241 -> 4/1241 in 14 minutes with no code change and no age."""
    receipts = tmp_path / ".cache" / "tdt-visibility" / "runs" / "receipts.jsonl"
    receipts.parent.mkdir(parents=True)
    receipts.write_text(
        json.dumps({"ts": "2026-12-14T01:00Z", "cpu_s": 1.0})
        + "\n"
        + json.dumps({"ts": "2026-12-15T09:29Z", "cpu_s": 2.0})
        + "\n",
        encoding="utf-8",
    )
    assert registry._receipts(tmp_path).store == "newest row 2026-12-15T09:29Z"
    _claims_register(tmp_path / "claims.jsonl", 2, 1)
    assert registry._claims(tmp_path).store and "2026-12-14T12:00Z" in registry._claims(tmp_path).store
    cut = tmp_path / "evidence" / "trial" / "control.jsonl"
    cut.parent.mkdir(parents=True)
    cut.write_text(json.dumps({"lane": "lane-a", "routed_broad": True}) + "\n", encoding="utf-8")
    assert registry._trial(tmp_path).store == registry.NO_TIMESTAMP
    lines, _code = registry.render((registry.INSTRUMENTS[2],), tmp_path)
    assert "· newest row 2026-12-15T09:29Z" in lines[1], lines[1]


def test_the_page_prints_the_store_path_so_a_worktree_is_not_a_surprise() -> None:
    """Finding 8: the shared lake resolves to the main checkout and nothing said so."""
    lines, _code = registry.render(registry.INSTRUMENTS, ROOT)
    footer = lines[-1]
    assert footer.startswith("stores: measured tree "), footer
    assert "tdt-visibility" in footer, footer
    assert str(registry._shared(ROOT)) in footer, footer


# --- the ratchet ADR 0195 obligation 4 promised ---------------------------------------------------


def test_a_bare_rate_is_counted_and_a_denominated_one_is_not(tmp_path: Path) -> None:
    """The counter reds a rate with no count beside it, on the same *statement*, not the same line:
    a spread f-string is the case a per-line grep gets wrong."""
    (tmp_path / "bare.py").write_text(
        "hits, total = 3, 4\nshare = hits / total\n"
        'print(f"{share * 100:.0f}%")\n'
        'print(f"  {hits * 100:>5.0f}% of the cases")\n',
        encoding="utf-8",
    )
    (tmp_path / "denominated.py").write_text(
        "hits, total = 3, 4\n"
        "print(\n"
        '    f"{hits} hits / "\n'
        '    f"{total} total = {hits / total:.0%}"\n'
        ")\n",
        encoding="utf-8",
    )
    bare, total = registry.rate_lines(tmp_path)
    assert [path.split("/")[-1] for path in bare] == ["bare.py:3", "bare.py:4"], bare
    assert total == 3, (bare, total)


def test_the_counter_is_honest_about_the_rate_it_cannot_see(tmp_path: Path) -> None:
    """A percentage whose denominator is a name formatted elsewhere is *not* caught. Said plainly,
    because a ratchet that overstates its reach is the defect it exists to count."""
    (tmp_path / "blind.py").write_text(
        "caught, replayable, hits, total = 3, 4, 3, 4\n"
        'print(f"{round(100 * caught / replayable)} %")\n'
        'print(f"{hits * 100 / total:.0f}%")\n',
        encoding="utf-8",
    )
    bare, total = registry.rate_lines(tmp_path)
    assert total == 2, total
    assert bare == [], "the audit reads text: it cannot tell that this denominator is never printed"


def test_a_bare_rate_added_to_the_tree_is_exit_one() -> None:
    """Finding 5: the registry counted rows in a list while the ADR counted rates in the tree."""
    line, code = registry.rate_audit(ROOT)
    assert code == 0, line
    assert line.startswith("bare rates: "), line
    assert " of " in line and "baseline " in line, line
    assert "cannot see" in line, line
    baseline = registry._baseline(ROOT)
    assert baseline > 0, "a baseline of zero would mean this tree prints no bare rate at all"
