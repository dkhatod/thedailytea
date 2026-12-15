"""`scripts/ops.py`: the first command of an unattended night, and the three things it may not do.

The failure this file guards is not a crash. It is a loop that *looks* like it ran: a page full of
plausible numbers produced by a broken ruler, a branch reported landable and merged at 04:00 with
nobody reading, or a run that died at 09:01 leaving nothing to read at 09:02. So each test names the
accident it prevents, and the fake is the seam `ops.run` — the one place this module touches a child
process, so a test can answer for `make`, for `git` and for another lane's worktree without a repo:

1. **A red at step 1 stops the run** — no page is built from a ruler that cannot answer.
2. **Nothing mutating is ever run** — the loop may not merge, rebase, reset, revert, delete or push.
3. **`--dry-run` runs nothing and writes nothing** — a plan that costs four minutes is not a plan.
4. **A missing source is NOT MEASURED, not a failure** — `--check` exits 1 only when the page it
   promised cannot be produced; an absent number still gets its row and its reason.
5. **Over budget names the slow step** — the promise is 300 s, and a broken promise must point at
   the instrument that broke it, or the next person re-measures everything.
6. **The page fits on a screen** and carries all five sections, the owner rows with a reversible
   default and a date. A page that grows an essay is a page with no reader.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import ops  # noqa: E402  # pyrefly: ignore[missing-import]
import ops_page  # noqa: E402  # pyrefly: ignore[missing-import]

MUTATING = {
    "merge",
    "rebase",
    "reset",
    "revert",
    "cherry-pick",
    "push",
    "rm",
    "clean",
    "stash",
    "restore",
    "switch",
    "checkout",
    "commit",
    "add",
    "tag",
    "gc",
}


class Fake:
    """Every child the loop spawns, answered by the first rule whose key appears in its argv."""

    def __init__(self, *rules: tuple[str, ops.Ran], default: ops.Ran | None = None):
        self.rules = list(rules)
        self.default = default or ops.Ran(code=0, seconds=0.01, out="ok")
        self.calls: list[list[str]] = []
        self.cwds: list[Path] = []

    def __call__(self, argv, *, cwd=ops.ROOT, timeout=120):
        self.calls.append(list(argv))
        self.cwds.append(Path(cwd))
        joined = " ".join(argv)
        for key, answer in self.rules:
            if key in joined:
                return answer
        return self.default

    def keys(self) -> list[str]:
        return [" ".join(c) for c in self.calls]

    def ran(self, fragment: str) -> bool:
        return any(fragment in k for k in self.keys())

    def git_verbs(self) -> list[str]:
        return [c[1] for c in self.calls if c[:1] == ["git"] and len(c) > 1]


def ok(seconds: float = 0.01, out: str = "ok\n") -> ops.Ran:
    return ops.Ran(code=0, seconds=seconds, out=out)


def full(*rules: tuple[str, ops.Ran]) -> Fake:
    """A run where every step answers green, so a test can change exactly one row."""
    return Fake(
        *rules,
        ("for-each-ref", ops.Ran(code=0, seconds=0.01, out="refs/remotes/origin/land/queue5\n")),
        ("rev-parse", ops.Ran(code=0, seconds=0.01, out="6de507b4a\n")),
        ("branch -r --no-merged", ops.Ran(code=0, seconds=0.01, out="origin/lane/aaa\n")),
        ("rev-list", ops.Ran(code=0, seconds=0.01, out="3\n")),
        ("merge-tree", ops.Ran(code=0, seconds=0.01, out="tree\n")),
        ("worktree list", ops.Ran(code=0, seconds=0.01, out="")),
    )


@pytest.fixture
def page_dir(tmp_path: Path) -> Path:
    return tmp_path / "ops"


# 1 — the ruler first ---------------------------------------------------------------------------
def test_a_red_selftest_stops_the_run_and_still_leaves_a_page(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    """An instrument that cannot answer makes every later number decoration; the page says so."""
    fake = full(("make selftest", ops.Ran(code=1, seconds=1.0, out="1 red(s)\n")))
    monkeypatch.setattr(ops, "run", fake)

    outcome = ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")

    assert outcome.code == ops.EXIT_HARD
    assert not fake.ran("make report"), "a red selftest must not spend a minute on the pages"
    assert not fake.ran("make reds")
    text = (page_dir / "2026-12-14.md").read_text()
    assert "What needs the owner" in text or "stopped" in text
    assert "`selftest` is red" in text, "the page must name the instrument that stopped the loop"


def test_the_page_is_written_even_when_the_loop_stopped(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    """A page that only exists on a good night is a page nobody trusts at 06:00."""
    monkeypatch.setattr(ops, "run", full(("make selftest", ops.Ran(code=1, seconds=1.0))))
    ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")
    assert (page_dir / "2026-12-14.md").exists()


# 2 — the irreversibility line ------------------------------------------------------------------
def test_the_loop_never_runs_a_mutating_git_verb(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    """No unattended merge, revert or deletion. This is the rule the whole design is bent for."""
    fake = full()
    monkeypatch.setattr(ops, "run", fake)

    ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")

    verbs = set(fake.git_verbs())
    assert verbs, "the landing queue must ask git something"
    assert not (verbs & MUTATING), f"the loop ran a mutating verb: {sorted(verbs & MUTATING)}"
    assert not fake.ran("git push")
    assert not fake.ran("git checkout")


def test_the_source_says_it_merges_nothing() -> None:
    """A future edit that shells out `git merge` escapes the fake; the text has to stay honest."""
    source = (ROOT / "scripts" / "ops.py").read_text()
    assert '"merge",' not in source.replace("merge-tree", ""), "ops.py may not compose `git merge`"
    assert "--ff-only" not in source


def test_landable_counts_only_a_clean_merge_with_green_gates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`LANDABLE (n)` is a claim about a lander's morning — measured, never inferred."""
    clean = Fake(
        ("for-each-ref", ops.Ran(code=0, seconds=0.01, out="refs/remotes/origin/land/queue5\n")),
        ("rev-parse", ops.Ran(code=0, seconds=0.01, out="6de507b4a\n")),
        (
            "branch -r --no-merged",
            ops.Ran(code=0, seconds=0.01, out="origin/lane/aaa\norigin/lane/bbb\n"),
        ),
        ("rev-list", ops.Ran(code=0, seconds=0.01, out="2\n")),
        ("merge-tree", ops.Ran(code=1, seconds=0.01, out="tree\na.py\n")),
        ("worktree list", ops.Ran(code=0, seconds=0.01, out="")),
    )
    monkeypatch.setattr(ops, "run", clean)
    measure = ops.landing_queue(budget=0)

    assert measure.facts["candidates"] == 2
    assert measure.facts["landable"] == 0, "a conflict is never landable"
    assert all(r["verdict"] == "CONFLICT" for r in measure.facts["rows"])
    assert "LANDABLE (0)" in measure.detail


def test_a_branch_with_no_worktree_is_not_measured_rather_than_green(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = Fake(
        ("for-each-ref", ops.Ran(code=0, seconds=0.01, out="refs/remotes/origin/land/queue5\n")),
        ("rev-parse", ops.Ran(code=0, seconds=0.01, out="6de507b4a\n")),
        ("branch -r --no-merged", ops.Ran(code=0, seconds=0.01, out="origin/lane/aaa\n")),
        ("rev-list", ops.Ran(code=0, seconds=0.01, out="1\n")),
        ("merge-tree", ops.Ran(code=0, seconds=0.01, out="tree\n")),
        ("worktree list", ops.Ran(code=0, seconds=0.01, out="")),
    )
    monkeypatch.setattr(ops, "run", fake)
    row = ops.landing_queue(budget=0).facts["rows"][0]

    assert row["verdict"] == "MERGEABLE, gates NOT MEASURED"
    assert "no worktree" in row["gates_detail"]


def test_no_queue_ref_is_not_measured(monkeypatch: pytest.MonkeyPatch) -> None:
    """A loop pointed at a repo without `origin/land/queueN` must say so, not print 0."""
    monkeypatch.setattr(ops, "run", Fake(("for-each-ref", ops.Ran(code=0, seconds=0.0, out=""))))
    measure = ops.landing_queue(budget=0)
    assert measure.status == ops.UNMEASURED
    assert "queue" in measure.detail


# 3 — the plan is free --------------------------------------------------------------------------
def test_dry_run_runs_nothing_and_writes_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def explode(*_a, **_k):
        raise AssertionError("--dry-run must not spawn a child")

    monkeypatch.setattr(ops, "run", explode)
    code = ops.main(["--dry-run", "--page-dir", str(tmp_path / "ops")])

    assert code == ops.EXIT_CLEAN
    assert not (tmp_path / "ops").exists(), "--dry-run wrote a directory"
    printed = capsys.readouterr().out
    assert printed.index("selftest") < printed.index("reds"), "the plan prints the real order"


def test_the_plan_order_is_the_contract() -> None:
    keys = [s.key for s in ops.plan("2026-12-14", json_mode=False)]
    assert keys == [
        "reap",
        "quick",
        "selftest",
        "land",
        "reds",
        "scorecard",
        "report",
        "life",
        "claims",
        "flakes",
        "page",
    ], (
        "LAW-QUEUE 58: `reds` refuses a dirty tree and every page step below it writes a tracked "
        "file, so a `reds` after them is structurally NOT MEASURED"
    )
    assert [s.key for s in ops.plan("2026-12-14", json_mode=False) if s.hard] == [
        "selftest",
        "page",
    ], "only two steps may stop the loop, and both are named in the docstring"


# 4 — a missing source is not a failure ---------------------------------------------------------
def test_a_source_that_cannot_be_measured_is_not_a_failure(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    """`report` exit 2 means a fact it could not measure. The page still gets produced."""
    fake = full(("make report", ops.Ran(code=2, seconds=2.0, out="NOT MEASURED (no lake)\n")))
    monkeypatch.setattr(ops, "run", fake)

    # Two runs, because the two halves of the claim are answered by different calls: the code by
    # `--check` (which writes nothing, proved below) and the row's text by the writer.
    assert ops.main(["--check", "--today", "2026-12-14", "--page-dir", str(page_dir)]) == (
        ops.EXIT_CLEAN
    ), "a missing source is NOT MEASURED, never exit 1"
    outcome = ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")
    assert outcome.code == ops.EXIT_FINDING, "a row that is not OK is a finding to read, not a stop"
    text = (page_dir / "2026-12-14.md").read_text()
    assert "`report` red" in text or "`report` NOT MEASURED" in text
    assert "no lake" in text, "the reason travels with the row"


def test_a_missing_target_is_measured_not_guessed(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    """`make flakes` does not exist on this tree: a row with a proven reason, never a guess.

    The absence is proved from `git show HEAD:Makefile` before the command runs (LAW-QUEUE 38:
    "not present" is a claim like any other). That replaces a make traceback with a claim the
    reader can re-run, and it keeps the row NOT MEASURED: absence is a fact about the tool, not a
    red that should teach the loop to stop.
    """
    fake = full(("make flakes", ops.Ran(code=2, seconds=0.0)))
    monkeypatch.setattr(ops, "run", fake)
    monkeypatch.setattr(
        ops, "git", lambda *a, **_k: (0, "flakes:\n" if "flakes" not in a[-1] else "")
    )
    monkeypatch.setattr(
        ops,
        "target_absent",
        lambda t: f"no `{t}:` recipe in Makefile at HEAD - proved: 0",
    )
    ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")
    text = (page_dir / "2026-12-14.md").read_text()
    assert "`flakes` NOT MEASURED" in text, "no target = could not look, never a red"
    assert "no `flakes:` recipe" in text, "the absence is proved, not a make traceback"
    assert not fake.ran("make flakes"), "an absent recipe is not invoked to find out"


def test_check_proves_the_page_without_writing_it(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """LAW-QUEUE 52, second sighting: `main` read `args.check` *after* `write_page` had run.

    A check with a writer's name is the failure the rule exists for -- `make ops ARGS=--check`
    dirtied the tree it was checking, and `reds` (which refuses a dirty tree) was the step that
    then refused. The proof is the directory: `--check` must leave it empty and still say whether
    the page is producible, because "can this loop still produce its page" is answered by the
    rendering, not by the file.
    """
    monkeypatch.setattr(ops, "run", full())

    code = ops.main(["--check", "--today", "2026-12-14", "--page-dir", str(page_dir)])

    assert code == ops.EXIT_CLEAN
    assert not list(page_dir.iterdir()) if page_dir.exists() else True, (
        "--check wrote the page it was only meant to prove"
    )
    held = capsys.readouterr().out
    assert "check: page produced" in held
    assert "NOT written (--check)" in held, "the row must say the page was not written"


def test_check_exits_one_only_when_the_page_cannot_be_produced(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(ops, "run", full())
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("x")

    code = ops.main(["--check", "--today", "2026-12-14", "--page-dir", str(blocker)])

    assert code == ops.EXIT_HARD


# 5 — the promise is 300 s ----------------------------------------------------------------------
def test_over_budget_names_the_slow_step(monkeypatch: pytest.MonkeyPatch, page_dir: Path) -> None:
    """Measured: an instrument that quietly takes 400 s is the reason the loop stops being run."""
    fake = full(("make reds", ops.Ran(code=0, seconds=ops.BUDGET_S + 100, out="0 open\n")))
    monkeypatch.setattr(ops, "run", fake)

    outcome = ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")

    assert outcome.code == ops.EXIT_FINDING
    assert "OVER BUDGET" in page_dir.joinpath("2026-12-14.md").read_text()
    page = outcome.measures[-1]
    assert "reds" in page.detail, "the slow step must be the one named"


def test_a_step_that_hangs_is_killed_with_its_process_group(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`make` is a parent of `uv`, which is a parent of the tool: killing the child alone hangs."""
    ran = ops.run(["sh", "-c", "sleep 30"], timeout=1)
    assert ran.timed_out
    assert ran.seconds < 10, "the timeout must return, not wait for the grandchild"


def test_a_child_never_sees_tdt_lane(monkeypatch: pytest.MonkeyPatch) -> None:
    """A lane that exported TDT_LANE must not poison the loop's own measurement."""
    monkeypatch.setenv("TDT_LANE", "someone-else")
    ran = ops.run(["sh", "-c", 'printf %s "${TDT_LANE:-unset}"'], timeout=10)
    assert ran.out.strip() == "unset"


# 6 — the page ----------------------------------------------------------------------------------
def test_the_page_carries_all_five_sections_and_the_owner_default(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    monkeypatch.setattr(ops, "run", full())
    outcome = ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")
    text = page_dir.joinpath("2026-12-14.md").read_text()

    for section in (
        "## What ran",
        "## The three numbers that moved",
        "## The landing queue",
        "## What needs the owner",
    ):
        assert section in text, f"missing section: {section}"
    assert "if unanswered by" in text.lower(), "silence is not approval: every row is dated"
    assert "option A" in text, "a row with no default is a question that waits forever"
    assert len(text.splitlines()) <= 20, "the promise: a page read with coffee, not an essay"
    assert outcome.measures[-1].facts["lines"] <= 20


def test_escalation_rows_carry_a_date_two_days_out() -> None:
    queue = ops.Measure("land", ops.OK, 0.0, "", {"landable": 2, "candidates": 3, "rows": []})
    rows = ops_page.escalations({}, queue, "2026-12-14")
    assert rows and "unanswered by 2026-12-16" in rows[0].lower()


def test_json_is_the_same_run_with_all_the_rows(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The page drops rows it cannot fit; `--json` is where they go, so nothing is lost."""
    monkeypatch.setattr(ops, "run", full())
    code = ops.main(["--json", "--today", "2026-12-14", "--page-dir", str(page_dir)])
    data = json.loads(capsys.readouterr().out)

    assert code in (ops.EXIT_CLEAN, ops.EXIT_FINDING)
    assert data["head"] == "6de507b4a"
    assert [s["key"] for s in data["steps"]][:4] == ["reap", "quick", "selftest", "land"]
    assert data["budget"] == ops.BUDGET_S


def test_target_absence_is_proved_against_head_not_the_working_tree() -> None:
    """LAW-QUEUE 38: `git show HEAD:Makefile`, because the claim is about a commit.

    `selftest` has a recipe here and `flakes` does not; the proof must separate them without
    running either, and a lane that measured inside a worktree once called a target absent that
    had been in the base for hours.
    """
    assert ops.target_absent("selftest") == "", "a recipe that exists is not called absent"
    reason = ops.target_absent("flakes")
    assert "no `flakes:` recipe" in reason
    assert "git show HEAD:Makefile" in reason, "the claim carries the command that made it"


def test_a_dirty_tree_exit_code_does_not_hide_three_red_instruments(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    """The bug this test was written for: `exit 2` carrying `3 red(s)` ran the whole night.

    `selftest`'s legend says `1` = an instrument failed and `2` = it could not vouch. But a run can
    exit 2 *after* judging instruments red (a dirty worktree with `--allow-dirty` still measures),
    so classification by exit code alone called it NOT MEASURED and the hard stop never fired --
    twenty seconds of numbers from a ruler the loop had been told was broken. LAW-QUEUE 41: a
    correct refusal must not mask another refusal.
    """
    fake = full(
        ("make selftest", ops.Ran(code=2, seconds=1.0, out="selftest: exit 1 — 3 red(s)\n"))
    )
    monkeypatch.setattr(ops, "run", fake)

    outcome = ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")

    assert outcome.code == ops.EXIT_HARD, "three reds is a red whatever code carries it"
    selftest = next(m for m in outcome.measures if m.key == "selftest")
    assert selftest.status == ops.RED, "the printed count decides, not the exit code"
    assert not fake.ran("make report"), "a broken ruler must not price the pages"
    assert not fake.ran("make reds")
    assert "`selftest` is red" in (page_dir / "2026-12-14.md").read_text()


def test_a_stopped_run_never_claims_a_measured_queue(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    """A stopped run used to open \"0 landable of 0 ahead\" — a claim about a queue it never read.

    The queue is step 2; a red at step 1 means it was never reached, and the page must say so. A
    confident zero is worse than an absence: it reads as "nothing to land" when the truth is
    "nobody looked".
    """
    monkeypatch.setattr(
        ops, "run", full(("make selftest", ops.Ran(code=2, seconds=1.0, out="3 red(s)\n")))
    )
    ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")
    text = (page_dir / "2026-12-14.md").read_text()

    assert "landing queue was not measured" in text
    assert "0 landable of 0 ahead" not in text, "a zero nobody measured is a lie"
    assert "ruler is broken" in text, "the first owner row is the reason the loop stopped"


def test_a_quick_run_that_holds_reds_is_never_not_measured() -> None:
    """The same rule as `selftest`, one step over: `2` may not hide a verdict the run already has.

    Measured on this tree: `make quick` → `3 red(s)`, `exit 2`, because a stage declined to measure
    on the same run. `status_of` mapped the code to NOT MEASURED, so the nightly page lost three
    real reds and `step.hard` could not fire. Owner ruling: 1 whenever any stage is red; 2 only
    when nothing is red and a stage declined -- and the mapper may not undo it.
    """
    step = next(one for one in ops.plan("2026-12-15", json_mode=False) if one.key == "quick")
    ran = ops.Ran(
        code=2, seconds=7.9, out="quick: exit 2 — unmeasurable, 3 red(s), 7.9 s of 60 s\n"
    )
    status, detail = ops.status_of(step, ran)
    assert status == ops.RED, detail
    assert "3 red(s)" in detail, detail


def test_the_quick_legend_names_two_for_unmeasurable_and_never_for_a_missing_target() -> None:
    """`ops.py`'s legend said `2 = no quick target on this tree`, and the recipe said `dirty tree`.

    One sentence for all three legends: `2 = could not be measured (and no stage is red) — see the
    named stage; 1 = red`. A target proved absent is `target_absent`'s row, not an exit code.
    """
    step = next(one for one in ops.plan("2026-12-15", json_mode=False) if one.key == "quick")
    assert "could not be measured" in step.legend, step.legend
    assert "no `quick` target" not in step.legend, step.legend
    assert step.unmeasured_codes == (2,), step.unmeasured_codes


# ------- the verdict is the page's own line, not the child's exit code (LAW-QUEUE 57) ----------
#
# On this repo the exit code carries no information for a make step: a failed recipe makes `make`
# exit 2, so `unmeasured_codes=(2,)` cannot tell a red from a decline -- `make quick BASE=cdeefdeb0`
# exits 2 on a page that prints `2 red(s)`. The words are the contract; the count corroborates them.


def quick_ran(*, footer_pad: int = 0, out: str | None = None) -> ops.Ran:
    """The page `make quick` really prints: `render` + `FOOTER` + the verdict, legend on stderr.

    Not a one-line paste: 10 stage rows, the 263-character footer, the tool's verdict on stdout and
    `make`'s own banner plus recipe-failure line on stderr -- the shape that made `tail(4)` cut the
    count off at 300 characters.
    """
    import quick  # pyrefly: ignore[missing-import] - scripts/ is on sys.path

    stages = [
        quick.Stage(
            "shape", 20.0, 6.8, reds=["shape: raw-runner — a raw subprocess.run"], measured=True
        ),
        quick.Stage("static", 15.0, 1.5, measured=True),
        quick.Stage("sizes", 8.0, 0.2, measured=True, detail=["size: 10 changed file(s) checked"]),
        quick.Stage(
            "affected", 15.0, 13.8, reds=["affected — 1 failed, 110 passed"], measured=True
        ),
    ]
    page = quick.render(stages, base="cdeefdeb0", seconds=22.3)
    footer = quick.FOOTER + "x" * footer_pad
    body = f"{page}\n{footer}\nquick: exit 1 — red, 2 red(s), 22.3 s of 60 s\n"
    banner = (
        "quick: exit 1 — 0 = green; 1 = red; 2 = could not be measured (and no stage is red)"
        " — see the named stage\nmake: *** [Makefile:785: quick] Error 2\n"
    )
    return ops.Ran(code=2, seconds=22.3, out=body if out is None else out, err=banner)


def test_a_real_quick_page_that_holds_reds_is_never_not_measured() -> None:
    """The real page, not a one-line stand-in: `tail(4)` is cut at 300 characters and the footer is
    263 of them, so the `N red(s)` the page printed sat 8 characters inside the cut.

    This one passes before the fix and is the regression pin for the artifact; the padded one below
    is the red.
    """
    step = next(one for one in ops.plan("2026-12-15", json_mode=False) if one.key == "quick")
    status, detail = ops.status_of(step, quick_ran())
    assert status == ops.RED, detail
    assert "2 red(s)" in detail, detail


def test_ops_reads_a_red_past_a_footer_that_grew_forty_characters() -> None:
    """The footer grew once this week; nothing failed when it grew. Past 273 characters the ops
    verdict for `make quick` silently reads NOT MEASURED -- and the guard is `len(quick.FOOTER)` in
    `scripts/tests/test_quick.py`, not this cut. The verdict line is the contract, so a longer
    footer may not change the answer at all.
    """
    step = next(one for one in ops.plan("2026-12-15", json_mode=False) if one.key == "quick")
    status, detail = ops.status_of(step, quick_ran(footer_pad=40))
    assert status == ops.RED, detail
    assert "2 red(s)" in detail, detail


def test_the_makefile_legend_is_never_read_as_a_verdict() -> None:
    """`make` prints `quick: exit N — 0 = green; 1 = red; 2 = could not be measured…` *after* the
    page, and it matches the verdict line's shape while containing two of the three verdict words.

    So a reader that accepts a word anywhere in the line turns every green run into a refusal; the
    verdict must *start* the words after the dash, which a legend starting `0 =` never does.
    """
    step = next(one for one in ops.plan("2026-12-15", json_mode=False) if one.key == "quick")
    legend = (
        "quick: exit 2 — 0 = green; 1 = red; 2 = could not be measured (and no stage is red)"
        " — see the named stage\n"
    )
    page = "quick: exit 0 — green, 0 red(s), 1.0 s of 60 s\n"
    assert ops.status_of(step, ops.Ran(code=0, seconds=1.0, out=page, err=legend))[0] == ops.OK
    assert ops.status_of(step, ops.Ran(code=0, seconds=1.0, out="", err=legend))[0] == ops.OK
    assert ops.status_of(step, ops.Ran(code=2, seconds=1.0, out="", err=legend))[0] == (
        ops.UNMEASURED
    )


def test_a_crash_inside_quick_is_broken_and_never_not_measured() -> None:
    """A deliberate `RuntimeError` in `main()`: through `make` the page read NOT MEASURED, and
    invoked directly it read `red` with the traceback as its detail -- both wrong for an instrument
    that measured nothing. `broken` is its own word, and `make` cannot erase it (LAW-QUEUE 41).
    """
    step = next(one for one in ops.plan("2026-12-15", json_mode=False) if one.key == "quick")
    assert ops.BROKEN == "broken"
    ran = ops.Ran(
        code=2,
        seconds=1.0,
        out="quick: exit 2 — broken: RuntimeError: instrument exploded\n",
        err=(
            "Traceback (most recent call last):\n"
            '  File "scripts/quick.py", line 598, in main\n'
            '    raise RuntimeError("instrument exploded")\n'
            "RuntimeError: instrument exploded\n"
            "make: *** [Makefile:785: quick] Error 2\n"
        ),
    )
    status, detail = ops.status_of(step, ran)
    assert status == ops.BROKEN, detail
    assert "RuntimeError: instrument exploded" in detail, detail


def test_a_broken_instrument_halts_the_loop_even_without_a_hard_step(
    monkeypatch: pytest.MonkeyPatch, page_dir: Path
) -> None:
    """`quick` is not a hard step, so a crash in it was "record and continue" -- the night went on
    measuring with an instrument whose page says only that it fell over. A broken ruler halts.
    """
    fake = full(
        ("show HEAD:Makefile", ops.Ran(code=0, seconds=0.01, out="quick:\nselftest:\n")),
        ("make quick", quick_ran(out="quick: exit 2 — broken: RuntimeError: boom\n")),
    )
    monkeypatch.setattr(ops, "run", fake)

    outcome = ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")

    assert outcome.code == ops.EXIT_HARD, outcome.code
    assert not fake.ran("make selftest"), "a broken instrument stops the run before the next step"
    text = (page_dir / "2026-12-14.md").read_text()
    assert "broken" in text, text
    assert "RuntimeError: boom" in text, "the page names what fell over"
