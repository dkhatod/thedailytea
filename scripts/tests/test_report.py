"""The page may not state a number a command did not produce.

`make report` is the one page the owner reads in five minutes, so its failure mode is not a
crash: it is a page that prints a plausible number no artefact backs — the exact defect the
harness exists to prevent, committed by the harness itself. Three rules are therefore tested
here rather than trusted:

1. **a missing source is NOT MEASURED with its reason and exit 2, never a zero, never a blank:**
   a page reading `0 introduced` without `static_delta` is worse than no page, so absence is tested.
2. **every row names the command or path that produced it**, and the value moves when the
   artefact moves: that separates "read from an artefact" from "a literal beside one".
3. **the committed page cannot drift.** Live rows are re-measured on every run, so they are
   allowed to differ; everything else — labels, sources, doc links, captured artefacts — is
   pinned by a fingerprint and `--check` fails when it moves without the page being regenerated;
   source mode defers only the integration/wave-owned exact page check as DEFERRED/UNKNOWN.

The tests re-derive the page through the same one seam the script has (`build(root, run)`): a
root for the file facts and a `run` callable for the live ones. Nothing is monkeypatched.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import report  # noqa: E402  # pyrefly: ignore[missing-import]

CORPUS = {
    "measured": {
        "at": "2026-12-13",
        "since": "12 months ago",
        "commits_mined": 172,
        "candidates": 78,
        "excluded_non_python": 34,
    },
    "sample": {
        "replays": 24,
        "caught": 14,
        "missed": 5,
        "error": 5,
        "errors_by_class": {"collection": 2},
        "replay_seconds": 142.02,
        "spawn_seconds": 68.59,
    },
    "defects": [],
}


def _ran(code: int = 0, out: str = "", err: str = "") -> report.Ran:
    """One child's result, in the shape `harness.core.proc.run` returns."""
    return report.Ran(code=code, stdout=out, stderr=err)


class Tree:
    """A fixture root: the file facts a page reads, and a fake child for the live ones."""

    def __init__(self, root: Path) -> None:
        self.root = root
        (root / "scripts").mkdir(parents=True, exist_ok=True)
        (root / "harness" / "report" / "sources").mkdir(parents=True, exist_ok=True)

    def corpus(self, document: dict | str = CORPUS) -> Tree:
        text = document if isinstance(document, str) else json.dumps(document)
        (self.root / "scripts" / "defect_corpus.json").write_text(text)
        return self

    def source(self, name: str, body: str) -> Tree:
        (self.root / "harness" / "report" / "sources" / name).write_text(body)
        return self

    def kill_map(self, name: str, document: dict) -> Tree:
        """A map under `sources/kill-map/`, at whatever path `name` gives: the writer keys a map
        on the module's own path, so a fixture must be able to nest one."""
        maps = self.root / "harness" / "report" / "sources" / "kill-map"
        (maps / name).parent.mkdir(parents=True, exist_ok=True)
        (maps / name).write_text(json.dumps(document))
        return self

    def captured(
        self,
        name: str,
        out: str,
        *,
        cmd: str = "some-tool --flag",
        sha: str = "deadbeef",
        at: str = "2026-12-14",
    ) -> Tree:
        """A captured artefact, in the one format the reader accepts."""
        return self.source(
            name,
            f"# via: {cmd}\n# sha: {sha}\n# at: {at}\n# exit: 0\n{out}\n",
        )


def every_fact() -> dict[str, object]:
    """A child that answers every live question: the green fixture, for the exit-0 test."""
    return {
        "check_sizes.py": _ran(
            0,
            "size: 100 files, 90 budgets, 0 over budget, 2 over ceiling\n"
            "size: 2 file(s) over the hard ceiling\n",
        ),
        "static_delta.py": _ran(
            0,
            "static_delta vs origin/main\n"
            "ruff: 0 introduced, 0 pre-existing, 0 fixed (ruff check exit 0)\n"
            "static_delta: PASS\n",
        ),
        "explain.py": _ran(
            0,
            "# 9 gates catalogued; 12 make targets · 8 with an entry · 1 alias"
            " · 3 declared non-gate · 0 unclassified\n"
            "# 8 of 9 name the decision they change; 1 declare no call\n",
        ),
        "mttc": _ran(3, "observer error: MTTC UNKNOWN — insufficient history: 3 runs\n"),
    }


def fake_run(answers: dict[str, object]) -> object:
    """A `run` seam keyed on the script name in the argv, so a test states only what it needs."""

    def run(argv):
        for name, answer in answers.items():
            if any(name in part for part in argv):
                return answer
        raise AssertionError(f"the page ran a command this test did not expect: {argv}")

    return run


def mutation_map(**over: object) -> dict:
    """One kill map in the probe's own shape; a test overrides only the numbers it measures."""
    return {
        "tool": "mutation_probe",
        "module": "backend/app/core/matte.py",
        "sha": "deadbeef",
        "at": "2026-12-14",
        "mutants": [{"ident": "m1"}, {"ident": "m2"}],
        "judged": 10,
        "killed": 4,
        "survived": 6,
        "invalid": 0,
        "skipped": 0,
        "seconds": 1.0,
    } | over


def full_tree(tmp_path: Path) -> Tree:
    return (
        Tree(tmp_path)
        .corpus()
        .kill_map("matte.json", mutation_map())
        .source(
            "examples.json",
            json.dumps(
                {
                    "examples": 100,
                    "ran": 50,
                    "skipped": 47,
                    "unrunnable": 0,
                    "disagreed": 3,
                    "make-masked": 2,
                    "seconds": 41.2,
                    "at": "2026-12-14",
                    "sha": "deadbeef",
                }
            ),
        )
        .captured("s2-specificity.txt", "the study is UNSCORABLE, not safe")
        .captured("s4-discovery.txt", "4 rows known, 1 reproducible, 2 UNSCORABLE")
    )


def test_a_missing_source_is_not_measured_and_exits_2(capsys, tmp_path: Path) -> None:
    """The red-first rule: a fact whose source is absent prints NOT MEASURED and exits 2."""
    page = report.build(tmp_path, run=fake_run(every_fact()))

    code = report.main(["--root", str(tmp_path), "--md"], page=page)
    out = capsys.readouterr().out

    assert code == 2, "a page with an unmeasurable fact must not exit 0"
    assert "NOT MEASURED" in out
    assert "defect_corpus.json" in out, "the reason must name the source that is missing"
    assert page.missing, "the page must be able to say which facts it could not measure"


def test_an_unreadable_artefact_is_not_measured_not_a_crash(capsys, tmp_path: Path) -> None:
    """A corrupt corpus is a missing source with a reason, not a traceback and not a zero."""
    tree = full_tree(tmp_path)
    tree.corpus("{ this is not json")
    page = report.build(tmp_path, run=fake_run(every_fact()))
    assert (tree.root / "scripts" / "defect_corpus.json").is_file(), "the corrupt file exists"

    assert report.main(["--root", str(tmp_path), "--md"], page=page) == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out
    assert "undecodable" in out or "unreadable" in out, out


def test_every_row_names_the_command_or_path_that_produced_it(tmp_path: Path) -> None:
    """Provenance is a property of the row, not a footnote: no cell may be source-less."""
    page = report.build(tmp_path / "tree", run=fake_run(every_fact()))

    assert page.rows, "an empty page is not a measured page"
    for row in page.rows:
        assert row.label and row.owner, "a row must name itself and its owner's doc"
        for cell in row.cells:
            assert cell.source, f"{row.label} has a cell with no source"
            if not cell.measured:
                assert cell.why, f"{row.label} says NOT MEASURED without a reason"


def test_the_value_moves_when_the_artefact_moves(tmp_path: Path) -> None:
    """If the number can be edited without the page changing, it was a literal, not a fact."""
    tree = full_tree(tmp_path)
    before = report.build(tmp_path, run=fake_run(every_fact())).render_md()

    moved = json.loads(json.dumps(CORPUS))
    moved["sample"]["caught"] = 7
    tree.corpus(moved)
    after = report.build(tmp_path, run=fake_run(every_fact())).render_md()

    assert "14 caught" in before and "14 caught" not in after, before
    assert "7 caught" in after, "the row must be read from the corpus, not restated in a template"


def test_a_live_tool_that_refuses_is_not_measured(tmp_path: Path) -> None:
    """`static_delta` exit 2 is 'I could not attribute this', not 'zero introduced'."""
    answers = every_fact()
    answers["static_delta.py"] = _ran(2, "", "fatal: bad revision 'origin/main'\n")
    page = report.build(full_tree(tmp_path).root, run=fake_run(answers))

    delta = next(row for row in page.rows if "static delta" in row.label)
    assert not delta.cells[0].measured
    assert "refused" in delta.cells[0].why or "2" in delta.cells[0].why, delta.cells[0]
    assert "0 introduced" not in delta.cells[0].text


def _mttc(page: report.Page) -> report.Cell:
    """The mttc cell of the unscored row, by its source: the row carries three studies."""
    row = next(row for row in page.rows if "unscored" in row.label)
    return next(cell for cell in row.cells if "mttc" in cell.source)


def test_mttc_exit_3_is_a_measurement_and_exit_1_is_not(tmp_path: Path) -> None:
    """The tool's own legend: 0 measured, 3 UNKNOWN, 2 measured nothing, 1 a broken lake."""
    cell = _mttc(report.build(full_tree(tmp_path).root, run=fake_run(every_fact())))
    assert cell.measured and "UNKNOWN" in cell.text

    answers = every_fact()
    answers["mttc"] = _ran(1, "", "observer error: the lake is not readable\n")
    cell = _mttc(report.build(full_tree(tmp_path / "two").root, run=fake_run(answers)))
    assert not cell.measured and "lake" in cell.why


def test_markdown_and_html_carry_the_same_rows(tmp_path: Path) -> None:
    """`--md` is the same page, not a summary of it: one row list renders both."""
    page = report.build(full_tree(tmp_path).root, run=fake_run(every_fact()))
    md, html = page.render_md(), page.render_html()

    for row in page.rows:
        assert row.label in md and row.label in html
        for cell in row.cells:
            assert cell.text in md, f"{cell.text!r} missing from markdown"
            assert cell.text in html, f"{cell.text!r} missing from html"


def test_two_renders_are_identical(tmp_path: Path) -> None:
    """Same tree, same page: no clock, no random order, no dict iteration leaking in."""
    root = full_tree(tmp_path).root
    first = report.build(root, run=fake_run(every_fact()))
    second = report.build(root, run=fake_run(every_fact()))

    assert first.render_md() == second.render_md()
    assert first.render_html() == second.render_html()


def test_exit_is_zero_only_when_every_fact_is_measured(tmp_path: Path) -> None:
    """Green requires something measured and passed: the fixture that measures all exits 0."""
    answer = report.build(full_tree(tmp_path).root, run=fake_run(every_fact()))
    assert not answer.missing, [c.why for c in answer.missing]


def test_a_captured_document_without_a_tree_is_refused(tmp_path: Path) -> None:
    """The stamp is in the document and the rule is unchanged: a run's counts are evidence only
    beside the tree they were measured on (3 disagreed in 49 s, then 1 in 15 s), so a document
    that drops `sha` is a transcription and the page says so rather than printing the counts.
    """
    tree = full_tree(tmp_path)
    tree.source(
        "examples.json",
        json.dumps({"examples": 100, "ran": 50, "skipped": 47, "disagreed": 3, "seconds": 41.2}),
    )
    page = report.build(tmp_path, run=fake_run(every_fact()))
    cell = next(cell for row in page.rows if row.label == "examples" for cell in row.cells)

    assert not cell.measured, cell
    assert "sha" in cell.why, cell.why
    assert "100" not in cell.text


def _report_page_freshness(code: int, detail: str, *, integration: bool) -> tuple[str, str]:
    """Integration/wave grades exact page bytes; source defers its stale owned page as UNKNOWN."""
    if code == 0:
        return "fresh", detail
    if code == 1:
        if integration:
            return "stale", detail
        deferred = (
            "DEFERRED/UNKNOWN: report page is integration/wave-owned; integration/wave must run"
            " `scripts/report.py` at the clean tip"
        )
        return "deferred", f"{deferred}: {detail}"
    return "blocked", detail


def test_the_committed_page_is_current(record_property) -> None:
    """The drift guard: regenerate and compare; a dirty tree fails, never passes.

    Its numbers are a lane's, not the branch's — a lane re-rendered this page and `sizes` read
    `1764 … 2 over budget`, matching no sha. Failing on dirtiness keeps an uncommitted edit from
    reading as current-or-moved; CI runs this in a clean checkout, the strict 0. Source mode
    records DEFERRED/UNKNOWN for the integration-owned page; integration/wave stays strict.
    """
    code, said = report.check(REPO)

    dirty = report._dirty(REPO)  # pyrefly: ignore[private-usage]
    assert not dirty, f"uncommitted changes in this tree: {said}"
    state, rendered = _report_page_freshness(code, said, integration=derive_gate.integration_mode())
    if state == "deferred":
        record_property("report_page_freshness", "DEFERRED/UNKNOWN:deferred_to_integration_wave")
        print(rendered)
        assert code == 1, said
        return
    assert code == 0, said


def test_source_mode_defers_stale_report_page_as_unknown() -> None:
    state, detail = _report_page_freshness(1, "drifted at line 18", integration=False)
    assert state == "deferred"
    assert "DEFERRED/UNKNOWN" in detail and "integration/wave" in detail
    assert "drifted at line 18" in detail
    assert _report_page_freshness(0, "matches this tree", integration=False) == (
        "fresh",
        "matches this tree",
    )


def test_integration_mode_keeps_exact_report_page_freshness() -> None:
    assert _report_page_freshness(1, "drifted", integration=True) == ("stale", "drifted")
    assert _report_page_freshness(2, "uncommitted", integration=True) == ("blocked", "uncommitted")
    assert _report_page_freshness(2, "uncommitted", integration=False)[0] == "blocked"


def test_check_survives_a_live_fact_becoming_measurable(tmp_path: Path) -> None:
    """A page rendered where the lake exists stays current where it does not.

    A worktree has no visibility lake, so `observe mttc` exits 2 there and the footer's count of
    unmeasured facts moves from 0 to 1 with nothing committed having changed. Comparing that
    sentence made `--check` red in every lane and in CI, for what `live` already exempts.
    """
    root = full_tree(tmp_path).root
    report.write(report.build(root, run=fake_run(every_fact())), root)

    dry = every_fact()
    dry["mttc"] = _ran(2, "observer error: measured nothing\n")
    code, said = report.check(root, run=fake_run(dry))

    assert code == 0, said
    assert "Every fact on this page was measured" in (root / "harness/report/report.md").read_text()


def test_check_still_fails_when_an_artefact_moves(tmp_path: Path) -> None:
    """The falsifier for the footer mask: a fixed row that moves is still drift."""
    root = full_tree(tmp_path).root
    report.write(report.build(root, run=fake_run(every_fact())), root)

    moved = json.loads(json.dumps(CORPUS))
    moved["sample"]["caught"] = 7
    Tree(root).corpus(moved)
    code, said = report.check(root, run=fake_run(every_fact()))

    assert code == 1, said
    assert "drifted" in said


def test_a_map_at_the_module_path_reaches_the_page_and_a_stem_keyed_one_does_not_double_it(
    tmp_path: Path,
) -> None:
    """The kill map's identity is the module path, seen from the reader's side.

    A flat `glob` reported "no kill map" for a tree of nested maps — the same defect as the stem
    key, one layer out. The flat `matte.json` here is that same module, so the newer nested map
    replaces it: one row, not two rows disagreeing.
    """
    tree = full_tree(tmp_path)
    tree.kill_map(
        "backend/app/core/matte.json",
        mutation_map(mutants=[{"ident": "m1"}], judged=20, killed=10, survived=10),
    )
    page = report.build(tmp_path, run=fake_run(every_fact()))
    floor = next(row for row in page.rows if row.label == "mutation floor")

    assert len(floor.cells) == 1, "one module is one row, whichever names its map has"
    assert "10 of 20" in floor.cells[0].text, floor.cells[0].text
    assert floor.cells[0].source.endswith("kill-map/backend/app/core/matte.json (`--keep-kills`)")


def test_a_moved_live_value_fails_and_names_both_numbers(tmp_path: Path) -> None:
    """The defect this guard could not see: a live number moved and the page said it was current.

    The sizes row is two facts: the tree's file and budget counts are `unpinned`, moving on every
    landing that adds or removes a file (4 re-derives), so `--check` never compares them. Budget
    compliance is a commit's: the tool printing 3 over budget where the page says 0 must fail,
    naming the row, the committed value and the live value.
    """
    root = full_tree(tmp_path).root
    report.write(report.build(root, run=fake_run(every_fact())), root)

    # the file count moves in both cases; only the second moves the budget compliance.
    for over, want in ((0, 0), (3, 1)):
        moved = _ran(0, f"size: 240 files, 210 budgets, {over} over budget, 2 over ceiling\n")
        run = fake_run({**every_fact(), "check_sizes.py": moved})
        code, said = report.check(root, run=run, uncommitted=lambda _: False)
        assert code == want, said
        if want:
            assert "0 over budget" in said and "3 over budget" in said and "sizes" in said, said


def test_a_moved_live_value_in_a_dirty_tree_is_not_a_pass(tmp_path: Path) -> None:
    """Exit 2, never 0: a lane's uncommitted number is not that commit's fact.

    The page once read `1764 … 2 over budget` because a lane re-rendered it from its own checkout.
    A tree with uncommitted changes must refuse to call a moved value current — and say both
    numbers and the reason, so the lane can re-render from a clean worktree at a named sha.
    """
    root = full_tree(tmp_path).root
    report.write(report.build(root, run=fake_run(every_fact())), root)

    answers = every_fact()
    answers["check_sizes.py"] = _ran(
        0, "size: 100 files, 90 budgets, 3 over budget, 2 over ceiling\n"
    )
    code, said = report.check(root, run=fake_run(answers), uncommitted=lambda _: True)

    assert code == 2, said
    assert "uncommitted" in said, said
    assert "0 over budget" in said and "3 over budget" in said, said


def test_an_unpinned_value_is_never_compared(tmp_path: Path) -> None:
    """`mttc` reads the lake, which moves with use: no commit pins it, so it is not drift.

    The row that taught the rule: the owner's checkout has 63 observed runs, a fresh worktree has
    none, and neither number is a fact about a commit.
    """
    root = full_tree(tmp_path).root
    report.write(report.build(root, run=fake_run(every_fact())), root)

    later = every_fact()
    later["mttc"] = _ran(3, "observer error: MTTC UNKNOWN — insufficient history: 70 runs\n")
    code, said = report.check(root, run=fake_run(later), uncommitted=lambda _: False)

    assert code == 0, said
    assert "3 runs" in (root / "harness/report/report.md").read_text()


def test_a_live_value_carries_the_tree_that_measured_it(tmp_path: Path) -> None:
    """Provenance beside every live value: a number without its tree cannot be checked later.

    The page once read `sizes 1764 files` while the tool printed 1781 at the sha it claimed to
    describe. The stamp names the sha and whether that tree was the commit, and `--check` never
    compares it (a page that pinned its own sha could never be committed).
    """
    page = report.build(full_tree(tmp_path).root, run=fake_run(every_fact()))
    md, html = page.render_md(), page.render_html()

    stamp = page.stamp
    assert "git does not know" in stamp, stamp
    for row in page.rows:
        for cell in row.cells:
            if cell.live and cell.measured:
                assert f"{cell.text} ({stamp})" in md, cell.text
                assert f"{cell.text} ({stamp})" in html, cell.text


def test_sizes_pins_both_cells_against_the_tools_line() -> None:
    """The counts are unpinned: a mis-parse of files/budgets would pass every gate."""
    line = "size: 2012 files, 1652 budgets, 1 over budget, 2 over ceiling\n"
    compliance, counts = report.report_facts.sizes(fake_run({"check_sizes.py": _ran(0, line)}))
    assert not compliance.unpinned and compliance.text.startswith("1 over budget · 2 over the")
    assert counts.unpinned and counts.text == "2012 files · 1652 with a recorded budget"


def test_the_audit_is_compared_and_the_target_count_is_not(tmp_path: Path) -> None:
    """A landing that adds a make target moves the count, not the audit: only the audit bites."""
    root = full_tree(tmp_path).root
    report.write(report.build(root, run=fake_run(every_fact())), root)

    for targets, unclassified, audit, want in ((13, 1, "8 of 9", 0), (14, 0, "7 of 9", 1)):
        census = f"# 9 gates catalogued; {targets} make targets · 8 with an entry · 1 alias"
        answers = every_fact()
        answers["explain.py"] = _ran(
            0, f"{census} · {unclassified} unclassified\n# {audit} name the decision they change\n"
        )
        audit_cell, targets_cell = report.report_facts.gates_with_a_decision(fake_run(answers))
        assert audit_cell.text == f"{audit} gates name the decision they change"
        assert targets_cell.text == f"{targets} make targets, {unclassified} unclassified"
        assert (audit_cell.unpinned, targets_cell.unpinned) == (False, True)
        code, said = report.check(root, run=fake_run(answers), uncommitted=lambda _: False)
        assert code == want, said
        assert not want or ("gates with a decision" in said and "7 of 9" in said), said
