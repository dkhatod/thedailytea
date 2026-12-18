"""The verbs a claim names next (`scripts/claim_kit.py`, wired through `scripts/lanes.py`).

The property: **naming at the moment of need.** The record in
`docs/harness/ADOPTION.md` is that the claim kit is run by **4 of 4** lanes and
named none of the verbs the lane then needed: `make find` 4 `not_known`, `make explain` 3,
`make cost` 4. Presence was never the problem — a landed tool gets used. So the one command every
lane types before its first edit now ends with **up to three verbs chosen by what the lane
claimed**, one line each, with the question the verb answers.

Every claim here is one of three kinds:

- **the table, with a synthetic Makefile** — so the rule under test is the mapping and the three
  line ceiling, not this checkout's targets;
- **the real tree once** — no hint may name a target the Makefile does not declare. A hint that
  points at a missing target is worse than no hint (`STANDARD-CHANGELOG.md` 23: a "not present"
  list needs a test against the source of truth);
- **through `make lanes --claim`** — that the lines arrive after the four answers, and that a
  claim already written still succeeds when the hints cannot be computed.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(SCRIPTS / "tests"))

import claim_kit  # noqa: E402  # pyrefly: ignore[missing-import]
from lanes_harness import (  # noqa: E402  # pyrefly: ignore[missing-import]
    git_on_path,
    ledger_dir,
    repo,
    run,
    write_claim,
)

#: The five targets this base declares and the hints may print. `fact` is deliberately absent:
#: it is on an unlanded branch, so its line must be dropped here and appear the day it lands.
TODAY = "fact:\n\t@true\nsearch:\n\t@true\nexplain:\n\t@true\nverdict:\n\t@true\ncost:\n\t@true\n"
#: A Makefile with one of the five, for the guard: what is not declared is not named.
ONLY_SEARCH = ".PHONY: search\nsearch:\n\t@true\n"


def target_of(line: str) -> str:
    """The make target a hint line names: `  next    make <target> <usage> — …`."""
    assert line.startswith("  next    make "), line
    return line.split()[2]


def hints(paths: list[str], makefile: str = TODAY) -> list[str]:
    """The hint lines for a claim, against a Makefile given as text."""
    return claim_kit.next_lines(paths, available=claim_kit.targets(makefile))


# --- 1. the three classes, exactly -------------------------------------------


def test_a_doc_claim_gets_the_two_verbs_a_page_needs() -> None:
    """The page you are about to write: does it exist, and does what you cite still hold?"""
    assert hints(["docs/one.md"]) == [
        "  next    make fact ID=<id> — doc: does the path or number you cite still hold?",
        "  next    make search TERM=<term> — doc: has this page already been written?",
    ]


def test_a_scripts_claim_gets_the_gate_and_the_row() -> None:
    assert hints(["scripts/a.py"]) == [
        "  next    make explain ARGS=<gate> — harness: what does the gate that owns this prove?",
        "  next    make fact ID=<id> — harness: what was ruled about this file, and still holds?",
    ]


def test_a_product_claim_gets_the_merge_gate_and_the_cpu_price() -> None:
    assert hints(["backend/app/x.py"]) == [
        "  next    make verdict ARGS='--base <ref>' — product: is anything red that is not yours?",
        "  next    make cost CMD=<command> — product: will the suite you run kill the machine?",
    ]


def test_a_plugin_is_product_code_too() -> None:
    """`plugins/` is the fourth place code lives; the row is data, so it is one prefix."""
    assert hints(["plugins/p.py"]) == hints(["backend/app/x.py"])


# --- 2. never more than three lines -----------------------------------------


def test_a_claim_across_every_class_never_prints_more_than_three_lines() -> None:
    """A wall of verbs is the failure mode this change was measured against."""
    five = [
        "backend/app/x.py",
        "frontend/src/x.svelte",
        "scripts/a.py",
        "docs/one.md",
        "docs/two.md",
    ]
    printed = hints(five)

    assert len(printed) == 3
    # The table is the priority order, so the order does not move with the shape of one claim.
    assert [target_of(line) for line in printed] == ["verdict", "cost", "explain"]


def test_the_order_is_the_tables_not_the_number_of_paths_in_each_class() -> None:
    """Three scripts and one page print the same order as one script and three pages.

    A ranking by how many paths fall in each class would move the lines under a lane that
    widened its claim, and a hint whose order a lane cannot predict is one it stops reading.
    """
    printed = hints(["docs/one.md", "scripts/a.py", "scripts/b.py", "scripts/c.py"])

    assert [target_of(line) for line in printed] == ["explain", "fact", "search"]


# --- 3. silence is legal -----------------------------------------------------


def test_a_path_matching_no_class_prints_no_hint() -> None:
    """`alembic.ini` is not a page, a script or product code: an empty answer, not a guess."""
    assert hints(["alembic.ini", "compose.yaml", "uv.lock", "harness-local/x.json"]) == []


def test_a_readme_claim_prints_no_hint() -> None:
    """A README is the map the verbs would send the lane to read; naming them adds nothing."""
    assert hints(["sub/README.md", "deep/README.md"]) == []


def test_nothing_claimed_prints_nothing() -> None:
    assert hints([]) == []


# --- 4. the guard: only what this base declares ------------------------------


def test_a_target_the_makefile_does_not_declare_is_not_named() -> None:
    """The line is dropped, not the row: `search` still prints, `fact` does not."""
    assert hints(["docs/one.md"], ONLY_SEARCH) == [
        "  next    make search TERM=<term> — doc: has this page already been written?",
    ]


def test_removing_a_target_from_the_makefile_silences_that_hint() -> None:
    """The falsifier: take `search:` out of a copy and the line goes with it, leaving nothing."""
    assert hints(["docs/one.md"], ONLY_SEARCH)
    assert hints(["docs/one.md"], ".PHONY:\n") == []


def test_a_missing_makefile_is_no_hint_rather_than_a_crash(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "one.md").write_text("", encoding="utf-8")

    assert claim_kit.next_hints(["docs/one.md"], root=tmp_path) == []


def test_a_hint_never_names_a_target_this_makefile_does_not_have() -> None:
    """Changelog 23: a "not present" claim needs a test against the source of truth."""
    real = claim_kit.targets((REPO / "Makefile").read_text(encoding="utf-8"))
    printed = claim_kit.next_hints(
        ["docs/harness/HEAD.md", "scripts/claim_kit.py", "backend/app/main.py"], root=REPO
    )

    assert printed, "this tree declares search, explain, verdict and cost"
    named = {target_of(line) for line in printed}
    assert named <= real, f"hints name targets the Makefile does not declare: {named - real}"


def test_every_verb_in_the_table_is_a_target_or_a_declared_unlanded_one() -> None:
    """A typo in the table (`make verdcit`) must red here, by name, before it ships."""
    real = claim_kit.targets((REPO / "Makefile").read_text(encoding="utf-8"))
    declared = {verb.target for row in claim_kit.VERBS for verb in row.verbs}

    unknown = declared - real - set(claim_kit.UNLANDED)
    assert not unknown, f"the table names targets this repo has never had: {sorted(unknown)}"


def test_the_unlanded_list_only_holds_targets_this_tree_lacks() -> None:
    real = claim_kit.targets((REPO / "Makefile").read_text(encoding="utf-8"))
    present = {target for target in claim_kit.UNLANDED if target in real}

    assert not present, (
        f"declared unlanded but the Makefile has it: {sorted(present)} — drop the row"
    )


# --- 4b. `UNLANDED` is a declaration the guard reads ------------------------


def test_a_declared_unlanded_verb_is_dropped_even_when_this_tree_declares_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The defect, as a test: `UNLANDED` was declared at line 370 and **never read**.

    `TODAY` is the worktree's Makefile and carries `fact`; the base does not, so the line must
    not print. A lane that adds the target itself — or a worktree that inherits it from a branch
    — would otherwise be handed a verb its readers cannot run (§38: prove it against the base).
    """
    monkeypatch.setattr(claim_kit, "UNLANDED", {"fact": "unlanded until the base carries it"})
    printed = claim_kit.next_lines(
        ["scripts/a.py"], available=claim_kit.targets(TODAY), base=claim_kit.targets(ONLY_SEARCH)
    )

    assert [target_of(line) for line in printed] == ["explain"], printed


def test_a_declared_unlanded_verb_the_base_carries_prints_and_the_row_is_stale(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other direction: the base has it, so the line appears and the **row** is the defect.

    A row that outlives its truth hides a verb every lane can run, so it has to red in its own
    test (`test_the_unlanded_list_only_holds_targets_this_tree_lacks`) instead of keeping the
    line suppressed for another month. `search` is really declared here, which is the point.
    """
    real = claim_kit.targets((REPO / "Makefile").read_text(encoding="utf-8"))
    monkeypatch.setattr(claim_kit, "UNLANDED", {"search": "a row older than its truth"})

    printed = claim_kit.next_lines(["docs/one.md"], available=real, base=real)

    assert [target_of(line) for line in printed] == ["fact", "search"], printed


def test_the_base_is_the_ref_make_was_told_not_a_second_parameter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`make lanes BASE=<ref>` is the parameter: make exports a command-line variable into the
    recipe.

    And an unreadable ref is **no targets**, which keeps every declared-unlanded verb dropped —
    a conservative silence, never a hint nothing backs (§47: a missing tool is not a crash).
    """
    monkeypatch.setenv(claim_kit.BASE_ENV, "HEAD")
    assert "search" in claim_kit.base_makefile(REPO), "HEAD declares the verbs this tree prints"

    monkeypatch.setenv(claim_kit.BASE_ENV, "no-such-ref-for-this-test")
    assert claim_kit.base_makefile(REPO) == frozenset()


def test_a_nonzero_git_with_a_parseable_makefile_is_still_no_targets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The `shown.ok` gate is the only thing between a warning on stdout and a printed verb.

    `git show` writes its complaint to stderr with empty stdout, so the bad-ref case above is
    also what `targets("")` returns -- it cannot see the gate (review raw-runner §6). A child
    that exits 3 *with* a parseable Makefile can: with the gate removed this returns
    `{"builds"}` and `next_lines` prints a verb the base never declared.
    """
    git_on_path(tmp_path, monkeypatch, "printf 'builds:\\n\\t@true\\n'; exit 3")

    assert claim_kit.base_makefile(REPO) == frozenset()


def test_a_git_that_will_not_execute_is_no_targets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§47: an unexecutable `git` is `PermissionError`, and a contract is not an errno."""
    git_on_path(tmp_path, monkeypatch, "echo never", mode=0o644)

    assert claim_kit.base_makefile(REPO) == frozenset()


# --- 4c. an absent path gets a refusal, not a hint --------------------------


def test_an_absent_path_is_refused_instead_of_hinted() -> None:
    """`scripts/nope.py` classes as `harness` by its extension. The tree says it is not there."""
    assert claim_kit.next_hints(["scripts/nope.py"], root=REPO) == [
        "no hint: scripts/nope.py is not in this tree"
    ]


def test_a_refusal_costs_the_absent_path_and_not_the_claim() -> None:
    """One absent path does not silence the ones that exist, and does not spend a verb slot.

    The refusal leads: a note that arrives after the payload reads as an afterthought, and the
    whole point of §48's refusal is that it is not missed.
    """
    printed = claim_kit.next_hints(
        ["docs/harness/HEAD.md", "scripts/claim_kit.py", "scripts/nope.py"], root=REPO
    )

    assert printed[0] == "no hint: scripts/nope.py is not in this tree", printed
    named = [target_of(line) for line in printed if line.startswith("  next    ")]
    assert named == ["explain", "fact", "search"], printed


def test_the_dry_run_refuses_an_absent_path_and_names_no_verb(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The CLI half of the defect: `--dry-run scripts/nope.py` printed `make explain` + `make fact`.

    Exit 0, because claiming the file you are about to write is the normal case: the refusal is
    about the hint, not about the claim (§48 — a refusal, not a silence and not a crash).
    """
    code = claim_kit.next_main(
        ["--dry-run", "--makefile", str(REPO / "Makefile"), "scripts/nope.py"]
    )

    assert code == 0
    assert capsys.readouterr().out.strip() == "no hint: scripts/nope.py is not in this tree"


# --- 5. on the command every lane runs --------------------------------------


def test_a_claim_prints_the_verbs_after_the_four_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    (root / "docs").mkdir()
    (root / "docs" / "one.md").write_text("", encoding="utf-8")
    (root / "Makefile").write_text(TODAY, encoding="utf-8")

    code, out, _ = run(capsys, "--claim", "scripts/x.py docs/one.md", "--lane", "verbs")

    assert code == 0
    printed = [line for line in out.splitlines() if line.startswith("  next    ")]
    assert len(printed) == 3, out
    assert "make explain ARGS=<gate>" in printed[0], "scripts is the claim's own class, it leads"
    assert out.index("discover  ") < out.index("  next    "), "answers first, then what to run"


def test_the_hint_comes_from_the_claimed_checkout_not_this_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A scratch tree declares `search` only, so a doc claim there prints one line, not two."""
    root = repo(tmp_path, monkeypatch)
    (root / "docs").mkdir()
    (root / "docs" / "one.md").write_text("", encoding="utf-8")
    (root / "Makefile").write_text(ONLY_SEARCH, encoding="utf-8")

    code, out, _ = run(capsys, "--claim", "docs/one.md", "--lane", "doc")

    assert code == 0
    assert [line for line in out.splitlines() if line.startswith("  next    ")] == [
        "  next    make search TERM=<term> — doc: has this page already been written?"
    ]


def test_a_written_claim_survives_a_hints_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The ledger row is the promise; a hint that cannot be computed must not take it back."""
    repo(tmp_path, monkeypatch)

    def explode(*_args, **_kwargs):
        raise RuntimeError("no table")

    monkeypatch.setattr(claim_kit, "next_hints", explode)

    code, out, _ = run(capsys, "--claim", "scripts/x.py", "--lane", "verbs")

    assert code == 0
    assert "discover  scripts/x.py" in out
    assert (
        "next    NOT MEASURED (claim_kit.next_hints could not run: RuntimeError: no table)" in out
    )


# --- the routed set is stored, then checked against what the lane actually ran ---------------

#: A lane's own `## LOG` block: the opening row `make lane-start` writes, then one command it ran.
#: `docs/harness/WORKLOG.md` says the block is where a lane records its moves, so it is the only
#: evidence a routed verb was used -- the branch, the receipts and the claim all say what was
#: offered, never what the lane typed.
LOG_PYTEST = (
    "# fit — work log\n\n## LOG\n\n```jsonl\n"
    '{"t": "2026-12-14T22:40:00-05:00", "stamp": "observed", "why": "lane start"}\n'
    '{"t": "2026-12-14T22:41:10-05:00", "stamp": "observed", '
    '"cmd": "pytest scripts/tests -q", "exit": 0}\n'
    "```\n"
)


def logged(root: Path, lane: str, text: str) -> None:
    """The lane's tracked work log, where the scoreboard reads the first command."""
    lanes = root / "evidence" / "worklogs" / "lanes"
    lanes.mkdir(parents=True, exist_ok=True)
    (lanes / f"{lane}.md").write_text(text, encoding="utf-8")


def test_a_claim_records_the_verbs_it_routed_the_lane_to(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The routing is the trial's whole intervention and nothing stored it: an unmeasured effect.

    `make lanes CLAIM=` prints up to three verbs and then the claim row forgot them, so no later
    reader -- not the scoreboard, not the trial -- could say whether the lane used what it was
    routed to. The record is the one owner: it is written once, in the ledger, per lane.
    """
    root = repo(tmp_path, monkeypatch)
    (root / "Makefile").write_text(TODAY, encoding="utf-8")

    code, out, _ = run(capsys, "--claim", "scripts/x.py", "--lane", "fit")

    assert code == 0, out
    record = json.loads((ledger_dir(root) / "fit.json").read_text(encoding="utf-8"))
    assert record["routed"] == ["make explain", "make fact"], record


def test_a_widened_claim_records_the_route_for_everything_it_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A second claim widens the promise, so the stored route must cover the widened set."""
    root = repo(tmp_path, monkeypatch)
    (root / "Makefile").write_text(TODAY, encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "one.md").write_text("", encoding="utf-8")

    run(capsys, "--claim", "scripts/x.py", "--lane", "fit")
    run(capsys, "--claim", "docs/one.md", "--lane", "fit")

    record = json.loads((ledger_dir(root) / "fit.json").read_text(encoding="utf-8"))
    assert record["routed"][:2] == ["make explain", "make fact"], record
    assert "make search" in record["routed"], record


def test_the_listing_scores_the_route_against_the_lanes_own_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`routed: make quick · first repo-fact command: pytest · match: no` -- the missing row.

    Without it the owner's question ("did the lane use the toolbelt when it needed to?") has an
    answer only as an attestation. The command comes from the lane's `## LOG`, so it is what the
    lane wrote down it ran, not what the branch or the receipts would predict.
    """
    root = repo(tmp_path, monkeypatch)
    path = write_claim(root, "fit", ("scripts/x.py",))
    record = json.loads(path.read_text(encoding="utf-8"))
    record["routed"] = ["make quick"]
    path.write_text(json.dumps(record), encoding="utf-8")
    logged(root, "fit", LOG_PYTEST)

    code, out, _ = run(capsys)

    assert code == 0
    scored = "routed: make quick · first repo-fact command: pytest scripts/tests -q · match: no"
    assert scored in out


def test_a_lane_that_ran_what_it_was_routed_to_says_yes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The other arm: the same block, a command that is the routed verb -- so the row can differ.

    A verb with no guard (`quick` in this fixture's Makefile) can never be corroborated, and the row
    says which witness spoke rather than a bare `yes` a reader has to trust.
    """
    root = repo(tmp_path, monkeypatch)
    path = write_claim(root, "fit", ("scripts/x.py",))
    record = json.loads(path.read_text(encoding="utf-8"))
    record["routed"] = ["make quick"]
    path.write_text(json.dumps(record), encoding="utf-8")
    logged(root, "fit", LOG_PYTEST.replace("pytest scripts/tests -q", "make quick ARGS=--base x"))

    code, out, _ = run(capsys)

    assert code == 0
    scored = "match: log only — not corroborated"
    assert f"first repo-fact command: make quick ARGS=--base x · {scored}" in out, out


def test_a_lane_with_no_log_row_is_unknown_never_a_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Absence is UNKNOWN (§81/§194): a log that records no command cannot count as `no match`.

    A rate computed from silence is the one number the trial must never quote, so the row has a
    third value and the claim that predates routing has the same honest answer.
    """
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "silent", ("scripts/x.py",))  # a record from before `routed` was written
    write_claim(root, "quiet", ("scripts/x.py",))
    record = json.loads((ledger_dir(root) / "quiet.json").read_text(encoding="utf-8"))
    record["routed"] = ["make quick"]
    (ledger_dir(root) / "quiet.json").write_text(json.dumps(record), encoding="utf-8")

    code, out, _ = run(capsys)

    assert code == 0
    rows = [line.strip() for line in out.splitlines() if line.startswith("  routed:")]
    assert "routed: unknown · first repo-fact command: unknown · match: unknown" in rows, out
    assert "routed: make quick · first repo-fact command: unknown · match: unknown" in rows, out


# --- the second witness: the guard's row, not the lane's prose ------------------------------
#: A Makefile where `quick` is a guarded verb, so its receipts can exist at all.
GUARDED = (
    "KIT_GUARD = MEMGUARD_KIT=$@ sh scripts/memguard.sh 512 20\n"
    "quick:\n\t@$(KIT_GUARD) uv run python scripts/quick.py\n"
    "search:\n\t@uv run python scripts/repo_search.py\n"
)


def routed(root: Path, lane: str = "fit", verbs: list[str] | None = None) -> None:
    """A claim whose stored route is `verbs`, as `make lanes CLAIM=` would have written it."""
    path = write_claim(root, lane, ("scripts/x.py",))
    record = json.loads(path.read_text(encoding="utf-8"))
    record["routed"] = verbs or ["make quick"]
    path.write_text(json.dumps(record), encoding="utf-8")


def receipt_lake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rows: list[dict]) -> None:
    """A lake this reader may read: `VISIBILITY_HOME` under tmp, never the shared one."""
    runs = tmp_path / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "receipts.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))


def now(minutes: float = 0.0) -> str:
    return (dt.datetime.now(dt.UTC) + dt.timedelta(minutes=minutes)).isoformat(timespec="seconds")


def test_a_routed_verb_with_no_receipt_is_log_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The lane says it ran it; the recorder has no row: one witness, and the row says so."""
    root = repo(tmp_path, monkeypatch)
    (root / "Makefile").write_text(GUARDED, encoding="utf-8")
    receipt_lake(tmp_path, monkeypatch, [])
    routed(root)
    logged(root, "fit", LOG_PYTEST.replace("pytest scripts/tests -q", "make quick ARGS=x"))

    code, out, _ = run(capsys)

    assert code == 0
    assert "first repo-fact command: make quick ARGS=x · match: log only" in out, out


def test_a_receipt_for_the_routed_verb_is_the_second_witness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two independent witnesses: the lane's log and the guard's row, same verb, same branch."""
    root = repo(tmp_path, monkeypatch)
    (root / "Makefile").write_text(GUARDED, encoding="utf-8")
    receipt_lake(
        tmp_path,
        monkeypatch,
        [
            {
                "ts": now(1),
                "kit": "quick",
                "branch": "lane/example",
                "cmd": "uv run python scripts/quick.py",
                "exit": 0,
            }
        ],
    )
    routed(root)
    logged(root, "fit", LOG_PYTEST.replace("pytest scripts/tests -q", "make quick ARGS=x"))

    code, out, _ = run(capsys)

    assert code == 0
    assert "first repo-fact command: make quick ARGS=x · match: log+receipt" in out, out


def test_a_label_only_receipt_is_one_witness_and_never_two(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The review's forgery: `MEMGUARD_KIT=quick … true` has the branch and a later clock, ran
    nothing.

    The scoreboard filtered on the row's `kit` alone, so one environment variable bought the second
    witness -- the state the branch's own review called *two independent witnesses*. It now asks
    `kit_corroborated`, the one module that owns the boolean, so a label scores `log only` and only
    a `cmd` that invokes the recipe's script scores `log+receipt`. Both arms on the same claim.
    """
    root = repo(tmp_path, monkeypatch)
    (root / "Makefile").write_text(GUARDED, encoding="utf-8")
    receipt_lake(
        tmp_path,
        monkeypatch,
        [{"ts": now(1), "kit": "quick", "branch": "lane/example", "cmd": "true", "exit": 0}],
    )
    routed(root)
    logged(root, "fit", LOG_PYTEST.replace("pytest scripts/tests -q", "make quick ARGS=x"))

    code, out, _ = run(capsys)

    assert code == 0
    assert "first repo-fact command: make quick ARGS=x · match: log only" in out, out
    assert "log+receipt" not in out, out


def test_an_inserted_log_row_buys_one_witness_and_never_two(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The review's flip: one `derived` row with a later clock turned `no` into `yes`.

    The same edit now buys `log only`, and `log only` is not `log+receipt`: the row the lane typed
    cannot make the recorder's row exist. Both arms are asserted on the same claim, because the
    defect was that the two arms printed differently for the same evidence.
    """
    root = repo(tmp_path, monkeypatch)
    (root / "Makefile").write_text(GUARDED, encoding="utf-8")
    receipt_lake(
        tmp_path,
        monkeypatch,
        [
            {
                "ts": now(1),
                "kit": "lanes",
                "branch": "lane/other",
                "cmd": "uv run python scripts/lanes.py",
                "exit": 0,
            }
        ],
    )
    routed(root)
    honest = LOG_PYTEST.replace("pytest scripts/tests -q", "grep -n x")
    logged(root, "fit", honest)
    _, before, _ = run(capsys)

    clock, later = '"2026-12-14T22:41:10-05:00"', '"2026-12-14T23:59:00-05:00"'
    observed = '{"t": ' + clock + ', "stamp": "observed", "cmd": "grep -n x", "exit": 0}'
    injected = '{"t": ' + later + ', "stamp": "derived"'
    forged = honest.replace(observed, injected + ', "cmd": "make quick ARGS=x", "exit": 0}')
    logged(root, "fit", forged)
    _, after, _ = run(capsys)

    assert "match: no" in before, before
    one_witness = "first repo-fact command: make quick ARGS=x · match: log only\n"
    assert one_witness in after, after
    assert "log+receipt" not in after, after


def test_a_verb_with_no_guard_can_never_be_corroborated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`search` has no `KIT_GUARD`, so no receipt that corroborates it can ever arrive.

    A receipt that names it anyway is a label over a command that ran `true`, so the row must not
    be promoted to `log+receipt` -- it says the witness cannot exist, which is a different fact.
    """
    root = repo(tmp_path, monkeypatch)
    (root / "Makefile").write_text(GUARDED, encoding="utf-8")
    receipt_lake(
        tmp_path,
        monkeypatch,
        [{"ts": now(1), "kit": "search", "branch": "lane/example", "cmd": "true", "exit": 0}],
    )
    routed(root, verbs=["make search"])
    logged(root, "fit", LOG_PYTEST.replace("pytest scripts/tests -q", "make search TERM=x"))

    code, out, _ = run(capsys)

    assert code == 0
    scored = "match: log only — not corroborated"
    assert f"first repo-fact command: make search TERM=x · {scored}" in out, out
