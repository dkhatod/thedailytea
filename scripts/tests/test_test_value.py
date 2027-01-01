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
    from tools.test_visibility import lake as lake_module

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


def _bodies(tmp: Path, one: str, two: str) -> None:
    (tmp / "t").mkdir()
    (tmp / "t" / "a.py").write_text(one + "\n" + two, encoding="utf-8")


def test_a_shared_kill_is_never_unique_and_a_subset_kill_set_is_only_a_candidate(
    tmp_path: Path,
) -> None:
    """A strict-subset kill-set names a lead, not a proved replacement. The real-data case:
    both tests incidentally kill one generic validation mutant, while asserting other behaviour.
    The row must stay in the queue as unproven, never earn a redundancy warrant it cannot keep."""
    _bodies(
        tmp_path,
        "def test_one():\n    assert check(1)\n",
        "def test_two():\n    assert check(2) != 0\n",
    )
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
        tests=[tmp_path],
    )
    rows = by_id(report)
    assert rows["t/a.py::test_one"].klass == "load-bearing"  # killed 20 alone: unique
    assert rows["t/a.py::test_two"].klass == "unproven"
    assert "subset" not in rows["t/a.py::test_two"].reason
    assert any("candidate replacement" in line for line in rows["t/a.py::test_two"].unseen)


def test_two_tests_with_identical_bodies_and_the_same_kill_set_name_one_keeper(
    tmp_path: Path,
) -> None:
    _bodies(
        tmp_path,
        "def test_one():\n    assert validate(DEFAULT)\n",
        "def test_two():\n    assert validate(DEFAULT)\n",
    )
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
        tests=[tmp_path],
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
    assert "identical body" in rows["t/a.py::test_two"].reason


def test_identical_bodies_reached_through_identical_helpers_are_body_twins(
    tmp_path: Path,
) -> None:
    """The prune-2 pair: `measure(png(smooth()))` and `measure(png(photograph_like()))` differ
    only by a call to a helper whose own body is byte-identical."""
    _bodies(
        tmp_path,
        "def smooth():\n    return png(1, 1)\n\ndef test_one():\n    assert measure(smooth())\n",
        "def photograph_like():\n    return png(1, 1)\n\ndef test_two():\n"
        "    assert measure(photograph_like())\n",
    )
    report = measured(
        tmp_path,
        [kill_map(mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one", "t/a.py::test_two"])])],
        collected=["t/a.py::test_one", "t/a.py::test_two"],
        rows=[("t/a.py::test_one", "t/a.py", 900, "passed")],
        tests=[tmp_path],
    )
    rows = by_id(report)
    assert rows["t/a.py::test_one"].klass == "unproven"
    assert rows["t/a.py::test_two"].klass == "redundant"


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
