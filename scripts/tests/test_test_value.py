"""What this tool is worth is what its tests refuse to let it say.

Every test below is written the way the model judges tests: it would fail if the behaviour it
names were replaced by a plausible wrong one. The wrong ones that matter here are all lies of
*confidence* — a kill called unique because the runner stopped at the first failure, a cost
called zero because the lake had no row, a test called unproven because the model never looked
at its module, a declaration honoured because a comment existed rather than because it gave a
reason.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import mutation_probe as probe  # noqa: E402  # pyrefly: ignore[missing-import]
import test_value as tv  # noqa: E402  # pyrefly: ignore[missing-import]
import value_report  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

MODULE = "backend/app/demo/thing.py"
OTHER = "backend/app/demo/other.py"


def kill_map(module: str = MODULE, *, all_killers: bool = True, mutants=()) -> dict:
    return {
        "tool": "mutation_probe",
        "module": module,
        "sha": "0" * 40,
        "at": "2026-12-14T00:00:00Z",
        "source": "lake",
        "all_killers": all_killers,
        "mutants": list(mutants),
        "judged": 0,
        "killed": 0,
        "survived": 0,
        "invalid": 0,
        "skipped": 0,
        "seconds": 3.0,
    }


def mutant(ident: str, *, killers=(), verdict: str = "killed", files=("t/a.py",)) -> dict:
    return {
        "ident": ident,
        "line": 10,
        "kind": "cmp",
        "note": "flip <",
        "verdict": verdict,
        "seconds": 1.5,
        "files": list(files),
        "killers": list(killers),
    }


def write(tmp: Path, name: str, doc: dict) -> Path:
    path = tmp / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def corpus(tmp: Path, caught: dict[str, list[str]]) -> Path:
    defects = [
        {
            "sha": sha,
            "verdict": "caught",
            "tests": [],
            "evidence": {"failed": list(nodeids)},
        }
        for sha, nodeids in caught.items()
    ]
    return write(tmp, "corpus.json", {"measured": {"at": "x"}, "sample": {}, "defects": defects})


def lake(tmp: Path, rows) -> Path:
    """A real lake file with the writer's own DDL: the reader is tested against the writer."""
    import duckdb

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness" / "bin"))
    from tdt_test_visibility import lake as lake_module

    path = tmp / "visibility.duckdb"
    conn = duckdb.connect(str(path))
    lake_module.ensure_schema(conn)
    for index, (nodeid, file, total_ms, outcome) in enumerate(rows):
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, line, outcome, total_ms, attempt)"
            " VALUES (?, ?, ?, 1, ?, ?, 1)",
            [f"r{index}", nodeid, file, outcome, total_ms],
        )
    conn.close()
    return path


def measured(
    tmp: Path, documents, *, collected, caught=None, rows=(), memory=(), tests=None
) -> tv.Report:
    """`measure()` over fixtures only: no repo file is read unless a test asks for it."""
    maps = [write(tmp, f"map{index}.json", doc) for index, doc in enumerate(documents)]
    return tv.measure(
        kill_maps=maps,
        corpus=corpus(tmp, caught or {}),
        lake=lake(tmp, rows),
        memory=_memory(tmp, memory),
        collected=collected,
        tests=tests or [],
        app=tmp / "app",
    )


def _memory(tmp: Path, rows) -> Path:
    path = tmp / "memory.jsonl"
    path.write_text(
        "".join(
            json.dumps({"file": file, "seconds": seconds, "peak_mb": peak}) + "\n"
            for file, seconds, peak in rows
        ),
        encoding="utf-8",
    )
    return path


def by_id(report) -> dict:
    return {row.nodeid: row for row in report.rows}


# --- the four classes, each pinned to the lie it replaces ------------------------------------


def test_a_mutant_only_one_test_kills_makes_that_test_load_bearing(tmp_path: Path) -> None:
    report = measured(
        tmp_path,
        [kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])],
        collected=["t/a.py::test_one", "t/a.py::test_two"],
    )
    one = by_id(report)["t/a.py::test_one"]
    two = by_id(report)["t/a.py::test_two"]
    assert (one.klass, one.unique, one.reason) == ("load-bearing", 1, "unique-kill")
    assert (two.klass, two.unique) == ("unproven", 0)


def test_a_shared_kill_is_never_unique_and_the_loser_of_a_subset_is_redundant(
    tmp_path: Path,
) -> None:
    """Two tests with the same kill-set are redundant *for that module* — and the one whose
    kill-set is a strict subset loses, because the other already covers every break it notices."""
    report = measured(
        tmp_path,
        [
            kill_map(
                mutants=[
                    mutant("cmp@10#0", killers=["t/a.py::test_one", "t/a.py::test_two"]),
                    mutant("cmp@20#0", killers=["t/a.py::test_one"]),
                ]
            )
        ],
        collected=["t/a.py::test_one", "t/a.py::test_two"],
    )
    rows = by_id(report)
    assert rows["t/a.py::test_one"].klass == "load-bearing"  # killed 20 alone: unique
    assert rows["t/a.py::test_two"].klass == "redundant"
    assert "subset" in rows["t/a.py::test_two"].reason


def test_two_tests_with_the_same_kill_set_are_named_so_only_one_is_kept(tmp_path: Path) -> None:
    report = measured(
        tmp_path,
        [
            kill_map(
                mutants=[
                    mutant("cmp@10#0", killers=["t/a.py::test_one", "t/a.py::test_two"]),
                    mutant("cmp@20#0", killers=["t/a.py::test_one", "t/a.py::test_two"]),
                ]
            )
        ],
        collected=["t/a.py::test_one", "t/a.py::test_two"],
        rows=[("t/a.py::test_one", "t/a.py", 900, "passed")],
    )
    rows = by_id(report)
    # An unknown cost is not a cheap cost, so the test whose cost is *known* is the keeper and
    # the twin is the candidate — the reverse would rank blindness as a bargain.
    # Neither twin earns anything unique: the keeper is *unproven* (it proves nothing no other
    # test proves) and names its twin; the twin is the redundant one.
    assert rows["t/a.py::test_one"].klass == "unproven"
    assert any("twin-keeper" in line for line in rows["t/a.py::test_one"].unseen)
    assert rows["t/a.py::test_two"].klass == "redundant"
    assert "twin" in rows["t/a.py::test_two"].reason


def test_a_defect_catch_makes_a_test_load_bearing(tmp_path: Path) -> None:
    report = measured(
        tmp_path,
        [kill_map(mutants=[])],
        collected=["t/a.py::test_one"],
        caught={"e1258f9": ["t/a.py::test_one"]},
    )
    one = by_id(report)["t/a.py::test_one"]
    assert one.klass == "load-bearing"
    assert (one.reason, one.defects) == ("defect-catch", ("e1258f9",))


def test_a_test_outside_every_kill_map_is_unmeasured_not_unproven(tmp_path: Path) -> None:
    """The single most dangerous confusion: a test in a module no one mutated is *unmeasured*.
    Calling it unproven hands a reader a deletion list built from blindness."""
    report = measured(
        tmp_path,
        [kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])],
        collected=["t/a.py::test_one", "t/elsewhere.py::test_far"],
    )
    far = by_id(report)["t/elsewhere.py::test_far"]
    assert far.klass == "unmeasured"
    assert "no kill-map" in far.reason
    assert any("promise-level" in line for line in far.unseen)


def test_an_unproven_row_says_what_the_model_could_not_see(tmp_path: Path) -> None:
    report = measured(
        tmp_path,
        [kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])],
        collected=["t/a.py::test_one", "t/a.py::test_two"],
    )
    two = by_id(report)["t/a.py::test_two"]
    assert two.klass == "unproven"
    joined = " ".join(two.unseen)
    assert "promise-level" in joined and "accessibility" in joined
    assert "determinism" in joined and "copy tone" in joined


# --- cost: unknown is not cheap --------------------------------------------------------------


def test_unknown_cost_is_never_ranked_as_cheap(tmp_path: Path) -> None:
    report = measured(
        tmp_path,
        [kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])],
        collected=["t/a.py::test_one", "t/a.py::test_two", "t/a.py::test_three"],
        rows=[("t/a.py::test_two", "t/a.py", 4000, "passed")],
    )
    ranked = report.candidates()
    assert [one.nodeid for one in ranked.ranked] == ["t/a.py::test_two"]
    unknown = [one.nodeid for one in ranked.unranked]
    assert "t/a.py::test_three" in unknown
    assert "t/a.py::test_one" not in unknown  # load-bearing is not a candidate at all


def test_cost_is_median_over_runs_and_flake_is_named(tmp_path: Path) -> None:
    report = measured(
        tmp_path,
        [kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])],
        collected=["t/a.py::test_one", "t/a.py::test_two"],
        rows=[
            ("t/a.py::test_two", "t/a.py", 1000, "passed"),
            ("t/a.py::test_two", "t/a.py", 3000, "failed"),
            ("t/a.py::test_two", "t/a.py", 2000, "passed"),
        ],
        memory=[("t/a.py", 2.5, 240)],
    )
    two = by_id(report)["t/a.py::test_two"]
    assert two.seconds == pytest.approx(2.0)
    assert (two.peak_mb, two.flake) == (240, "1/3 failed")


def test_a_single_row_cannot_claim_a_flake_rate(tmp_path: Path) -> None:
    report = measured(
        tmp_path,
        [kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])],
        collected=["t/a.py::test_one"],
        rows=[("t/a.py::test_one", "t/a.py", 1000, "passed")],
    )
    assert by_id(report)["t/a.py::test_one"].flake == "unknown"


def test_the_ranking_prices_a_second_of_shared_value_lower_than_a_unique_kill(
    tmp_path: Path,
) -> None:
    """A redundant test that costs 3 s outranks a load-bearing test that costs 1 s only because
    it is not a candidate at all: value points price what the test uniquely protects."""
    assert tv.points(unique=1, defects=0, codes_nodeid=0, codes_file=0, declared=False) == 1.0
    assert tv.points(unique=0, defects=1, codes_nodeid=0, codes_file=0, declared=False) == 2.0
    assert tv.points(unique=0, defects=0, codes_nodeid=2, codes_file=1, declared=False) == 1.5
    assert tv.points(unique=0, defects=0, codes_nodeid=0, codes_file=0, declared=True) == 1.0


# --- refusals, declarations, granularity -----------------------------------------------------


def test_a_refusal_code_owner_is_load_bearing_and_names_the_granularity(tmp_path: Path) -> None:
    app = tmp_path / "app"
    app.mkdir()
    (app / "demo.py").write_text(
        'def f(size):\n    if size < 10:\n        return None, "small_size"\n    return 1, ""\n',
        encoding="utf-8",
    )
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_a.py").write_text(
        "def test_only():\n"
        "    assert cut(1) == (None, 'small_size')\n"
        "\ndef helper():\n"
        "    return 'small_size'\n",
        encoding="utf-8",
    )
    report = tv.measure(
        kill_maps=[write(tmp_path, "km.json", kill_map(mutants=[]))],
        corpus=corpus(tmp_path, {}),
        lake=lake(tmp_path, []),
        memory=_memory(tmp_path, []),
        collected=["test_a.py::test_only"],
        tests=[tests],
        app=app,
    )
    one = by_id(report)["test_a.py::test_only"]
    assert one.klass == "load-bearing"
    assert (one.reason, one.code_owner, one.codes) == ("refusal-code", "nodeid", ("small_size",))


def test_each_test_that_asserts_a_code_owns_it_and_a_helper_literal_belongs_to_the_file(
    tmp_path: Path,
) -> None:
    """Two witnesses are two witnesses: attributing one sentence to a whole file would make every
    test in that file load-bearing, which is the over-credit that would hide a real deletion."""
    app = tmp_path / "app"
    app.mkdir()
    (app / "demo.py").write_text(
        "def f(size):\n"
        '    if size < 10:\n        return None, "small_size"\n'
        '    if size > 90:\n        return None, "big_size"\n'
        '    return 1, ""\n',
        encoding="utf-8",
    )
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_a.py").write_text(
        "EXPECTED = 'big_size'\n"
        "\n"
        "def test_one():\n    assert 'small_size' in out\n"
        "\n"
        "def test_two():\n    assert 'small_size' in out\n"
        "\n"
        "def test_three():\n    assert out == EXPECTED\n",
        encoding="utf-8",
    )
    report = tv.measure(
        kill_maps=[write(tmp_path, "km.json", kill_map(mutants=[]))],
        corpus=corpus(tmp_path, {}),
        lake=lake(tmp_path, []),
        memory=_memory(tmp_path, []),
        collected=["test_a.py::test_one", "test_a.py::test_two", "test_a.py::test_three"],
        tests=[tests],
        app=app,
    )
    rows = by_id(report)
    assert rows["test_a.py::test_one"].codes == ("small_size",)
    assert rows["test_a.py::test_two"].codes == ("small_size",)
    assert rows["test_a.py::test_one"].code_owner == "nodeid"
    # The literal an assert *reads* lives at module level: the file is the smallest honest owner.
    assert rows["test_a.py::test_three"].codes == ("big_size",)
    assert rows["test_a.py::test_three"].code_owner == "file"


def test_a_declaration_needs_a_kind_and_a_reason(tmp_path: Path) -> None:
    report = measured(
        tmp_path,
        [kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])],
        collected=["t/a.py::test_on", "t/test_b.py::test_smoke", "t/test_c.py::test_bare"],
        tests=[_declared(tmp_path)],
    )
    rows = by_id(report)
    assert rows["t/test_b.py::test_smoke"].klass == "declared"
    assert "smoke" in rows["t/test_b.py::test_smoke"].declared
    assert rows["t/test_c.py::test_bare"].klass == "unmeasured"  # no reason, no exemption


def _declared(tmp: Path) -> Path:
    tests = tmp / "declarations"
    (tests / "t").mkdir(parents=True, exist_ok=True)
    (tests / "t" / "test_b.py").write_text(
        "# test-value: declare smoke — builds one edition end to end\n"
        "def test_smoke():\n    assert True\n",
        encoding="utf-8",
    )
    (tests / "t" / "test_c.py").write_text(
        "# test-value: declare smoke\n"
        "# nothing after the em dash\n"
        "def test_bare():\n    assert 1\n",
        encoding="utf-8",
    )
    (tests / "t" / "a.py").write_text("def test_on():\n    assert 1\n", encoding="utf-8")
    return tests


def test_a_declaration_inside_a_string_literal_is_not_a_declaration(tmp_path: Path) -> None:
    """This tool's own test file carries the syntax as a *string*; on the first run that exempted
    all 19 of its tests. A declaration is a comment someone meant, read with `tokenize`."""
    tests = tmp_path / "strings"
    (tests / "t").mkdir(parents=True)
    (tests / "t" / "test_s.py").write_text(
        'DOC = "# test-value: declare smoke — not a comment, a fixture"\n'
        "def test_s():\n    assert DOC\n",
        encoding="utf-8",
    )
    assert tv.declarations([tests]) == {}


def test_refresh_collect_is_not_a_no_op(tmp_path: Path) -> None:
    """A cache that survives an edit hides the test you just added; `--refresh-collect` must
    re-measure even when a collection is already stored."""
    tests = tmp_path / "t"
    tests.mkdir()
    (tests / "test_one.py").write_text("def test_one():\n    assert 1\n", encoding="utf-8")
    cache = tmp_path / "cache"
    first, _seconds = tv.collect([tests], cache)
    (tests / "test_two.py").write_text("def test_two():\n    assert 1\n", encoding="utf-8")
    stale, _seconds = tv.collect([tests], cache)
    fresh, _seconds = tv.collect([tests], cache, refresh=True)
    assert len(first) == 1 and len(stale) == 1 and len(fresh) == 2


# --- the exit codes: a signal that is missing is never a zero ---------------------------------


def _args(tmp: Path, *extra: str) -> list[str]:
    return [
        "--kill-maps",
        str(tmp),
        "--corpus",
        str(tmp / "corpus.json"),
        "--lake",
        str(tmp / "visibility.duckdb"),
        "--memory",
        str(tmp / "memory.jsonl"),
        "--collected",
        str(tmp / "collected.json"),
        "--cache",
        str(tmp / "cache"),
        *extra,
    ]


def test_no_kill_map_exits_2_and_names_the_command_that_builds_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = tv.main(_args(tmp_path))
    out = capsys.readouterr().out
    assert code == 2
    assert "--kill-map" in out and "mutation_probe.py" in out


def test_a_kill_map_built_with_stop_on_first_is_refused_not_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "km.json", kill_map(all_killers=False))
    corpus(tmp_path, {})
    lake(tmp_path, [("x", "x", 1, "passed")])
    _memory(tmp_path, [])
    code = tv.main(_args(tmp_path))
    out = capsys.readouterr().out
    assert code == 2
    assert "stop at the first failure" in out and "--keep-kills" in out


def test_missing_cost_rows_exit_2_rather_than_reporting_a_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "km.json", kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])]))
    corpus(tmp_path, {})
    lake(tmp_path, [])
    _memory(tmp_path, [])
    code = tv.main(_args(tmp_path))
    out = capsys.readouterr().out
    assert code == 2
    assert "cost" in out.lower() and "memory.jsonl" in out


def test_a_report_with_every_signal_present_exits_0_and_states_its_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "km.json", kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])]))
    corpus(tmp_path, {})
    lake(tmp_path, [("t/a.py::test_two", "t/a.py", 1000, "passed")])
    _memory(tmp_path, [("t/a.py", 1.0, 200)])
    (tmp_path / "collected.json").write_text(
        json.dumps({"at": "x", "seconds": 0.1, "nodeids": ["t/a.py::test_one", "t/a.py::test_two"]})
    )
    code = tv.main(_args(tmp_path, "--report"))
    out = capsys.readouterr().out
    assert code == 0
    assert "cost: 1 known / 2" in out
    assert "unproven" in out and "unmeasured" in out


def _full_signals(tmp_path: Path) -> None:
    """Every signal present, so the page is the report and not the missing-signal page."""
    write(tmp_path, "km.json", kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])]))
    corpus(tmp_path, {})
    lake(tmp_path, [("t/a.py::test_two", "t/a.py", 1000, "passed")])
    _memory(tmp_path, [("t/a.py", 1.0, 200)])
    (tmp_path / "collected.json").write_text(
        json.dumps({"at": "x", "seconds": 0.1, "nodeids": ["t/a.py::test_one", "t/a.py::test_two"]})
    )


def test_the_headline_leads_with_unmeasured_then_redundant_and_carries_the_denominator(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """ "Only 9 tests are redundant" without "of 7 167, 6 602 unmeasured" is the sentence this
    tool exists to prevent: the classes line leads with `unmeasured`, `redundant` is second, and
    the total is on the same line. THE FINDING reads in the same order."""
    _full_signals(tmp_path)
    assert tv.main(_args(tmp_path, "--report")) == 0
    page = capsys.readouterr().out
    classes = next(line for line in page.splitlines() if line.startswith("classes: "))
    assert classes.startswith("classes: unmeasured ")
    assert " · redundant " in classes
    assert classes.endswith(" of 2 tests")
    finding = page.split("THE FINDING", 1)[1].strip().splitlines()
    assert finding[0].startswith("unmeasured:") and "of 2 tests" in finding[0]
    assert finding[1].startswith("redundant:") and "of 2 tests" in finding[1]
    assert finding[2].startswith("unproven:") and "of 2 tests" in finding[2]


def test_the_report_states_the_tree_and_the_window_it_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A saved report with no commit and no dates is a number nobody can check. The lake's runs
    date the cost evidence, the kill map's `at` dates the mutation, and the tree is named."""
    import duckdb

    _full_signals(tmp_path)
    conn = duckdb.connect(str(tmp_path / "visibility.duckdb"))
    conn.execute(
        "INSERT INTO runs (run_id, started_at, finished_at, stage, exit_code, verdict,"
        " passed, failed, skipped, xfail, host)"
        " VALUES ('r1', TIMESTAMP '2026-12-14 08:00:00', TIMESTAMP '2026-12-14 08:10:00',"
        " 'verify-fast', 0, 'green', 2, 0, 0, 0, 'h')"
    )
    conn.close()
    assert tv.main(_args(tmp_path, "--json")) == 0
    document = json.loads(capsys.readouterr().out)
    measured = document["signals"]["measured"]
    assert measured["tree"], "the tree the report measured must be named"
    assert measured["kill_maps_sha"] == ["000000000"]
    assert measured["lake_runs"] == ["2026-12-14T08:00:00", "2026-12-14T08:10:00"]
    assert measured["kill_maps_at"] == ["2026-12-14T00:00:00Z", "2026-12-14T00:00:00Z"]
    assert measured["window"] == ["2026-12-14T00:00:00", "2026-12-14T08:10:00"]
    assert measured["lake"] == {"runs": 1, "at_tree": 0}
    assert tv.main(_args(tmp_path, "--report")) == 0
    page = capsys.readouterr().out.splitlines()
    first = page[2]
    assert first.startswith(f"measured: tree {measured['tree']}")
    assert "window 2026-12-14T00:00:00..2026-12-14T08:10:00" in first
    assert "1 run(s) in the lake, 0 recorded at this tree" in first
    assert page[3].strip().startswith("window edges compare kill maps (UTC +00:00)")


def test_the_kill_map_line_names_reach_and_per_module_counts_so_a_zero_is_bounded(
    tmp_path: Path,
) -> None:
    """ "0 killed in editions" read alone invites "the editions tests are worthless". The header
    must say the map came from importers (no per-line coverage rows), give each module's
    killed/survived/invalid, and THE FINDING must say a survivor is bounded by the map's reach."""
    one = kill_map("backend/app/one.py", mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])
    one.update({"judged": 1, "killed": 1, "survived": 0, "invalid": 0, "source": "importers"})
    two = kill_map("backend/app/api/v1/two.py", mutants=[mutant("cmp@20#0", verdict="survived")])
    two.update({"judged": 1, "killed": 0, "survived": 1, "invalid": 0, "source": "importers"})
    three = kill_map("backend/app/three.py", mutants=[mutant("cmp@30#0")])
    three.update({"judged": 2, "killed": 1, "survived": 0, "invalid": 1, "source": "importers"})
    report = measured(tmp_path, [one, two, three], collected=["t/a.py::test_one"])
    page = value_report.render(report)
    line = next(row for row in page.splitlines() if row.startswith("kill maps: "))
    assert "3/3 source=importers (no per-line coverage rows read)" in line
    assert "one 1/0" in line and "api/v1/two 0/1" in line and "three 1/0/1" in line
    assert "a survivor is bounded by the map's reach" in page


def test_out_writes_the_record_and_a_missing_signal_still_writes_why(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--out` is the record that outlives the run: the report, and when a signal is missing the
    page naming it — an absent signal is not a zero, and the night's finding is the missing one."""
    _full_signals(tmp_path)
    record = tmp_path / "harness" / "report" / "test-value.md"
    assert tv.main(_args(tmp_path, "--report", "--out", str(record))) == 0
    assert record.read_text(encoding="utf-8") == capsys.readouterr().out
    empty = tmp_path / "empty"
    empty.mkdir()
    absent = tmp_path / "absent.md"
    assert tv.main(_args(empty, "--report", "--out", str(absent))) == 2
    assert "signal: kill-map" in absent.read_text(encoding="utf-8")


def test_json_mode_carries_every_input_so_a_reader_can_recompute_the_class(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "km.json", kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])]))
    corpus(tmp_path, {})
    lake(tmp_path, [("t/a.py::test_two", "t/a.py", 1000, "passed")])
    _memory(tmp_path, [("t/a.py", 1.0, 200)])
    (tmp_path / "collected.json").write_text(
        json.dumps({"at": "x", "seconds": 0.1, "nodeids": ["t/a.py::test_one", "t/a.py::test_two"]})
    )
    assert tv.main(_args(tmp_path, "--json")) == 0
    document = json.loads(capsys.readouterr().out)
    row = {one["nodeid"]: one for one in document["rows"]}["t/a.py::test_two"]
    assert set(row) >= {
        "nodeid",
        "class",
        "ruled_by",
        "unique_kills",
        "kills",
        "defects",
        "refusal_codes",
        "code_owner",
        "seconds",
        "peak_mb",
        "flake",
        "unseen",
    }
    assert document["signals"]["cost"]["known"] == 1


def test_the_entry_point_runs_as_a_script_and_exits_2_on_a_missing_signal(tmp_path: Path) -> None:
    """`python scripts/test_value.py` is how the report is actually invoked. A module without its
    `__main__` guard exits 0 and prints nothing — the most convincing wrong answer there is."""
    ran = proc.run([sys.executable, str(SCRIPTS / "test_value.py"), *_args(tmp_path)], timeout=300)
    assert ran.code == 2, ran.stdout + ran.stderr
    assert "signal: kill-map" in ran.stdout


# --- the flag the brief named and the code did not have ---------------------------------------


def _two_test_files(tmp: Path) -> tuple[Path, list[str]]:
    (tmp / "test_a.py").write_text("def test_a():\n    assert 1 == 1\n", encoding="utf-8")
    (tmp / "test_b.py").write_text("def test_b():\n    assert 1 == 2\n", encoding="utf-8")
    return tmp, ["test_a.py", "test_b.py"]


def test_run_pytest_stops_at_the_first_failure_by_default(tmp_path: Path) -> None:
    _two_test_files(tmp_path)
    code, output = probe.run_pytest(["test_b.py", "test_a.py"], cwd=tmp_path, timeout_s=120)
    assert code == 1
    assert len(probe.ids.spotted_nodeids(output)) == 1


def test_run_pytest_can_name_every_failing_test_when_stop_on_first_is_off(tmp_path: Path) -> None:
    """Without this the model reports every kill as unique: the runner stops at the first
    failure, so the *first* test alphabetically would appear to be the only one that noticed."""
    (tmp_path / "test_a.py").write_text("def test_a():\n    assert 1 == 2\n", encoding="utf-8")
    (tmp_path / "test_b.py").write_text("def test_b():\n    assert 1 == 2\n", encoding="utf-8")
    files = ["test_a.py", "test_b.py"]
    code, output = probe.run_pytest(files, cwd=tmp_path, timeout_s=120, stop_on_first=False)
    assert code == 1  # the flag changes attribution, never the verdict
    assert len(probe.ids.spotted_nodeids(output)) == 2
    _code, stopped = probe.run_pytest(files, cwd=tmp_path, timeout_s=120)
    assert len(probe.ids.spotted_nodeids(stopped)) == 1


def test_verdict_all_names_every_killer_and_verdict_still_names_the_first() -> None:
    output = (
        "FAILED t/a.py::test_one - AssertionError\n"
        "FAILED t/a.py::test_two - AssertionError\n"
        "2 failed in 0.10s\n"
    )
    assert probe.verdict_all(1, output) == (
        "killed",
        "t/a.py::test_one",
        ("t/a.py::test_one", "t/a.py::test_two"),
    )
    assert probe.verdict(1, output) == ("killed", "t/a.py::test_one")
    assert probe.verdict_all(0, "1 passed")[0] == "survived"
    assert probe.verdict_all(5, "no tests ran")[0] == "invalid"


def test_probe_records_every_killer_when_the_runner_collects_them(tmp_path: Path) -> None:
    module = tmp_path / "module.py"
    module.write_text("VALUE = 1\n", encoding="utf-8")
    (tmp_path / "test_a.py").write_text("def test_a():\n    assert 1 == 2\n", encoding="utf-8")
    (tmp_path / "test_b.py").write_text("def test_b():\n    assert 1 == 2\n", encoding="utf-8")
    one = probe.Mutation(
        ident="const@1#0",
        kind="const",
        line=1,
        start=8,
        end=9,
        old="1",
        new="2",
        context="VALUE = 1",
    )
    report = probe.probe(
        module,
        [one],
        select=lambda _m: (("test_a.py", "test_b.py"), "lake"),
        run=lambda files: probe.run_pytest(files, cwd=tmp_path, timeout_s=120, stop_on_first=False),
        now=lambda: 0.0,
        deadline_s=120.0,
    )
    assert report.outcomes[0].verdict == "killed"
    assert report.outcomes[0].killers == ("test_a.py::test_a", "test_b.py::test_b")
