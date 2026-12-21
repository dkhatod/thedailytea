"""The §10 rule, tested on the shapes the corpus actually contains.

Each test names the accident it prevents. The fixtures are lifted from real logs — a rule tested on
prose the author invented passes on the corpus and then flags 37 files, or worse, passes everything.
Run: `uv run pytest harness/devx/tests -q` (or `make log-lint ARGS=--verbose` for the check).
"""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import worklog_lint as lint
import worklog_log

GOOD = """# lane — work log

## 10. Tools I did not use, and why

- `make find` — `not_needed`: the brief named both files.
- `make explain` — `not_known`. I did not know it existed.
- `make cost` — `not_needed`: nothing heavy ran.
- `make verdict` — `not_used`: I read the branch diff instead.
- `make lanes` — `blocked (error: No rule to make target 'lanes')`.
"""


def test_a_missing_block_names_the_file_and_the_fix() -> None:
    """Accident: a log with no §10 passes because "nothing to check" reads as green."""
    problems = lint.defects(lint.parse("# lane\n\n## 1. Where I started\n"))
    assert len(problems) == 1
    assert "no §10 block" in problems[0]
    for value in lint.ENUM:
        assert value in problems[0], f"the red must print the allowed set; {value} missing"


@pytest.mark.parametrize(
    "heading",
    [
        "## 10. Tools I did not use, and why (an enum, not a feeling)",
        "## Tools I did not use",
        "## 10. Tools I skipped",
        "## 10. §10 enum",
    ],
)
def test_every_allowed_heading_spelling_counts(heading: str) -> None:
    """Accident: the rule accepts one spelling and 12 real blocks read as absent."""
    text = f"# lane\n\n{heading}\n\n- `make find` — `not_needed`: nothing to look up.\n"
    block = lint.parse(text)
    assert block is not None and block.rows[0].verb == "make find"


@pytest.mark.parametrize(
    "text",
    [
        # claim-prune: a section numbered 10 that is not the tools block.
        "# lane\n\n## 10. What I could not establish\n\n- **not_known** — three briefs.\n",
        # upkeep: the enum named in prose, with no block anywhere.
        "# lane\n\nthem. **§10 enum: `not_known`** (undocumented).\n",
    ],
)
def test_a_mention_is_not_a_block(text: str) -> None:
    """Accident: the checker counts a heading number or a prose mention as the field."""
    assert lint.parse(text) is None


def test_an_invented_value_lists_the_whole_enum() -> None:
    """Accident: `not_usedd` is silently counted as a fourth value and the census drifts."""
    text = GOOD.replace("`not_needed`: the brief", "`not_usedd`: the brief")
    problems = lint.defects(lint.parse(text))
    assert any("is not a value; allowed:" in p for p in problems)
    assert any(all(value in p for value in lint.ENUM) for p in problems)


def test_the_three_invented_values_are_legal_now() -> None:
    """Accident: the enum stays at four and three lanes force a wrong label every night."""
    text = GOOD.replace("`not_needed`: the brief", "`not_present`: no target on base")
    text = text.replace("`not_used`", "`not_run`")
    assert lint.defects(lint.parse(text)) == []


def test_a_class_on_the_second_line_belongs_to_the_verb_above() -> None:
    """Accident: the study's 124 rows become 91 because a wrapped row is read as a stray value."""
    text = """## 10. Tools I did not use

- `make find`
  — `not_known`: four greps before I read HEAD.md.
- `make explain` — `not_needed`.
- `make cost` — `not_needed`.
- `make verdict` — `not_needed`.
- `make lanes` — `not_needed`.
"""
    block = lint.parse(text)
    assert block is not None
    assert (block.rows[0].verb, block.rows[0].value) == ("make find", "not_known")


def test_the_counterfactual_is_not_a_second_row() -> None:
    """Accident: "would have been not_known" inflates the docs number a decision is made on."""
    text = """## 10. Tools I did not use

- `make find` — `not_needed`.
- `make explain` — `not_needed` for `static_delta`; would have been `not_known` for the size
sentence.
- `make cost` — `not_needed`.
- `make verdict` — `not_needed`.
- `make lanes` — `not_needed`.
"""
    block = lint.parse(text)
    assert block is not None
    explain = [row for row in block.rows if row.verb == "make explain"]
    assert len(explain) == 1 and explain[0].value == "not_needed" and explain[0].extra == 1


def test_a_log_names_only_the_tools_it_considered() -> None:
    """The five-verb template made 216 rows nobody needed: one considered tool and why is enough."""
    text = """## 10. Tools I did not use, and why

- `make search` — `not_needed`: the brief named both files.
"""
    assert lint.defects(lint.parse(text)) == []


def test_a_heading_with_no_row_and_no_reason_is_still_red() -> None:
    """The relaxation is not a licence for an empty block: name the tools, or say why none."""
    text = "# lane\n\n## 10. Tools I did not use, and why\n\nNothing to add.\n"
    problems = lint.defects(lint.parse(text))
    assert any("none needed" in p for p in problems), problems


def test_a_none_needed_line_with_its_why_is_green() -> None:
    """One line beats five rows of `not_used`, and the red for a bare one sends the right fix."""
    text = (
        "# lane\n\n## 10. Tools I did not use, and why\n\n"
        "**none needed**: the brief named every file.\n"
    )
    assert lint.defects(lint.parse(text)) == []


def test_none_needed_without_a_why_is_red() -> None:
    """`none needed` alone is the silent block with a coat on: the why is the field."""
    text = "# lane\n\n## 10. Tools I did not use, and why\n\n- **none needed**:\n"
    assert lint.defects(lint.parse(text))


def _args(root: pathlib.Path, *extra: str) -> list[str]:
    """`root` as **both** trees: a fixture is its own checkout, and §71's enforced set is tracked.

    The pinned list is passed by name because `worklog_baseline.txt` now lives beside the module
    (`harness/devx/`) where a reviewer can see it, not inside the corpus it pins.
    """
    return [*extra, "--repo", str(root), "--baseline", str(root / "tools" / "worklog_baseline.txt")]


def _root(tmp: pathlib.Path, logs: dict[str, str], baseline: list[str]) -> pathlib.Path:
    lanes = tmp / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True)
    for name, text in logs.items():
        (lanes / f"{name}.md").write_text(text)
    (tmp / "tools").mkdir()
    (tmp / "tools" / "worklog_baseline.txt").write_text(
        "# frozen\n" + "".join(f"{n}\n" for n in baseline)
    )
    return tmp


def test_a_new_log_is_red_and_the_baselined_one_is_excused(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accident: the rule fails 37 historical logs (so it is deleted) or fails none (so it is
    noise)."""
    root = _root(tmp_path, {"old-lane": "# old\n\n## 1. Started\n", "new-lane": GOOD}, ["old-lane"])
    # Every fixture log predates the LOG rule; the §10 `baseline` argument still controls which of
    # them the §10 rule excuses, so the two histories are set independently here.
    monkeypatch.setattr(lint, "LOG_BASELINE", ("old-lane", "new-lane"))
    assert lint.main(_args(root), root=root) == 0
    out = capsys.readouterr().out
    assert "§10: 1 of 2 have a block · 0 use an unknown value" in out
    assert "enforced: 1 tracked log(s), 0 red" in out

    (root / "evidence" / "worklogs" / "lanes" / "new-lane.md").write_text(
        "# new-lane\n\n## 1. Started\n"
    )
    assert lint.main(_args(root), root=root) == 1
    assert "new-lane.md: no §10 block" in capsys.readouterr().out


def test_a_baseline_naming_a_vanished_log_is_exit_2(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Accident: the skip list outlives the logs it excuses and hides a stale rule."""
    root = _root(tmp_path, {"one": GOOD}, ["one", "deleted-lane"])
    assert lint.main(_args(root), root=root) == 2
    assert "gone (deleted-lane)" in capsys.readouterr().out


def test_no_logs_and_no_baseline_are_both_exit_2(tmp_path: pathlib.Path) -> None:
    """Accident: a green over an empty set — the defect this whole tool exists to prevent."""
    empty = tmp_path / "empty"
    (empty / "evidence" / "worklogs" / "lanes").mkdir(parents=True)
    assert lint.main([], root=empty) == 2
    root = _root(tmp_path / "nobase", {"one": GOOD}, [])
    (root / "tools" / "worklog_baseline.txt").unlink()
    assert lint.main(_args(root), root=root) == 2


# --- §71: the same commit must answer the same in the clone and in a worktree with no corpus ---


def test_a_clean_checkout_with_no_corpus_enforces_the_tracked_logs(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Accident: the instrument needs the private copy, so it is reproducible only in one
    worktree."""
    checkout = tmp_path / "clone"
    lanes = checkout / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True)
    (lanes / "probe.md").write_text(LOGGED + "\n" + GOOD)
    (tmp_path / "pinned.txt").write_text("# frozen\n")
    args = ["--repo", str(checkout), "--baseline", str(tmp_path / "pinned.txt")]
    assert lint.main(args, root=tmp_path / "no-harness-local") == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "corpus: 0 log(s) report-only" in out, "an absent corpus is a state, not exit 2"
    assert "enforced: 1 tracked log(s), 0 red" in out


def test_the_gitignored_corpus_is_reported_and_never_enforced(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accident (§71): a red in a copy nobody can commit is a red nobody can fix - 19 of them."""
    root = _root(tmp_path / "corpus", {"corpus-lane": "# corpus-lane\n\n## 1. Started\n"}, [])
    checkout = tmp_path / "clone"
    lanes = checkout / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True)
    (lanes / "tracked.md").write_text(LOGGED + "\n" + GOOD)
    monkeypatch.setattr(lint, "LOG_BASELINE", ("corpus-lane",))
    args = ["--repo", str(checkout), "--baseline", str(root / "tools" / "worklog_baseline.txt")]
    assert lint.main(args, root=root) == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "corpus: 1 log(s) report-only" in out
    assert "corpus-lane.md: no §10 block" not in out, "the copy's red is counted, not printed"


def test_write_baseline_freezes_every_log_present(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Accident: the historical set is typed by hand and quietly disagrees with the corpus."""
    root = tmp_path
    lanes = root / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True)
    (lanes / "a.md").write_text("# a\n")
    (lanes / "b.md").write_text("# b\n")
    (root / "tools").mkdir()
    assert lint.main(_args(root, "--write-baseline", "--stamp", "2026-12-14"), root=root) == 0
    frozen = (root / "tools" / "worklog_baseline.txt").read_text()
    assert "2026-12-14" in frozen and "· 2 logs" in frozen and "a\nb\n" in frozen


def test_the_summary_is_verb_by_value(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Accident: the beta report's table is hand-copied and drifts from the logs (12 vs 14)."""
    root = _root(tmp_path, {"a": GOOD, "b": GOOD}, [])
    assert lint.main(_args(root, "--summary"), root=root) == 0
    out = capsys.readouterr().out
    assert "make find" in out and "not_known" in out
    assert "10 rows in 2 of 2 logs" in out


# --- The `## LOG` rule (LAW-QUEUE 68): the strict rung reads this block, not a grep over prose ---

START_ROW = '{"t": "2026-12-14T22:40:00-05:00", "stamp": "observed", "why": "lane start"}'
LOGGED = f"""# probe — work log

## LOG

```jsonl
{START_ROW}
{{"t": "2026-12-14T22:41:10-05:00", "stamp": "observed", "cmd": "make explain", "exit": 0}}
```

## 1. Where I started, and why there
"""


def test_a_log_without_the_block_is_red_and_names_the_command() -> None:
    """Accident: the trial's strict rung came out N=0 of 15 and no rule said so."""
    problems = lint.log_defects("# probe — work log\n\n## 1. Where I started\n")
    assert len(problems) == 1
    assert "no `## LOG` block" in problems[0]
    assert "make lane-start" in problems[0], "a red must name the command that fixes it"
    for stamp in worklog_log.LOG_STAMPS:
        assert stamp in problems[0], f"the red must print the allowed stamps; {stamp} missing"


def test_the_block_is_green_when_it_carries_a_clock_reading() -> None:
    """Accident: the rule is reported green by a block it never parsed."""
    assert lint.log_defects(LOGGED) == []


def test_a_remembered_stamp_labelled_observed_is_red() -> None:
    """Accident: `"t": null` sat in 10 of 10 logs wearing an observation's name."""
    text = LOGGED.replace('"t": "2026-12-14T22:41:10-05:00"', '"t": null')
    problems = lint.log_defects(text)
    assert len(problems) == 1
    assert "`observed` with" in problems[0] and "null" in problems[0]


def test_a_derived_stamp_is_a_legal_row() -> None:
    """Accident: the rule rejects HOWTO-report's own `{"t": "~10:55", "stamp": "derived"}` row."""
    text = LOGGED.replace(
        '{"t": "2026-12-14T22:41:10-05:00", "stamp": "observed", "cmd": "make explain", "exit": 0}',
        '{"t": "~22:41", "stamp": "derived", "cmd": "make explain", "exit": 0, '
        '"why": "between two anchors"}',
    )
    assert lint.log_defects(text) == []


def test_a_row_with_no_stamp_is_red() -> None:
    """Accident: a hand-written row passes, and the lane that skipped `lane-start` looks scored."""
    text = LOGGED.replace(', "stamp": "observed", "cmd"', ', "cmd"')
    problems = lint.log_defects(text)
    assert any("names no stamp" in problem for problem in problems)


def test_rows_that_are_not_json_are_red() -> None:
    """Accident: bullets under `## LOG` read as a block and count as zero observations."""
    text = LOGGED.replace(START_ROW, "- made a start")
    problems = lint.log_defects(text)
    assert problems and "not a JSON object" in problems[0]


def test_a_block_with_no_start_row_is_red() -> None:
    """Accident: rows arrive without a start, so the first move has no begin to measure from."""
    text = LOGGED.replace('"why": "lane start"', '"why": "first probe"')
    problems = lint.log_defects(text)
    assert len(problems) == 1 and "no `lane start` row" in problems[0]


def test_an_enforced_log_reds_the_census_and_a_baselined_one_does_not(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accident: the `## LOG` red is excused by the §10 baseline, so it never fires again."""
    root = tmp_path
    lanes = root / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True)
    (lanes / "old.md").write_text(GOOD)
    (root / "tools").mkdir()
    (root / "tools" / "worklog_baseline.txt").write_text("old\n")
    monkeypatch.setattr(lint, "LOG_BASELINE", ("old",))
    assert lint.main(_args(root), root=root) == 0, capsys.readouterr().out
    (lanes / "new.md").write_text(GOOD)
    assert lint.main(_args(root), root=root) == 1
    out = capsys.readouterr().out
    assert "new.md: no `## LOG` block" in out, "the new log's red must name the block it lacks"
    (lanes / "new.md").write_text(GOOD + "\n" + LOGGED)
    assert lint.main(_args(root), root=root) == 0, capsys.readouterr().out


def test_lane_start_writes_the_header_and_the_sidecar_in_one_command(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Accident: the sidecar was opened after the first probe, so `t` was a memory."""
    # `from scripts import evidence`: a bare `evidence` is the repo's `evidence/` data directory
    # (a namespace package) to a static checker - five `missing-attribute` reds, no defect.
    from scripts import evidence

    monkeypatch.setenv("TDTOBS_EVIDENCE", str(tmp_path / "shared-evidence"))
    assert evidence.lane_start("probe", root=tmp_path) == 0
    log = tmp_path / "evidence" / "worklogs" / "lanes" / "probe.md"
    sidecar = tmp_path / "shared-evidence" / "lanes" / "probe" / "progress.jsonl"
    text = log.read_text()
    assert "## LOG" in text, "the whole point of the command is the header"
    rows = lint.log_rows(lint.log_body(text)[0])
    assert rows[0]["why"] == "lane start" and rows[0]["stamp"] == "observed"
    assert rows[0]["t"], "the opening row must carry a clock reading, not null"
    # The command opens the log; it does not fill it. A block that stops at the row `lane-start`
    # wrote records no first move, so `log-lint` reds it until the lane appends one (measured
    # 15 Dec: 4 of 14 recent lanes stopped exactly here and looked logged to a heading count).
    problems = lint.log_defects(text)
    assert problems and all("only its opening row" in problem for problem in problems), problems
    assert sidecar.read_text().count("lane start") == 1
    out = capsys.readouterr().out
    assert str(log) in out and str(sidecar) in out, "both paths must be printed"
    for rung in ("routed", "re-derived", "absent"):
        assert rung in out, f"the trial's rung {rung} must be named where the lane will read it"


def test_lane_start_run_twice_appends_nothing(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accident: a lane that reloads mid-work forges a second start and a second clock."""
    # `from scripts import evidence`: a bare `evidence` is the repo's `evidence/` data directory
    # (a namespace package) to a static checker - five `missing-attribute` reds, no defect.
    from scripts import evidence

    monkeypatch.setenv("TDTOBS_EVIDENCE", str(tmp_path / "shared-evidence"))
    assert evidence.lane_start("probe", root=tmp_path) == 0
    log = tmp_path / "evidence" / "worklogs" / "lanes" / "probe.md"
    sidecar = tmp_path / "shared-evidence" / "lanes" / "probe" / "progress.jsonl"
    first = (len(log.read_text().splitlines()), len(sidecar.read_text().splitlines()))
    assert evidence.lane_start("probe", root=tmp_path) == 0
    assert (len(log.read_text().splitlines()), len(sidecar.read_text().splitlines())) == first


def test_lane_start_repairs_a_hand_written_log_without_rewriting_it(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accident: an old log is refused, so a lane on an old brief has no way to join the rung."""
    # `from scripts import evidence`: a bare `evidence` is the repo's `evidence/` data directory
    # (a namespace package) to a static checker - five `missing-attribute` reds, no defect.
    from scripts import evidence

    monkeypatch.setenv("TDTOBS_EVIDENCE", str(tmp_path / "shared-evidence"))
    lanes = tmp_path / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True)
    mine = "# probe — work log\n\n## 5. What I could not find\nThe one section I did write.\n"
    (lanes / "probe.md").write_text(mine)
    assert evidence.lane_start("probe", root=tmp_path) == 0
    text = (lanes / "probe.md").read_text()
    assert text.startswith("# probe — work log"), "the lane's own words are kept, never rewritten"
    assert "The one section I did write." in text and "## LOG" in text


@pytest.mark.parametrize("name", ["", "../escape", "/abs", ".hidden", "Two Words"])
def test_a_lane_name_that_is_a_path_is_refused(
    name: str, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accident: `LANE=../../x` writes a work log outside the tree it claims to audit."""
    # `from scripts import evidence`: a bare `evidence` is the repo's `evidence/` data directory
    # (a namespace package) to a static checker - five `missing-attribute` reds, no defect.
    from scripts import evidence

    monkeypatch.setenv("TDTOBS_EVIDENCE", str(tmp_path / "shared-evidence"))
    assert evidence.lane_start(name, root=tmp_path) == 2


# --- a header with one row is not a log (the trial's strict rung reads rows) -------------------
# Measured 15 Dec: 9 of 14 recent lanes had the block and **4 of those carried exactly one row** --
# `make lane-start` wrote the header and nothing appended. A block that stops at its opening row
# scores the same as no block (the first move is absent), so the lint has to say so.

OPENING_ONLY = LOGGED.replace(
    '{"t": "2026-12-14T22:41:10-05:00", "stamp": "observed", "cmd": "make explain", "exit": 0}\n',
    "",
)


def test_a_block_with_only_its_opening_row_is_red() -> None:
    """Accident: four lanes a night look logged and the strict rung reads an empty first move."""
    problems = lint.log_defects(OPENING_ONLY)
    assert len(problems) == 1, problems
    assert "only its opening row" in problems[0]
    assert "make lane-start" in problems[0], "a red must name the command that opened the block"


def test_an_opening_only_block_is_counted_and_not_red_when_report_only(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The count is the census; the red is only for a log whose author can fix it (§71).

    A gitignored corpus log is counted, never red: the fix is to commit the log, and a red in a
    copy no reviewer can open is the failure §71 named.
    """
    root = _root(tmp_path, {"quiet": OPENING_ONLY + "\n" + GOOD}, baseline=[])
    checkout = tmp_path / "checkout"
    lanes = checkout / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True)
    (lanes / "old.md").write_text(LOGGED + "\n" + GOOD, encoding="utf-8")
    monkeypatch.setattr(lint, "LOG_BASELINE", ("old",))
    args = ["--repo", str(checkout), "--baseline", str(root / "tools" / "worklog_baseline.txt")]

    assert lint.main(args, root=root) == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "1 of 2 blocks carry only the opening row" in out, out
    assert "quiet.md: ## LOG" not in out, "an untracked log is counted, never red"

    (lanes / "quiet.md").write_text(OPENING_ONLY + "\n" + GOOD, encoding="utf-8")
    assert lint.main(args, root=root) == 1
    out = capsys.readouterr().out
    assert "quiet.md: ## LOG (line 3) carries only its opening row" in out, out


def test_a_single_row_that_is_a_command_is_not_called_the_opening_row() -> None:
    """The rule is "the block opens with the opening row", not `rows == 1`.

    A block whose one row is a command is missing its opening row -- a different defect with a
    different fix -- and the census counted it as "carries only the opening row", which named the
    one thing that block did not have. Measured on the 15 Dec census: the single instance was a
    one-row block, and `rows == 1` could not tell the two apart.
    """
    command_only = LOGGED.replace(f"{START_ROW}\n", "")
    problems = lint.log_defects(command_only)
    assert any("no `lane start` row" in one for one in problems), problems
    assert not any("only its opening row" in one for one in problems), problems


def test_the_census_names_the_file_it_counts_as_red(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`1 red` with no file is a number a reviewer cannot act on; every neighbouring line names one.

    The one red on the 15 Dec census was a log with no block at all, and the summary line said
    only "1 red" -- so the census named no file where every other line did.
    """
    broken = LOGGED.replace(
        '{"t": "2026-12-14T22:41:10-05:00", "stamp": "observed", "cmd": "make explain", "exit": 0}',
        '{"t": "2026-12-14T22:41:10-05:00", "cmd": "make explain", "exit": 0}',
    )
    root = _root(tmp_path, {"old": broken + "\n" + GOOD}, baseline=[])
    monkeypatch.setattr(lint, "LOG_BASELINE", ("old",))
    checkout = tmp_path / "checkout"
    lanes = checkout / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True)
    (lanes / "quiet.md").write_text(broken + "\n" + GOOD, encoding="utf-8")
    args = ["--repo", str(checkout), "--baseline", str(root / "tools" / "worklog_baseline.txt")]

    assert lint.main(args, root=root) == 1, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "enforced: 1 tracked log(s), 1 red (quiet.md)" in out, out
