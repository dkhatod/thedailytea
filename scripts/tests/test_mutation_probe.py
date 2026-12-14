"""The probe's claims, each one end-to-end on real files, real pytest, a real lake table.

The question the probe answers is "if this code broke, would our tests notice?", so its own tests
have to answer the same question about it: every assertion below would fail if the behaviour it
names were replaced by a plausible wrong behaviour (a mutant restored from `git checkout` instead
of the bytes it started with, a verdict that treats a collection error as a kill, a score that
divides by every mutant it generated rather than every mutant it judged).
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import mutation_probe as probe  # noqa: E402  # pyrefly: ignore[missing-import]

SRC = """\
def clamp(value, low, high):
    if value < low:
        return low
    if value > high or value == high:
        return high + 1
    return min(value, high)
"""


def kinds(source: str) -> dict[str, list[probe.Mutation]]:
    found: dict[str, list[probe.Mutation]] = {}
    for one in probe.mutations(source):
        found.setdefault(one.kind, []).append(one)
    return found


def test_a_comparison_flip_keeps_the_original_text_and_an_id() -> None:
    found = kinds("def f(a, b):\n    return a < b\n")["cmp"]
    assert [(one.old, one.new, one.line) for one in found] == [("<", "<=", 2)]
    assert found[0].ident == "cmp@2#0"


def test_every_comparison_operator_flips_to_its_partner() -> None:
    pairs = {
        "<": "<=",
        "<=": "<",
        ">": ">=",
        ">=": ">",
        "==": "!=",
        "!=": "==",
    }
    for original, flipped in pairs.items():
        found = kinds(f"def f(a, b):\n    return a {original} b\n")["cmp"]
        assert [(one.old, one.new) for one in found] == [(original, flipped)], original


def test_a_boolean_operator_swaps_and_only_the_ones_in_a_boolean_expression() -> None:
    found = kinds("def f(a, b):\n    return a and b\n")["bool"]
    assert [(one.old, one.new) for one in found] == [("and", "or")]


def test_a_condition_is_negated_whole_not_token_by_token() -> None:
    found = kinds("def f(a, b):\n    if a and b:\n        return 1\n")["negate"]
    assert [(one.old, one.new) for one in found] == [("a and b", "not (a and b)")]


def test_an_early_return_becomes_pass_so_the_rest_of_the_body_runs() -> None:
    found = kinds("def f(a):\n    if a:\n        return 1\n    return 2\n")["early-return"]
    assert [(one.old, one.new) for one in found] == [("return 1", "pass")]


def test_a_return_that_is_not_an_early_exit_is_left_alone() -> None:
    # The last statement of a function is not an early return: `pass` there would mutuate nothing.
    assert kinds("def f(a):\n    return a\n").get("early-return", []) == []


def test_a_boundary_literal_moves_by_one() -> None:
    found = kinds("def f(a):\n    return a > 3\n")["literal"]
    assert [(one.old, one.new) for one in found] == [("3", "4")]


def test_a_boolean_is_not_a_boundary_literal() -> None:
    # `True` is an int in Python; mutating it to `2` would be a syntax-level lie about intent.
    assert kinds("def f():\n    return True\n").get("literal", []) == []


def test_max_and_min_swap() -> None:
    found = kinds("def f(a, b):\n    return max(a, b)\n")["minmax"]
    assert [(one.old, one.new) for one in found] == [("max", "min")]


def test_a_dropped_await_is_its_own_mutation() -> None:
    found = kinds("async def f(client):\n    return await client.get(1)\n")["await"]
    assert [(one.old, one.new) for one in found] == [("await client.get(1)", "client.get(1)")]


def test_mutations_are_positions_into_the_source_that_reproduce_the_old_text() -> None:
    source = SRC
    for one in probe.mutations(source):
        assert source[one.start : one.end] == one.old, one.ident
        assert one.old != one.new


def test_the_same_source_always_gives_the_same_mutations_in_the_same_order() -> None:
    assert probe.mutations(SRC) == probe.mutations(SRC)


def test_applying_a_mutation_changes_only_its_span_and_restoring_returns_the_same_bytes(
    tmp_path: Path,
) -> None:
    path = tmp_path / "module.py"
    path.write_text(SRC, encoding="utf-8")
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    one = kinds(SRC)["cmp"][0]
    probe.apply(path, one)
    assert path.read_text(encoding="utf-8") == SRC[: one.start] + one.new + SRC[one.end :]
    probe.restore(path, SRC)
    assert path.read_bytes() == SRC.encode()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before


def test_a_verdict_names_killed_survived_and_invalid() -> None:
    assert probe.verdict(1, "FAILED tests/test_a.py::test_one - AssertionError: x")[0] == "killed"
    assert probe.verdict(1, "ERROR tests/test_a.py::test_one - RuntimeError")[0] == "killed"
    assert probe.verdict(0, "10 passed in 5.51s")[0] == "survived"
    # A mutant that stops the file importing measured nothing: it is not a kill.
    assert probe.verdict(2, "ERROR tests/test_a.py - ImportError\n1 error")[0] == "invalid"
    assert probe.verdict(5, "no tests ran in 0.01s")[0] == "invalid"
    assert probe.verdict(1, "FAILED tests/test_a.py::test_one")[1] == "tests/test_a.py::test_one"


def test_a_kill_is_only_a_kill_when_a_named_test_notices() -> None:
    # A non-zero exit with no failing nodeid is a broken run, not detection.
    assert probe.verdict(3, "INTERNALERROR> boom")[0] == "invalid"


def test_an_exception_escaping_a_fixture_is_a_kill_even_without_a_nodeid() -> None:
    """pytest 9 reports a teardown/fixture failure as `ERROR tests/test_x.py - TypeError`, exit 1.

    That is the suite noticing, so it is detection; only an *interrupted* run (exit 2, collection)
    measured nothing.
    """
    output = "ERROR tests/test_matte.py - TypeError: argument should be a str\n1 error in 0.17s"
    assert probe.verdict(1, output) == ("killed", "tests/test_matte.py")


def test_the_score_is_killed_over_judged_so_invalid_mutants_do_not_dilute_it() -> None:
    assert probe.score(killed=8, survived=2) == 0.8
    assert probe.score(killed=0, survived=0) == 0.0


def test_the_sample_covers_every_kind_before_it_covers_any_kind_twise() -> None:
    found = probe.mutations(SRC)
    sample = probe.subsample(found, limit=4)
    assert len(sample) == 4
    assert len({one.kind for one in sample}) == 4


def test_the_sample_is_a_stable_prefix_so_two_runs_measure_the_same_thing() -> None:
    found = probe.mutations(SRC)
    assert probe.subsample(found, limit=3) == probe.subsample(found, limit=3)
    assert set(probe.subsample(found, limit=3)) <= set(probe.subsample(found, limit=6))


def test_the_lake_maps_a_line_to_the_test_files_that_executed_it() -> None:
    conn = probe.memory_lake(
        [
            ("backend/tests/test_a.py::test_one", "backend/app/x.py", [10, 12, 40, 40]),
            ("backend/tests/test_a.py::test_two", "backend/app/x.py", [40, 41]),
            ("backend/tests/test_b.py::test_three", "backend/app/x.py", [40, 44]),
        ]
    )
    assert probe.lake_files(conn, "backend/app/x.py", 10) == ("backend/tests/test_a.py",)
    # Two files, one row each, and no duplicates.
    assert probe.lake_files(conn, "backend/app/x.py", 40) == (
        "backend/tests/test_a.py",
        "backend/tests/test_b.py",
    )
    assert probe.lake_files(conn, "backend/app/x.py", 99) == ()


def test_without_lake_rows_the_selector_falls_back_to_the_test_files_that_import_it(
    tmp_path: Path,
) -> None:
    (tmp_path / "backend" / "app").mkdir(parents=True)
    (tmp_path / "backend" / "app" / "x.py").write_text("VALUE = 1\n", encoding="utf-8")
    (tmp_path / "backend" / "tests").mkdir(parents=True)
    (tmp_path / "backend" / "tests" / "test_uses_x.py").write_text(
        "from app.x import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n",
        encoding="utf-8",
    )
    (tmp_path / "backend" / "tests" / "test_other.py").write_text(
        "def test_other():\n    assert True\n", encoding="utf-8"
    )
    (tmp_path / "backend" / "app" / "y.py").write_text("OTHER = 2\n", encoding="utf-8")
    (tmp_path / "backend" / "tests" / "test_from_package.py").write_text(
        "from app import y\n\n\ndef test_other_value():\n    assert y.OTHER == 2\n",
        encoding="utf-8",
    )
    # One hop out: a module that imports x. A test of *that* module can execute x's lines, so it
    # belongs in the net; a test of an unrelated module (test_from_package) must not.
    (tmp_path / "backend" / "app" / "uses_x.py").write_text(
        "from app.x import VALUE\n\nHOP = VALUE\n"
    )
    (tmp_path / "backend" / "tests" / "test_via_uses_x.py").write_text(
        "from app.uses_x import HOP\n\n\ndef test_hop():\n    assert HOP == 1\n",
        encoding="utf-8",
    )
    module = tmp_path / "backend" / "app" / "x.py"
    at_line_one = probe.Mutation(
        ident="cmp@1#0",
        kind="cmp",
        line=1,
        start=0,
        end=0,
        old="",
        new="",
        context="",
    )
    empty = probe.memory_lake([])
    assert probe.importer_files(tmp_path, "backend/app/y.py") == (
        "backend/tests/test_from_package.py",
    )
    # Scripts have gate-checked tests too, and they import their subject by bare name.
    (tmp_path / "scripts" / "tests").mkdir(parents=True)
    (tmp_path / "scripts" / "probe_me.py").write_text("LIMIT = 5\n", encoding="utf-8")
    (tmp_path / "scripts" / "tests" / "test_probe_me.py").write_text(
        "import probe_me\n\n\ndef test_limit():\n    assert probe_me.LIMIT == 5\n",
        encoding="utf-8",
    )
    assert probe.importer_files(tmp_path, "scripts/probe_me.py") == (
        "scripts/tests/test_probe_me.py",
    )
    assert probe.select_files(empty, tmp_path, module, at_line_one) == (
        ("backend/tests/test_uses_x.py", "backend/tests/test_via_uses_x.py"),
        "importers",
    )

    mapped = probe.memory_lake(
        [("backend/tests/test_other.py::test_other", "backend/app/x.py", [1, 1])]
    )
    assert probe.select_files(mapped, tmp_path, module, at_line_one) == (
        ("backend/tests/test_other.py",),
        "lake",
    )
    # A line the lake never saw stays empty: running the importers there would hide a hole.
    far = probe.Mutation(
        ident="cmp@99#0", kind="cmp", line=99, start=0, end=0, old="", new="", context=""
    )
    assert probe.select_files(mapped, tmp_path, module, far) == ((), "lake")


def test_the_probe_restores_the_file_when_the_runner_raises(tmp_path: Path) -> None:
    module = tmp_path / "module.py"
    module.write_text(SRC, encoding="utf-8")
    found = probe.mutations(SRC)[:2]

    def explode(_files: tuple[str, ...]) -> tuple[int, str]:
        raise RuntimeError("the runner died")

    report = probe.probe(
        module,
        found,
        select=lambda _one: (("backend/tests/test_a.py",), "lake"),
        run=explode,
        now=iter([0.0] * 10).__next__,
        deadline_s=240.0,
    )
    assert module.read_text(encoding="utf-8") == SRC
    assert [one.verdict for one in report.outcomes] == ["invalid", "invalid"]


def test_a_mutation_past_the_deadline_is_not_judged_rather_than_counted_against_the_suite(
    tmp_path: Path,
) -> None:
    module = tmp_path / "module.py"
    module.write_text(SRC, encoding="utf-8")
    found = probe.mutations(SRC)[:3]
    clock = iter([0.0, 1.0, 2.0, 3.0, 500.0, 500.0, 500.0, 500.0]).__next__
    report = probe.probe(
        module,
        found,
        select=lambda _one: (("backend/tests/test_a.py",), "lake"),
        run=lambda _files: (0, "1 passed in 0.1s"),
        now=clock,
        deadline_s=240.0,
    )
    assert next(one.verdict for one in report.outcomes) == "survived"
    assert "skipped" in [one.verdict for one in report.outcomes]
    # A skipped mutant is evidence of nothing: it must not loosen the score's denominator.
    assert report.score == 0.0
    assert report.judged == 0 or report.survived == report.judged


def test_a_real_pytest_run_kills_a_real_mutation_and_lets_a_survivor_through(
    tmp_path: Path,
) -> None:
    """The whole loop, with pytest as the judge: no fake verdicts anywhere."""
    module = tmp_path / "under_test.py"
    module.write_text("def clamp(value, high):\n    return min(value, high)\n", encoding="utf-8")
    (tmp_path / "test_under_test.py").write_text(
        "from under_test import clamp\n\n\ndef test_over_the_ceiling_is_clamped():\n"
        "    assert clamp(9, 5) == 5\n",
        encoding="utf-8",
    )
    found = probe.mutations(module.read_text(encoding="utf-8"))
    assert [one.kind for one in found] == ["minmax"]
    report = probe.probe(
        module,
        found,
        select=lambda _one: (("test_under_test.py",), "lake"),
        run=lambda files: probe.run_pytest(files, cwd=tmp_path, timeout_s=60),
        now=iter([0.0] * 20).__next__,
        deadline_s=240.0,
    )
    assert [(one.verdict, one.detail) for one in report.outcomes] == [
        ("killed", "test_under_test.py::test_over_the_ceiling_is_clamped")
    ]
    assert report.score == 1.0
    assert module.read_text(encoding="utf-8") == (
        "def clamp(value, high):\n    return min(value, high)\n"
    )


def test_a_hanging_mutant_is_killed_by_the_clock_and_named_as_invalid(tmp_path: Path) -> None:
    """The tool must fit a module into a few minutes: a mutant that never finishes is a verdict."""
    (tmp_path / "test_hang.py").write_text(
        "import time\n\n\ndef test_hangs():\n    time.sleep(30)\n", encoding="utf-8"
    )
    code, output = probe.run_pytest(["test_hang.py"], cwd=tmp_path, timeout_s=1)
    assert probe.verdict(code, output) == ("invalid", "hung past the per-attempt timeout")


def test_the_score_is_readable_per_kind_so_a_thin_kind_cannot_hide_behind_a_good_one(
    tmp_path: Path,
) -> None:
    module = tmp_path / "module.py"
    module.write_text(SRC, encoding="utf-8")
    report = probe.Report(module)
    comparisons = [one for one in probe.mutations(SRC) if one.kind == "cmp"][:2]
    report.outcomes.extend(
        [
            probe.Outcome(comparisons[0], "killed", ""),
            probe.Outcome(comparisons[1], "killed", ""),
            probe.Outcome(
                probe.Mutation("literal@1#0", "literal", 1, 0, 0, "1", "2", ""), "survived", ""
            ),
        ]
    )
    assert report.by_kind() == {"cmp": (2, 0), "literal": (0, 1)}


def test_one_slow_attempt_is_retried_before_the_mutant_is_called_invalid(tmp_path: Path) -> None:
    """A loaded machine makes a green mutant slow; calling that a hang would waste a measurement."""
    module = tmp_path / "module.py"
    module.write_text(SRC, encoding="utf-8")
    answers = iter([(probe.TIMEOUT_EXIT, "timeout"), (0, "1 passed in 0.1s")])
    report = probe.probe(
        module,
        probe.mutations(SRC)[:1],
        select=lambda _one: (("backend/tests/test_a.py",), "lake"),
        run=lambda _files: next(answers),
        now=iter([0.0] * 20).__next__,
        deadline_s=240.0,
    )
    assert [one.verdict for one in report.outcomes] == ["survived"]


def test_a_mutant_that_hangs_twice_is_named_invalid(tmp_path: Path) -> None:
    module = tmp_path / "module.py"
    module.write_text(SRC, encoding="utf-8")
    report = probe.probe(
        module,
        probe.mutations(SRC)[:1],
        select=lambda _one: (("backend/tests/test_a.py",), "lake"),
        run=lambda _files: (probe.TIMEOUT_EXIT, "timeout"),
        now=iter([0.0] * 20).__next__,
        deadline_s=240.0,
    )
    assert [(one.verdict, one.detail) for one in report.outcomes] == [
        ("invalid", "hung past the per-attempt timeout")
    ]
    assert module.read_text(encoding="utf-8") == SRC


def test_the_report_offers_only_survivors_as_holes() -> None:
    """`survivors` is what the summary prints as findings; a killed or invalid mutant there would
    invent a hole, and a missing survivor would hide one."""
    report = probe.Report(Path("x.py"))
    report.outcomes.extend(
        [
            probe.Outcome(probe.Mutation("cmp@1#0", "cmp", 1, 0, 0, "<", "<=", ""), "killed", ""),
            probe.Outcome(probe.Mutation("cmp@2#0", "cmp", 2, 0, 0, "<", "<=", ""), "survived", ""),
            probe.Outcome(
                probe.Mutation("cmp@3#0", "cmp", 3, 0, 0, "<", "<=", ""), "invalid", "boom"
            ),
        ]
    )
    assert [one.verdict for one in report.survivors] == ["survived"]
    assert [one.mutation.line for one in report.survivors] == [2]


def test_the_median_of_an_odd_count_is_the_middle_value_itself() -> None:
    assert probe.median([3.0, 1.0, 2.0]) == 2.0
    assert probe.median([4.0, 1.0, 3.0, 2.0]) == 2.5


def test_a_report_that_judged_nothing_has_zero_cost_rather_than_a_crash(tmp_path: Path) -> None:
    report = probe.Report(tmp_path / "module.py")
    assert (report.score, report.median_seconds(), report.median_tests()) == (0.0, 0.0, 0.0)


def test_the_mutation_line_is_the_line_holding_it_even_with_no_trailing_newline() -> None:
    found = probe.mutations("def f(a):\n    return a < 1")
    assert [(one.line, one.context) for one in found if one.kind == "cmp"] == [
        (2, "    return a < 1")
    ]


def test_a_line_no_test_executes_is_a_survivor_and_says_so(tmp_path: Path) -> None:
    module = tmp_path / "module.py"
    module.write_text(SRC, encoding="utf-8")
    (tmp_path / "test_it.py").write_text("def test_nothing():\n    assert True\n", encoding="utf-8")
    found = probe.mutations(SRC)[:1]
    report = probe.probe(
        module,
        found,
        select=lambda _one: ((), "lake"),
        run=lambda _files: pytest.fail("nothing should run"),
        now=iter([0.0] * 10).__next__,
        deadline_s=240.0,
    )
    assert [(one.verdict, one.detail) for one in report.outcomes] == [
        ("survived", "no covering test")
    ]
    assert report.score == 0.0
    assert module.read_text(encoding="utf-8") == SRC


def test_a_red_baseline_refuses_to_print_a_score() -> None:
    """A failing test "kills" every mutant, so a score taken over a red baseline is fabricated.

    Found on 13 Dec: 40 of 40 mutants "killed", every kill attributed to a file that fails at
    import. The probe now runs the chosen tests unmutated first and refuses to score.
    """
    mutation = probe.mutations("x = 1\n")[0]
    green = probe.baseline(
        Path("m.py"), [mutation], lambda one: ["tests/test_a.py"], lambda files: (0, "1 passed")
    )
    assert green == ""

    red = probe.baseline(
        Path("m.py"),
        [mutation],
        lambda one: ["tests/test_a.py"],
        lambda files: (1, "FAILED tests/test_a.py::test_x - boom"),
    )
    assert "already failing before mutation" in red
    assert "tests/test_a.py::test_x" in red

    report = probe.Report(module=Path("m.py"), baseline_failing=red)
    assert probe._summary(report, Path("m.py")) == 2
    assert report.judged == 0, "no mutant may be counted as killed by a red baseline"


def test_a_score_of_zero_is_not_a_pass() -> None:
    """`make mutation-score && echo ok` printed ok beside 0 killed / 3 judged (red team, 13 Dec).

    Nothing detected is nothing proved: exit 2, so a chain cannot read the score as a pass.
    """
    mutation = probe.mutations("x = 1\n")[0]
    report = probe.Report(module=Path("m.py"))
    report.outcomes = [
        probe.Outcome(mutation=mutation, verdict="survived", detail="no covering test")
    ]
    assert report.judged == 1 and report.killed == 0
    assert probe._summary(report, Path("m.py")) == 2

    report.outcomes.append(probe.Outcome(mutation=mutation, verdict="killed", detail="t"))
    assert probe._summary(report, Path("m.py")) == 0


def test_the_baseline_accepts_the_real_selector_shape() -> None:
    """`select` answers (files, source), and taking the tuple raised TypeError mid-run.

    The first version passed a lambda of plain filenames, so the test shape was kinder than the
    real call. This one uses the real one.
    """
    mutation = probe.mutations("x = 1\n")[0]
    seen: list[list[str]] = []

    def run(files: list[str]) -> tuple[int, str]:
        seen.append(list(files))
        return 0, "1 passed"

    assert (
        probe.baseline(Path("m.py"), [mutation], lambda one: (("tests/test_a.py",), "lake"), run)
        == ""
    )
    assert seen == [["tests/test_a.py"]]
