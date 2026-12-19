"""What the worth report *says* — the rendering half of test_value, pinned to its lies.

The measurement tests live in `test_test_value.py`; these pin the page itself: the headline
leads `unmeasured` then `redundant` with the denominator, the `measured:` line names the tree,
the window and the lake's provenance, the `kill maps:` line names the reach beside the count,
and `--out` writes the same page to a path that outlives the run. A page that says "0 killed"
without "source=importers" is the sentence this file exists to prevent.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
for directory in (HERE, SCRIPTS):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import test_value as tv  # noqa: E402  # pyrefly: ignore[missing-import]
import value_report  # noqa: E402  # pyrefly: ignore[missing-import]
from test_test_value import (  # noqa: E402  # pyrefly: ignore[missing-import]
    _args,
    _memory,
    corpus,
    kill_map,
    lake,
    measured,
    mutant,
    write,
)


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
    killed/survived/invalid, how many test files it actually selected (a lake flip selects 0
    and must read `0 files selected`), the skipped tail, and THE FINDING must say a survivor
    is bounded by the map's reach."""
    one = kill_map("backend/app/one.py", mutants=[mutant("cmp@10#0", killers=["t/a.py::test_one"])])
    one.update({"judged": 1, "killed": 1, "survived": 0, "invalid": 0, "source": "importers"})
    two = kill_map(
        "backend/app/api/v1/two.py",
        mutants=[mutant("cmp@20#0", verdict="survived", files=())],
    )
    two.update({"judged": 1, "killed": 0, "survived": 1, "invalid": 0, "source": "lake"})
    three = kill_map("backend/app/three.py", mutants=[mutant("cmp@30#0")])
    three.update(
        {
            "judged": 10,
            "killed": 1,
            "survived": 0,
            "invalid": 1,
            "skipped": 8,
            "source": "importers",
        }
    )
    report = measured(tmp_path, [one, two, three], collected=["t/a.py::test_one"])
    page = value_report.render(report)
    line = next(row for row in page.splitlines() if row.startswith("kill maps: "))
    assert "2/3 source=importers (no per-line coverage rows read)" in line
    assert "1/3 source=lake" in line
    assert "one 1/0 (1 files selected)" in line
    assert "api/v1/two 0/1 (0 files selected)" in line, "a lake flip selecting 0 files must say so"
    assert "three 1/0/1 (8 skipped, 1 files selected)" in line
    assert "a survivor is bounded by the map's reach" in page


def test_the_nightly_primes_both_signals_a_fresh_runner_lacks_and_reads_advisory() -> None:
    """A fresh runner has no kill maps and no `memory.jsonl`: the report exits 2 on `kill-map`,
    and with maps present it still exits 2 on `cost` (no `peak_mb` row) -- nothing else in the
    job writes one, because `.cache/` is gitignored. Both primes must precede the report, must
    not gate (continue-on-error, no *_RC var), the lake artifact must carry the memory rows to
    the next night, and the deadline must cover `main`'s measured 174.82 s."""
    import yaml

    root = Path(__file__).resolve().parents[2]
    workflow = yaml.safe_load((root / ".github" / "workflows" / "nightly.yml").read_text())
    steps = workflow["jobs"]["coverage"]["steps"]
    named = {str(step.get("name", "")): step for step in steps}
    order = [str(step.get("name", "")) for step in steps]
    mates = "Prime kill maps (advisory, never blocks)"
    memory = "Prime memory rows (advisory, never blocks)"
    worth = "Worth report (advisory, never blocks)"
    assert mates in named and memory in named and worth in named
    for name in (mates, memory, worth):
        assert named[name].get("continue-on-error") is True, f"{name} must not block the night"
        assert "_RC" not in str(named[name].get("run", "")), f"{name} must not feed the verdict"
    assert order.index(mates) < order.index(worth)
    assert order.index(memory) < order.index(worth)
    assert order.index(memory) < order.index("Upload accumulated nightly lake")
    assert order.index(memory) > order.index("Merge previous lake with tonight")
    assert "scripts/test_value.py --kill-map" in str(named[mates]["run"])
    assert "--deadline 240" in str(named[mates]["run"]), "120 s truncated main's 174.82 s"
    assert "scripts/mem_profile.py" in str(named[memory]["run"])
    upload = named["Upload accumulated nightly lake"]["with"]["path"]
    assert "memory.jsonl" in str(upload), "the next night would start with no memory rows"
    assert "prev-lake/memory.jsonl" in str(named["Merge previous lake with tonight"]["run"])


def test_deletion_queue_prints_only_redundant_and_unproven_with_rule_evidence_and_replacement(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The queue is the rows a reader can act on, and nothing else: the redundant and unproven
    rows with the rule, the kill-set evidence and the named replacement when the rule names one.
    A kill-set subset names no replacement — it is unproven, never a redundant twin. A
    load-bearing row, an unmeasured row, and the measurement's blind spot are not deletion
    candidates."""
    write(
        tmp_path,
        "km.json",
        kill_map(
            mutants=[
                mutant("cmp@10#0", killers=["t/a.py::test_keeper", "t/a.py::test_loser"]),
                mutant("cmp@20#0", killers=["t/a.py::test_keeper"]),
                mutant("cmp@30#0", killers=["t/a.py::test_alone"]),
            ]
        ),
    )
    corpus(tmp_path, {})
    lake(tmp_path, [("t/a.py::test_loser", "t/a.py", 1000, "passed")])
    _memory(tmp_path, [("t/a.py", 1.0, 200)])
    (tmp_path / "collected.json").write_text(
        json.dumps(
            {
                "at": "x",
                "seconds": 0.1,
                "nodeids": [
                    "t/a.py::test_keeper",
                    "t/a.py::test_loser",
                    "t/a.py::test_alone",
                    "t/a.py::test_unproven",
                    "t/b.py::test_blind",
                ],
            }
        )
    )
    assert tv.main(_args(tmp_path, "--deletion-queue")) == 0
    page = capsys.readouterr().out
    assert "deletion queue" in page and "2 row(s)" in page, page
    assert "redundant 0" in page and "unproven 2" in page
    loser = page.split("t/a.py::test_loser", 1)[1]
    assert "rule:" in loser and "no-signal-in-a-measured-module" in loser
    assert "subset:" not in page
    assert "replacement: none named" in loser
    unproven = page.split("t/a.py::test_unproven", 1)[1]
    assert "no-signal-in-a-measured-module" in unproven
    assert "replacement: none named" in unproven
    assert "test_alone" not in page, "load-bearing is never queued"
    assert "test_blind" not in page, "unmeasured is never queued"


def test_a_replacement_that_is_itself_queued_is_marked(tmp_path: Path) -> None:
    """Taking the queue as one batch would strip the named survivor: a chain (the replacement is
    itself a queued row) must say so on the replacement line."""
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "a.py").write_text(
        "def test_keeper():\n    assert validate(DEFAULT)\n\n"
        "def test_loser():\n    assert validate(DEFAULT)\n",
        encoding="utf-8",
    )
    report = tv.measure(
        kill_maps=[
            write(
                tmp_path,
                "km.json",
                kill_map(
                    mutants=[
                        mutant(
                            "cmp@10#0",
                            killers=[
                                "t/a.py::test_keeper",
                                "t/a.py::test_loser",
                                "t/a.py::test_titan",
                            ],
                        ),
                        mutant(
                            "cmp@20#0",
                            killers=[
                                "t/a.py::test_keeper",
                                "t/a.py::test_loser",
                                "t/a.py::test_titan",
                            ],
                        ),
                        mutant("cmp@30#0", killers=["t/a.py::test_titan"]),
                    ]
                ),
            )
        ],
        corpus=corpus(tmp_path, {}),
        lake=lake(tmp_path, [("t/a.py::test_keeper", "t/a.py", 1000, "passed")]),
        memory=_memory(tmp_path, [("t/a.py", 1.0, 200)]),
        collected=["t/a.py::test_titan", "t/a.py::test_keeper", "t/a.py::test_loser"],
        tests=[tmp_path],
        app=tmp_path / "app",
    )
    page = value_report.render_deletion_queue(report)
    assert "2 row(s): redundant 1 · unproven 1" in page, page
    assert "replacement: t/a.py::test_keeper (itself queued)" in page, page
    assert page.count("(itself queued)") == 1, page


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
