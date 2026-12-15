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
| a declared floor | one floor for six instruments, so every tree printed UNKNOWN |
| the real tree | a registry that is green because every row is UNKNOWN on any tree |
| the bare-rate ratchet | the eighth bare rate landing unwatched (ADR obligation 4) |
| a date format | `%b` counted as a bare percentage; seven offenders, none of them true |
| a count baseline | an appearance and a disappearance cancelling to the same number |
| the law fixture | a parse that counts headings instead of statuses |
| the claims fixture | a row that hard-codes 3/8 instead of reading the register |
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import scripts.denominator as registry  # noqa: E402
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: `make` on PATH, resolved once: a bare name is a partial executable path to a linter.
MAKE = shutil.which("make") or "make"


def _text(ran: proc.Ran) -> tuple[str, str]:
    """`proc.run` types both streams `str | bytes`; every child here is asked for text."""
    assert isinstance(ran.stdout, str) and isinstance(ran.stderr, str), "proc.run(text=True)"
    return ran.stdout, ran.stderr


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


def _instrument(name: str) -> registry.Instrument:
    """One registered row by name: an index into `INSTRUMENTS` moves when a row is deleted."""
    return next(row for row in registry.INSTRUMENTS if row.name == name)


def _lake_at(root: Path, files: dict[str, list[str]]) -> Path:
    """A lake where the real queries run: runs with `collected_at`, a coverage row per source."""
    import duckdb

    lake = root / ".cache" / "tdt-visibility" / "visibility.duckdb"
    lake.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(lake))
    conn.execute(
        "CREATE TABLE coverage_runs(run_id TEXT, ok BOOLEAN, collected_at TIMESTAMP, runner TEXT)"
    )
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
    lines, code = registry.render((_instrument("law"),), tmp_path)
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
    assert lines[0].startswith("denominator: 6 instrument(s) · ")
    assert "0 UNREGISTERED" in lines[0] and "0 CRASHED" in lines[0]
    rows = lines[1:-1]
    assert len(rows) == 6, lines
    for line in rows:
        assert "/" in line, line
        assert "UNKNOWN (" in line or "%) " in line, line
    counted = sum(int(part.split()[0]) for part in lines[0].split("·")[1:])
    assert counted == 6, lines[0]
    assert lines[-1].startswith("stores: measured tree "), lines[-1]


def test_the_gate_prints_the_header_and_the_rows_through_make() -> None:
    """One command, and it is `make denominator`: a registry nothing invokes nobody reads."""
    done = proc.run([MAKE, "-s", "denominator"], cwd=ROOT, timeout=300)
    out, err = _text(done)
    assert done.code == 0, err[-2000:]
    assert out.startswith("denominator: 6 instrument(s) · "), out[:400]
    assert "UNREGISTERED" in out


def test_an_unknown_name_is_refused_rather_than_a_quiet_empty_page() -> None:
    """`--only` with a name nothing registers is exit 2: a filter that prints nothing is green for
    the wrong reason, and `make selftest` needs this refusal to prove the instrument can refuse."""
    done = proc.run(
        [sys.executable, "scripts/denominator.py", "--only", "no-such-instrument"],
        cwd=ROOT,
        timeout=300,
    )
    out, err = _text(done)
    assert done.code == 2, out + err
    assert "no instrument named 'no-such-instrument'" in err
    assert "claims, reviews, receipts, law, trial, lake" in err


def test_only_prints_the_one_row_asked_for() -> None:
    done = proc.run(
        [sys.executable, "scripts/denominator.py", "--only", "claims"], cwd=ROOT, timeout=300
    )
    out, err = _text(done)
    assert done.code == 0, err
    assert out.startswith("denominator: 1 instrument(s) · "), out


# --- the eight findings of the review of `lane/denominator` ---------------------------------------


def test_the_quick_row_is_gone_and_its_facts_are_the_fast_gates() -> None:
    """Review, last section: after the fix `quick` printed `? / ?` and no fraction — a status
    paragraph inside a registry of denominators. The facts stay; the row goes.

    The two populations are real and are counted from the tree, never from the lake: what
    `coverage_collect` can speak for (`backend/app` + `frontend/src`) and what it skips by
    construction (`harness/` + `scripts/`), which is what `make quick`'s affected stage cannot see.
    """
    assert "quick" not in {row.name for row in registry.INSTRUMENTS}
    line = registry.recordable_line(ROOT)
    assert re.match(r"recordable: \d+ file\(s\) under harness/ \+ scripts/", line), line
    assert re.search(r"\d+ under backend/app \+ frontend/src", line), line
    assert "? / ?" not in line and "fraction over the wrong population" in line, line


def test_make_quick_prints_the_population_the_deleted_row_held() -> None:
    """ADR 0195's Consequences puts the sentence in `make quick`: the recipe is where it lands, and
    the helper it runs is the one the row used (`_recordable`)."""
    recipe = (ROOT / "Makefile").read_text(encoding="utf-8")
    quick = recipe.split("\nquick:\n", 1)[1].split("\n\n", 1)[0]
    assert "recordable_line" in quick, quick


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


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root reads anything")
def test_an_unreadable_ledger_is_not_a_ledger_with_no_row(tmp_path: Path) -> None:
    """Review of `lane/denominator-truth` §4: `reviews` printed `0 ledger row(s), 0 counted` for a
    file nobody could open — the shape the review caught lying and left untested."""
    ledger = tmp_path / "evidence" / "reviews.jsonl"
    ledger.parent.mkdir(parents=True)
    ledger.write_text(
        json.dumps({"at": "2026-12-15T02:02Z", "reviewer": "lane-a"}) + "\n", encoding="utf-8"
    )
    ledger.chmod(0o000)
    try:
        reading = registry._reviews(tmp_path)
    finally:
        ledger.chmod(0o600)
    assert (reading.measured, reading.eligible) == (None, None), reading
    assert "unreadable" in (reading.reason or ""), reading.reason
    assert "ledger row(s)" not in (reading.reason or ""), reading.reason


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root reads anything")
def test_an_unreadable_receipts_store_is_not_nothing_eligible(tmp_path: Path) -> None:
    """The same lie in `receipts`: `0/0 — UNKNOWN (nothing eligible)` for a file nobody could read.

    The shape the review caught lying and left untested: `_jsonl` swallowed the `OSError` and the
    row printed an empty store's answer for a store that was there all along.
    """
    runs = tmp_path / ".cache" / "tdt-visibility" / "runs"
    runs.mkdir(parents=True)
    receipts = runs / "receipts.jsonl"
    receipts.write_text(
        json.dumps({"ts": "2026-12-15T09:44Z", "cpu_s": 1.0}) + "\n", encoding="utf-8"
    )
    receipts.chmod(0o000)
    try:
        reading = registry._receipts(tmp_path)
    finally:
        receipts.chmod(0o600)
    assert (reading.measured, reading.eligible) == (None, None), reading
    assert "unreadable" in (reading.reason or ""), reading.reason
    assert "nothing eligible" not in (reading.reason or ""), reading.reason
    lines, code = registry.render((_instrument("receipts"),), tmp_path)
    assert "0/0" not in lines[1], lines[1]
    assert code == 0, lines


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root reads anything")
def test_an_unreadable_lake_is_not_a_lake_with_no_run(tmp_path: Path) -> None:
    """A lake nobody can open is not an empty lake: `no coverage run has been ingested` is a
    measurement of the store, and permission denied is not one."""
    lake = _lake_at(tmp_path, {"backend/app/service.py": ["backend/tests/test_service.py::b"]})
    lake.chmod(0o000)
    try:
        reading = registry._lake(tmp_path)
    finally:
        lake.chmod(0o600)
    assert (reading.measured, reading.eligible) == (None, None), reading
    assert "the lake did not open" in (reading.reason or ""), reading.reason
    assert "no coverage run has been ingested" not in (reading.reason or ""), reading.reason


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
    lines, code = registry.render((_instrument("receipts"),), tmp_path)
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


def test_the_registry_does_not_declare_one_floor_for_six_instruments() -> None:
    """Two of the three kinds cannot reach a floor: append-only (`claims`, `receipts`) and
    undecidable (`reviews`, `lake`) declare none — and so does a **frozen** population, which is
    `trial` (finding 2: 4/16 of a cut that can never change against a floor it can never reach).
    Only `law` declares `FLOOR`, because a rule's status can actually move."""
    floors = {row.name: row.floor for row in registry.INSTRUMENTS}
    assert floors == {
        "claims": None,
        "reviews": None,
        "receipts": None,
        "law": registry.FLOOR,
        "trial": None,
        "lake": None,
    }, floors


def test_the_trial_row_is_partial_because_a_frozen_cut_can_never_reach_a_floor() -> None:
    """Finding 2: `Instrument(… Reading(1, 1000), 0.80)` printed `1/1000 — UNKNOWN (below 0.80)` at
    exit 0 — a permanent UNKNOWN that looks like a broken store. The amendment's own rule (a floor
    only where the measured set can change) convicts the `trial` row, whose cut is frozen."""
    assert _instrument("trial").floor is None
    cut = registry.Instrument("trial", "routed", lambda _root: registry.Reading(4, 16))
    lines, code = registry.render((cut,), ROOT)
    assert lines[1].endswith("4/16 (25.0 %) — PARTIAL"), lines[1]
    assert code == 0, lines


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
    store = registry._claims(tmp_path).store
    assert store and "2026-12-14T12:00Z" in store
    cut = tmp_path / "evidence" / "trial" / "control.jsonl"
    cut.parent.mkdir(parents=True)
    cut.write_text(json.dumps({"lane": "lane-a", "routed_broad": True}) + "\n", encoding="utf-8")
    assert registry._trial(tmp_path).store == registry.NO_TIMESTAMP
    lines, _code = registry.render((_instrument("receipts"),), tmp_path)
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


def test_a_date_format_is_not_a_rate(tmp_path: Path) -> None:
    """Finding 5(a): `%a`/`%b`/`%A` are `strftime` directives, not percentages. Three of the seven
    "offenders" were date formats, so the counter was counting the wrong thing."""
    (tmp_path / "dates.py").write_text(
        "from datetime import date\n"
        "d = date(2026, 12, 15)\n"
        'a = f"{d:%a} {d.day} {d:%b}"\n'
        'b = f"{d:%A %d %B %Y}"\n'
        'c = f"{d:%Y-%m-%dT%H:%MZ}"\n',
        encoding="utf-8",
    )
    assert registry.rate_lines(tmp_path) == ([], 0)


def test_a_count_printed_beside_the_rate_carries_the_denominator(tmp_path: Path) -> None:
    """Finding 5(b): the defect the counter exists for is a rate whose count is printed *elsewhere*
    or not at all. `claims.py` printed `{n:>3}` and `{hit * 100:>5.0f}%` in one statement, and the
    counter called it bare because `{n:>3}` is not a division."""
    (tmp_path / "score.py").write_text(
        "name, n, hit, brier = 'lane-a', 7, 3, 0.14\n"
        'print(f"  {name:<18} {n:>3} {hit * 100:>5.0f}% {brier:>7.4f}")\n',
        encoding="utf-8",
    )
    assert registry.rate_lines(tmp_path) == ([], 1)


def test_a_division_inside_the_rate_does_not_print_its_count(tmp_path: Path) -> None:
    """The real defect, caught: the population is divided by and never printed."""
    (tmp_path / "blind.py").write_text(
        'hits, total = 3, 4\nprint(f"{hits * 100 / total:.0f}%")\n', encoding="utf-8"
    )
    assert registry.rate_lines(tmp_path) == (["blind.py:2"], 1)


def test_a_second_rate_on_the_statement_is_not_a_denominator(tmp_path: Path) -> None:
    """Two rates on one line denominate neither: one percentage is not the other's population."""
    (tmp_path / "pair.py").write_text(
        'a, b = 0.2, 0.3\nprint(f"{a:.0%} of {b:.0%}")\n', encoding="utf-8"
    )
    assert registry.rate_lines(tmp_path) == (["pair.py:2"], 2)


def test_dot_format_and_plus_percent_are_invisible_and_the_line_says_so(tmp_path: Path) -> None:
    """Finding 5(d): the blindness is stated where a reader sees it — on the page and in the
    baseline — because a ratchet that overstates its reach is the defect it exists to count."""
    (tmp_path / "invisible.py").write_text(
        'x = 0.5\nprint("{:.0%}".format(x))\nprint(str(round(x * 100)) + "%")\n',
        encoding="utf-8",
    )
    assert registry.rate_lines(tmp_path) == ([], 0)
    line, code = registry.rate_audit(tmp_path)
    assert code == 0, line
    assert ".format" in line and "str(round" in line, line
    assert ".format" in json.loads((ROOT / registry.BASELINE_FILE).read_text())["cannot_see"]


def _baseline_at(root: Path, places: list[str]) -> None:
    """A baseline file in the shape the gate reads: a set of `path:line`, never a count."""
    target = root / registry.BASELINE_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {
                "measured": "2026-12-15",
                "offenders_at_measurement": places,
                "note": "a test fixture",
                "cannot_see": "",
            }
        ),
        encoding="utf-8",
    )


def test_an_appearance_reds_even_when_another_offender_vanished(tmp_path: Path) -> None:
    """Finding 5(c): the baseline was a bare count, so three offenders appearing while three
    vanished left it at 7 and green. A set cannot cancel an appearance with a disappearance."""
    _baseline_at(tmp_path, ["gone.py:9"])
    (tmp_path / "fresh.py").write_text('x = 0.5\nprint(f"{x:.0%}")\n', encoding="utf-8")
    line, code = registry.rate_audit(tmp_path)
    assert code == 1, line
    assert "fresh.py:2" in line, line
    assert "gone.py:9" in line, line


def test_a_disappearance_alone_is_green_and_named_but_not_used_up(tmp_path: Path) -> None:
    """A fall is a win and is said out loud; it takes its own place with it, nothing else."""
    _baseline_at(tmp_path, ["gone.py:9"])
    line, code = registry.rate_audit(tmp_path)
    assert code == 0, line
    assert "gone.py:9" in line and "take it out" in line, line
    assert registry._baseline(tmp_path) == {"gone.py:9"}


def test_the_baseline_is_a_set_of_places_and_not_a_number() -> None:
    """Fields finding 5(c) on the real file: a count cannot see membership."""
    data = json.loads((ROOT / registry.BASELINE_FILE).read_text(encoding="utf-8"))
    assert isinstance(data["offenders_at_measurement"], list), data
    assert "bare_rate_lines" not in data, data


def test_a_bare_rate_added_to_the_tree_is_exit_one() -> None:
    """Finding 5: the registry counted rows in a list while the ADR counted rates in the tree."""
    line, code = registry.rate_audit(ROOT)
    assert code == 0, line
    assert line.startswith("bare rates: "), line
    assert " of " in line and "baseline " in line, line
    assert "cannot see" in line, line
    bare, _total = registry.rate_lines(ROOT)
    assert set(bare) <= registry._baseline(ROOT), sorted(set(bare) - registry._baseline(ROOT))


def test_make_reports_two_and_the_recipe_echoes_the_childs_one(tmp_path: Path) -> None:
    """Review §6: "`make denominator` exits 1" is false — `make` returns **2** for any failed
    recipe. The gate's own code is the child's, repeated on the recipe's last stderr line; this
    asserts the child's 1 and names make's 2 as make's."""
    (tmp_path / "fresh.py").write_text('x = 0.5\nprint(f"{x:.0%}")\n', encoding="utf-8")
    done = proc.run([MAKE, "-s", "denominator", f"ARGS=--root {tmp_path}"], cwd=ROOT, timeout=300)
    out, err = _text(done)
    assert out  # the child's own page, not only its exit
    echo = [line for line in err.splitlines() if line.startswith("denominator: exit ")]
    assert echo, err[-2000:]
    assert echo[-1].startswith("denominator: exit 1 —"), echo[-1]
    assert done.code == 2, (done.code, "make's own status, not the gate's")
