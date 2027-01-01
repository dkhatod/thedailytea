"""The harness's own bill: a page that may only print what an artefact measured.

`make scorecard` joins five owners — the guarded runs (`receipts.jsonl`), git (`worktree list`),
the lane handoffs, `STUDIES.md` and the interviews — and its failure mode is not a crash: it is a
plausible number that no artefact backs, or a *split* nobody measured. So the tests here pin the
four rules the brief names, each on the smallest input that shows it:

1. **a source that is absent is NOT MEASURED with the path, never a zero.**
2. **a receipt row that cannot be parsed is banded `(unclassified)`, never dropped** — a total
   that silently loses rows is the cheapest lie on the page.
3. **a percentile below five rows is refused** (`n<5, not reported`), never extrapolated from two.
4. **the guard compares only tree-derived rows**: a receipt moving must not red it, and a dirty
   tree is exit 2 whether or not a value moved, because that page cannot vouch for itself.

Everything is answered through the module's own seams (`root`, `run`, `receipts`), never by
monkeypatching: `run` is a fake child, `receipts` a fixture file.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import harness.scorecard as scorecard  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.scorecard import facts, worktree  # noqa: E402  # pyrefly: ignore[missing-import]


def _ran(code: int = 0, out: str = "", err: str = "") -> scorecard.Ran:
    return scorecard.Ran(code=code, stdout=out, stderr=err)


class Tree:
    """A fixture root: the files the page reads, and a fake child for the three git questions."""

    def __init__(self, root: Path) -> None:
        self.root = root
        (root / facts.SOURCES).mkdir(parents=True, exist_ok=True)

    def receipts(self, rows: list[dict]) -> Tree:
        path = self.root / "runs" / facts.RECEIPTS_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        return self

    def study(self, studies: list[dict], sha: str = "abc1234") -> Tree:
        path = self.root / facts.SOURCES / "studies.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"via": "STUDIES.md", "sha": sha, "at": "now", "studies": studies})
        )
        return self

    @property
    def runs(self) -> Path:
        return self.root / "runs" / facts.RECEIPTS_NAME


def _receipt(**over: Any) -> dict:
    row: dict[str, Any] = {
        "ts": "2026-12-14T10:00:00Z",
        "seconds": 10,
        "peak_mb": 100,
        "cap_mb": 3000,
        "timeout_s": 600,
        "exit": 0,
        "sha": "abc1234",
        "branch": "feat/shared",
        "dirty": False,
        "cmd": "uv run pytest scripts/tests/test_x.py ",
    }
    row.update(over)
    return row


# --- 1. an absent source is not a zero ------------------------------------------------------
def test_no_receipts_says_not_measured_and_names_the_path(tmp_path: Path) -> None:
    page = scorecard.page(tmp_path, receipts=tmp_path / "runs" / facts.RECEIPTS_NAME)
    guarded = page.rows[0]
    assert guarded.label == "guarded runs"
    cell = guarded.cells[0]
    assert not cell.measured, "an absent receipts file must not print 0 runs"
    assert "no receipts.jsonl at" in cell.why
    assert str(tmp_path / "runs" / facts.RECEIPTS_NAME) in cell.why
    assert scorecard.exit_code(page) == 2, "a page with a NOT MEASURED fact exits 2"


def test_display_keeps_a_path_under_home_out_of_a_committed_page(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    outside = tmp_path / "shared" / ".cache" / facts.RECEIPTS_NAME
    assert facts.display(outside, root=tmp_path / "tree") == f"~/{outside.relative_to(tmp_path)}"
    cell = facts.guarded_runs([_receipt()], outside, root=tmp_path / "tree")
    assert cell.source == f"~/{outside.relative_to(tmp_path)}", cell.source
    inside = tmp_path / "tree" / "harness" / "page.md"
    assert facts.display(inside, root=tmp_path / "tree") == "harness/page.md"
    elsewhere = tmp_path.parent / "elsewhere" / "file.txt"
    assert facts.display(elsewhere) == str(elsewhere)


def test_display_prefers_the_shared_checkout_relative_path(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    shared = tmp_path / "Documents" / "tea"
    root = tmp_path / "worktree"
    path = shared / ".cache" / "tdt-visibility" / "runs" / facts.RECEIPTS_NAME
    monkeypatch.setattr(facts, "shared_checkout", lambda root=None: shared, raising=False)
    assert facts.display(path, root=root) == f".cache/tdt-visibility/runs/{facts.RECEIPTS_NAME}"
    cell = facts.guarded_runs([_receipt()], path, root=root)
    assert cell.source == f".cache/tdt-visibility/runs/{facts.RECEIPTS_NAME}", cell.source


def test_an_absent_receipts_path_under_home_prints_the_tilde_form(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    path = tmp_path / "runs" / facts.RECEIPTS_NAME
    cell = facts.guarded_runs([], path)
    assert cell.why == f"no {facts.RECEIPTS_NAME} at ~/runs/{facts.RECEIPTS_NAME}", cell.why


def test_the_reads_dir_is_the_existing_seam_not_a_hardcoded_path(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "elsewhere"))
    assert facts.receipts_path() == tmp_path / "elsewhere" / facts.RECEIPTS_NAME


# --- 2. an unparsable command is banded, never dropped --------------------------------------
def test_an_unparsable_command_is_a_band_and_the_shares_still_sum(tmp_path: Path) -> None:
    tree = Tree(tmp_path).receipts(
        [
            _receipt(cmd="uv run pytest a.py"),
            _receipt(cmd="uv run pytest b.py"),
            _receipt(cmd="   "),
            _receipt(cmd=""),
        ]
    )
    rows, why = facts.load_receipts(tree.runs)
    assert why == ""
    cell = facts.tool_mix(rows, total=len(rows))
    assert cell.measured
    assert "(unclassified) 2" in cell.text, cell.text
    assert "pytest 2" in cell.text, cell.text


# --- 3. a percentile below five rows is refused ---------------------------------------------
def test_a_percentile_is_refused_below_five_rows() -> None:
    rows = [_receipt(cmd="uv run python scripts/verdict.py ", seconds=s) for s in (9, 1)]
    cell = facts.gate_cost(rows)
    assert "verdict n=2" in cell.text and "n<5, not reported" in cell.text, cell.text


def test_a_percentile_is_reported_at_five_rows_and_names_its_rank() -> None:
    secs = [2, 2, 3, 3, 3, 30]
    rows = [_receipt(cmd="uv run python scripts/static_delta.py --base x", seconds=s) for s in secs]
    cell = facts.gate_cost(rows)
    assert "static_delta n=6 p50 3 s p95 30 s (nearest rank)" in cell.text, cell.text


def test_nearest_rank_never_interpolates_a_missing_value() -> None:
    assert facts.percentile([1, 2, 3, 4, 100], 50) == 3
    assert facts.percentile([1, 2, 3, 4, 100], 95) == 100
    assert facts.percentile([1, 2], 95) is None, "two rows cannot state a p95"


# --- 4. the cost story is CPU seconds, and wall time is not a substitute --------------------
def test_a_receipt_without_cpu_s_says_the_field_is_missing(tmp_path: Path) -> None:
    rows = [_receipt(seconds=7)]
    cell = facts.cpu_cost(rows)
    assert cell.text == "cpu_s: NOT MEASURED (field landed after these rows)", cell.text


def test_cpu_s_is_summed_when_the_field_is_there_and_the_partial_case_is_named() -> None:
    full = [_receipt(cpu_s=3), _receipt(cpu_s=4)]
    assert facts.cpu_cost(full).text == "cpu_s 7 s (2 rows carry it)"
    half = [_receipt(cpu_s=3), _receipt()]
    assert "1 of 2 rows carry it" in facts.cpu_cost(half).text


# --- suite peaks: a null peak is excluded and counted ---------------------------------------
def test_a_null_peak_is_excluded_and_counted_in_the_footnote() -> None:
    rows = [
        _receipt(peak_mb=100, cmd="uv run pytest a.py"),
        _receipt(peak_mb=900, cmd="uv run pytest b.py"),
        _receipt(peak_mb=None, cmd="uv run pytest c.py"),
    ]
    cell = facts.suite_peaks(rows)
    assert "max 900 MB" in cell.text, cell.text
    assert "1 row has no peak_mb (excluded)" in cell.text, cell.text


def test_a_kill_is_either_the_guards_exit_or_the_run_past_its_own_timeout() -> None:
    rows = [
        _receipt(exit=137),
        _receipt(seconds=700, timeout_s=600),
        _receipt(exit=124),
        _receipt(seconds=1),
    ]
    cell = facts.suite_peaks(rows)
    assert "3 of 4 killed (75 %)" in cell.text, cell.text
    assert "2 killed by the guard (137/124)" in cell.text, cell.text
    assert "1 ran past their timeout_s" in cell.text, cell.text


# --- lane attribution: the sentence, not a fake split --------------------------------------
def test_lane_attribution_prints_the_sentence_when_no_row_carries_a_lane() -> None:
    rows = [_receipt(branch="feat/shared") for _ in range(83)] + [_receipt(branch="lane/other")]
    cell = facts.lane_attribution(rows)
    assert not cell.measured
    assert cell.why == (
        "83 of 84 rows carry the shared branch `feat/shared`; no receipt has a `lane` field, "
        "so per-lane adoption is unknown — see #170"
    ), cell.why


def test_lane_attribution_groups_when_a_receipt_has_the_field() -> None:
    rows = [_receipt(lane="scorecard"), _receipt(lane="scorecard"), _receipt(lane="capacity")]
    cell = facts.lane_attribution(rows)
    assert cell.measured and "scorecard 2" in cell.text and "capacity 1" in cell.text


# --- landing latency: a join that says 0 of N rather than inventing a stamp ----------------
def test_landing_latency_says_zero_of_n_when_no_lane_stamps_its_end(tmp_path: Path) -> None:
    handoffs = tmp_path / "harness-local/evidence/handoffs"
    handoffs.mkdir(parents=True)
    (handoffs / "a.md").write_text("# a handoff\nno stamp here\n")
    (handoffs / "b.md").write_text("# another\nstill nothing\n")
    cell = worktree.landing_latency(tmp_path, run=None)
    assert not cell.measured
    assert cell.why == "0 of 2 lane logs stamp their end", cell.why


def test_landing_latency_joins_an_end_stamp_to_the_landing_commits_committer_time(
    tmp_path: Path,
) -> None:
    handoffs = tmp_path / "harness-local/evidence/handoffs"
    handoffs.mkdir(parents=True)
    (handoffs / "a.md").write_text("end: 2026-12-14T10:00:00Z\nlanded: abc1234\n")

    def run(argv):
        assert tuple(argv[:2]) == ("git", "log"), argv
        return _ran(out="abc1234 1797244200 feat: x\n")

    cell = worktree.landing_latency(tmp_path, run=run)
    assert cell.measured, cell.why
    assert "1 of 1 lane logs joined" in cell.text and "1 800 s" in cell.text, cell.text


# --- unlanded patches: live, never from a file ---------------------------------------------
def test_unlanded_patches_counts_ahead_branches_detached_trees_and_dirt(tmp_path: Path) -> None:
    listing = (
        f"worktree {tmp_path}\nHEAD abc\nbranch refs/heads/lane/scorecard\n\n"
        f"worktree {tmp_path}/detached\nHEAD def\ndetached\n\n"
        f"worktree {tmp_path}/clean\nHEAD ghi\nbranch refs/heads/main\n\n"
    )

    def run(argv):
        if tuple(argv[:2]) == ("git", "rev-parse"):
            return _ran(out="abc\n")
        if tuple(argv[:2]) == ("git", "worktree"):
            return _ran(out=listing)
        if tuple(argv[:2]) == ("git", "rev-list"):
            return _ran(out="12\n" if "lane/scorecard" in argv[-1] else "0\n")
        if tuple(argv[:2]) == ("git", "-C"):
            return _ran(out="" if argv[2] == str(tmp_path / "clean") else " M x\n")
        raise AssertionError(argv)

    cell = worktree.unlanded(tmp_path, run=run)
    assert "3 worktrees" in cell.text, cell.text
    assert "1 branch ahead of origin/main (lane/scorecard +12)" in cell.text, cell.text
    assert "1 detached" in cell.text and "2 dirty trees" in cell.text, cell.text


# --- adoption: a tool with no run is a fact, not a blank ------------------------------------
def test_adoption_says_never_used_for_a_tool_with_no_run() -> None:
    rows = [_receipt(cmd="make find TERM=card ")]
    cell = facts.adoption(rows)
    assert "find 1 of 1 runs" in cell.text, cell.text
    assert "cover 0 (never used)" in cell.text, cell.text
    assert "no paired before/after" in cell.text, cell.text


def test_adoption_names_the_denominator_every_kit_count_needs() -> None:
    """A kit count over a lake that predates the field measures the author, so it prints the split.

    100 of 115 rows landed before `kit` existed and no base before the guard could emit one, so
    `13 kit rows` alone reads as a fleet habit. Under three lanes the cell refuses the rate.
    """
    rows = [_receipt() for _ in range(3)]
    rows.append(
        _receipt(kit="quick", lane="one", sha="aaa", cmd="uv run python scripts/quick.py --base x")
    )
    cell = facts.adoption(rows)
    assert "adoption: NOT MEASURABLE until 3 lanes" in cell.text, cell.text
    assert "1 of 4 runs, 1 lane(s), 1 sha(s)" in cell.text, cell.text
    assert "find · explain · cost · verdict have no guard" in cell.text


def test_a_forged_kit_label_is_printed_as_a_label_and_never_counted() -> None:
    """`MEMGUARD_KIT=quick … sh scripts/memguard.sh … true` is a verb nothing ran.

    `cmd` is the witness.
    """
    rows = [
        _receipt(kit="quick", lane="one", sha="aaa", cmd="true"),
        _receipt(kit="find", lane="one", sha="aaa", cmd="true"),
    ]
    cell = facts.adoption(rows)
    assert "NOT MEASURABLE" in cell.text, cell.text
    label = "2 row(s) name a verb no command in the row invokes — label only, not adoption"
    assert label in cell.text, cell.text


# --- trust: seven rows, one sentence for the study with no result --------------------------
def test_a_study_marked_unstarted_is_not_measured_with_the_sentence(tmp_path: Path) -> None:
    tree = Tree(tmp_path).study(
        [
            {
                "id": "S3 cause",
                "status": "Unstarted",
                "today": "proposed, no arm run",
                "kill": "no 2x difference",
                "path": "STUDIES.md S3",
            }
        ]
    )
    rows = facts.trust(tree.root)
    assert len(rows) == 1
    cell = rows[0].cells[0]
    assert not cell.measured
    assert cell.why == "study has a protocol, no result", cell.why


def test_a_measured_study_prints_its_number_its_kill_criterion_and_its_path(
    tmp_path: Path,
) -> None:
    tree = Tree(tmp_path).study(
        [
            {
                "id": "S1 sensitivity",
                "status": "Observed",
                "today": "14 / 19 = 74 %",
                "kill": "below 60 %",
                "path": "STUDIES.md S1",
            }
        ]
    )
    cell = facts.trust(tree.root)[0].cells[0]
    assert cell.measured
    assert cell.text == "14 / 19 = 74 % · kill: below 60 % · STUDIES.md S1", cell.text
    assert not cell.live, "a captured study row is tree-derived: the guard must compare it"


def test_a_captured_artefact_without_a_sha_is_refused_by_name(tmp_path: Path) -> None:
    tree = Tree(tmp_path).study([], sha="")
    cell = facts.trust(tree.root)[0].cells[0]
    assert not cell.measured and "no sha" in cell.why, cell.why


def test_interviews_live_under_the_product_neutral_local_root() -> None:
    assert Path("harness-local/evidence/worklogs/interviews.jsonl") == facts.INTERVIEWS


def test_interviews_split_evidenced_from_unevidenced(tmp_path: Path) -> None:
    path = tmp_path / facts.INTERVIEWS
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({"evidenced": True, "estimate_saved_s": 10})
        + "\n"
        + json.dumps({"evidenced": False})
        + "\n"
    )
    cell = facts.interviews(tmp_path)
    assert cell.measured and "2 rows" in cell.text and "1 evidenced" in cell.text, cell.text


def test_no_interviews_is_not_measured_with_the_sentence(tmp_path: Path) -> None:
    cell = facts.interviews(tmp_path)
    assert not cell.measured and cell.why == "no interviews yet", cell.why


# --- the page: one row per question, and the nine the brief names ---------------------------
def test_the_page_has_the_rows_the_brief_names(tmp_path: Path) -> None:
    page = scorecard.page(tmp_path)
    labels = [row.label for row in page.rows]
    for label in (
        "guarded runs",
        "tool mix",
        "lane attribution",
        "gate cost p50/p95",
        "suite peaks",
        "landing latency",
        "unlanded patches",
        "adoption",
        "interviews",
    ):
        assert label in labels, (label, labels)
    assert sum(label.startswith("trust · ") for label in labels) >= 1


def test_json_is_the_page_as_data(tmp_path: Path) -> None:
    Tree(tmp_path).receipts([_receipt()])
    page = scorecard.page(tmp_path)
    document = json.loads(scorecard.render_json(page))
    assert document["missing"] == len(page.missing)
    assert {row["label"] for row in document["rows"]} == {row.label for row in page.rows}
    first = document["rows"][0]["cells"][0]
    assert set(first) >= {"text", "source", "measured", "why", "volatile"}


# --- the guard: only tree-derived rows, and a dirty tree is exit 2 -------------------------
def _page_tree(tmp_path: Path) -> Tree:
    return (
        Tree(tmp_path)
        .receipts([_receipt()])
        .study(
            [
                {
                    "id": "S1 sensitivity",
                    "status": "Observed",
                    "today": "14 / 19 = 74 %",
                    "kill": "below 60 %",
                    "path": "STUDIES.md S1",
                }
            ]
        )
    )


def test_the_guard_is_green_on_the_page_it_just_wrote(tmp_path: Path) -> None:
    tree = _page_tree(tmp_path)
    page = scorecard.page(tree.root)
    scorecard.write(page, tree.root)
    code, said = scorecard.check(tree.root, uncommitted=False)
    assert code == 0, said
    assert "compared" in said and "volatile" in said, said


def test_the_guard_reds_with_the_diff_when_a_captured_value_moved(tmp_path: Path) -> None:
    tree = _page_tree(tmp_path)
    scorecard.write(scorecard.page(tree.root), tree.root)
    tree.study(
        [
            {
                "id": "S1 sensitivity",
                "status": "Observed",
                "today": "13 / 19 = 68 %",
                "kill": "below 60 %",
                "path": "STUDIES.md S1",
            }
        ]
    )
    code, said = scorecard.check(tree.root, uncommitted=False)
    assert code == 1, said
    assert "committed:" in said and "rendered:" in said, said
    assert "13 / 19 = 68 %" in said and "14 / 19 = 74 %" in said, said


def test_the_guard_exits_two_on_a_dirty_tree_even_when_nothing_moved(tmp_path: Path) -> None:
    tree = _page_tree(tmp_path)
    scorecard.write(scorecard.page(tree.root), tree.root)
    code, said = scorecard.check(tree.root, uncommitted=True)
    assert code == 2, said
    assert "uncommitted" in said and "cannot vouch" in said, said


def test_a_receipts_row_moving_never_reds_the_guard(tmp_path: Path) -> None:
    tree = _page_tree(tmp_path)
    scorecard.write(scorecard.page(tree.root), tree.root)
    tree.receipts([_receipt(seconds=999), _receipt(exit=137), _receipt(cmd=" " * 8)])
    code, said = scorecard.check(tree.root, uncommitted=False)
    assert code == 0, said
    assert "guarded runs" in said, "the check must name the rows it refused to compare"


def test_a_page_that_was_never_written_says_so_instead_of_passing(tmp_path: Path) -> None:
    tree = _page_tree(tmp_path)
    code, said = scorecard.check(tree.root, uncommitted=False)
    assert code == 1, said
    assert "not committed" in said and "make scorecard" in said, said


# --- the census: the target decides nothing, and says why ----------------------------------
def test_the_make_target_is_classified_in_the_census() -> None:
    sys.path.insert(0, str(REPO / "scripts"))
    import explain_targets  # pyrefly: ignore[missing-import]

    row = explain_targets.non_gate("scorecard")
    assert row is not None, "a make target with no classification fails the census"
    assert "scorecard" in row.does
