"""The claim block's own falsifiers (`scripts/claim_kit.py`, wired through `scripts/lanes.py`).

The property: **a lane must not have to remember the discovery commands.** Two of two reinstated
lanes never ran `make find`/`make who` before designing, so `make lanes CLAIM=<paths>` — the one
command every lane types before its first edit — prints the four answers a lane would otherwise
grep for, per claimed path: who imports it, which tests reach it, the check that would red on it,
and the nearest existing thing by concept.

Every claim here is one of two kinds:

- **the render, with the four sources injected** — so the rule under test is the join and the
  shape, not the tree. What a stranger reads must never guess: a measured zero prints the
  population it was measured over, and an answer nobody measured prints `NOT MEASURED (<reason>)`.
  An omitted line would read as "nothing there", which is the same defect as a vacuous gate.
- **the real tree, twice** — that the four answers exist at all on this checkout, and that a claim
  of five paths pays each index exactly once. The counters are the unit-stable measure; the clock
  moves 2x with the machine.

`scripts/tests/test_lanes.py` owns the ledger's own behaviour; the rules below are about what the
claim *command prints* and *records*, which is why they live here.
"""

from __future__ import annotations

import dataclasses
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO))

import claim_kit  # noqa: E402  # pyrefly: ignore[missing-import]
import lanes  # noqa: E402  # pyrefly: ignore[missing-import]
import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: Five real files, so the one-pass test measures the shape the brief budgets for.
PATHS = [
    "backend/app/curated/contracts/facts.py",
    "backend/app/curated/flow/blocks.py",
    "scripts/lanes.py",
    "scripts/verdict_answer.py",
    "frontend/src/lib/curated/review/NotesBox.svelte",
]
LABELS = tuple(field.name for field in dataclasses.fields(claim_kit.Providers))
CODE = (
    "scripts/a.py",
    "scripts/b.py",
    "scripts/c.py",
    "scripts/d.py",
    "scripts/e.py",
    "scripts/f.py",
)


def answers(
    who: Callable[[list[str]], dict] | None = None,
    tests: Callable[[list[str]], dict] | None = None,
    gate: Callable[[list[str]], dict] | None = None,
    near: Callable[[list[str]], dict] | None = None,
) -> claim_kit.Providers:
    """The four sources as fakes, so a test states one rule and pays no index."""

    def found(paths: list[str]) -> dict[str, claim_kit.Answer]:
        return {path: claim_kit.Answer("thing(s)", ("a.py",), 10) for path in paths}

    return claim_kit.Providers(*(one or found for one in (who, tests, gate, near)))


def lines_for(block: list[str], path: str) -> list[str]:
    """The block's lines for one path: its header and the answers indented under it."""
    start = block.index(f"discover  {path}")
    stop = next(
        (number for number in range(start + 1, len(block)) if not block[number].startswith("  ")),
        len(block),
    )
    return block[start:stop]


# --- 1. the join: four answers, per path ------------------------------------


def test_every_claimed_path_prints_one_header_and_four_labelled_answers():
    block = claim_kit.block(PATHS[:2], providers=answers())

    assert len(block) == 2 * 5, f"one header + four answers per path, got {block}"
    for path in PATHS[:2]:
        under = lines_for(block, path)
        assert [line.split()[0] for line in under[1:]] == list(LABELS), (
            "the four answers, in the order a lane asks them"
        )


def test_each_answer_carries_the_thing_it_found_and_where_it_looked():
    def who(paths: list[str]) -> dict[str, claim_kit.Answer]:
        return {path: claim_kit.Answer("importer(s)", ("a.py", "b.py"), 2189) for path in paths}

    block = claim_kit.block(["x.py"], providers=answers(who=who))

    assert "2 importer(s) of 2189 — a.py, b.py" in "\n".join(block)


# --- 2. the empty state: never "nothing there" ------------------------------


def test_a_measured_zero_prints_its_population_and_is_never_omitted():
    def nobody(paths: list[str]) -> dict[str, claim_kit.Answer]:
        return {
            path: claim_kit.Answer("importer(s)", (), 2189, "text(s) surveyed") for path in paths
        }

    block = claim_kit.block(["x.py"], providers=answers(who=nobody))
    under = lines_for(block, "x.py")

    assert len(under) == 5, "an absent answer is a line with a zero, not a missing line"
    assert "0 importer(s) of 2189 text(s) surveyed" in "\n".join(under)


def test_an_unmeasured_answer_says_not_measured_with_its_reason():
    def broken(paths: list[str]) -> dict[str, claim_kit.Answer]:
        raise RuntimeError("the visibility lake is unreadable")

    block = claim_kit.block(["x.py"], providers=answers(who=broken))

    assert "NOT MEASURED (RuntimeError: the visibility lake is unreadable)" in "\n".join(block)


def test_a_provider_that_skips_a_path_is_reported_not_silently_blank():
    """The vacuous case: a source returns `{}` for a path it was given. Blank would read green."""
    block = claim_kit.block(["x.py"], providers=answers(who=lambda paths: {}))
    under = lines_for(block, "x.py")

    assert len(under) == 5
    assert "NOT MEASURED" in under[1], f"a skipped answer must name itself: {under[1]}"


# --- 3. the real tree: the four answers exist, and each index is read once ---


def test_the_four_answers_exist_on_this_checkout():
    """A claim must print measured answers, not four `NOT MEASURED` lines, on the real tree."""
    block = claim_kit.block(PATHS)

    assert len(block) == 5 * 5
    measured = [line for line in block if line.startswith("  ") and "NOT MEASURED" not in line]
    assert measured, f"every answer came back unmeasured:\n{chr(10).join(block)}"


def test_a_five_path_claim_reads_each_index_once(monkeypatch: pytest.MonkeyPatch):
    """The budget is a count, not a clock: survey, the concept index and the test walk, once."""
    calls = {"survey": 0, "index": 0, "owners": 0}

    def counted(name: str, one: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            calls[name] += 1
            return one(*args, **kwargs)

        return wrapper

    monkeypatch.setattr(claim_kit.concepts, "survey", counted("survey", claim_kit.concepts.survey))
    monkeypatch.setattr(
        claim_kit.concepts, "cached_index", counted("index", claim_kit.concepts.cached_index)
    )
    monkeypatch.setattr(
        claim_kit.verify_tally, "owners_of", counted("owners", claim_kit.verify_tally.owners_of)
    )

    claim_kit.block(PATHS)

    assert calls == {"survey": 1, "index": 1, "owners": 1}, (
        "a second read is a 5-path claim paying twice: one pass per index"
    )


def test_the_tools_own_test_is_not_counted_as_reaching_every_path_it_names():
    """A measuring instrument that counted itself would report every path it names as tested.

    `scripts/tests/test_claim_kit.py` names five real files on purpose. Left in the census it
    made `NotesBox.svelte` claim a test that only mentions it — a false green in the answer the
    kit exists to make honest (`who.py` excludes its own test for the same reason).
    """
    block = claim_kit.block(PATHS)

    for path in PATHS:
        assert claim_kit.SELF_TEST not in "\n".join(lines_for(block, path)[1:]), path


def test_a_tree_the_indexes_were_not_built_for_is_unmeasured_never_zero(tmp_path: Path):
    """`lanes` is told about a scratch checkout in the ledger's own tests; its block must say so."""
    block = claim_kit.block(["scripts/x.py"], root=tmp_path)

    assert "discover  scripts/x.py" in block
    assert all("NOT MEASURED" in line for line in lines_for(block, "scripts/x.py")[1:])


# --- 4. the concept index the block reads is served, not rebuilt ------------


def test_every_concept_that_counts_consumers_can_name_them():
    """The kit's `near` answer costs 0.04 s only because the index comes from its cache.

    `cached_index()` refuses to serve a row whose consumer count it cannot expand and re-reads the
    whole tree instead. Three SQL fragments named a count and no files, so every `make find` — and
    every claim block — paid 0.75 s for a rebuild (measured 14 Dec, 2430 rows). The fix is one
    function in `concepts.sql_concepts`; this is the law it left behind.
    """
    unexpandable = [
        one for one in claim_kit.concepts.index() if one.consumers and not one.consumer_files
    ]

    assert unexpandable == [], [
        f"{one.path}::{one.name} counts {one.consumers}" for one in unexpandable
    ]


def test_the_concept_index_is_served_from_the_cache(monkeypatch: pytest.MonkeyPatch):
    """A cache rebuilt on every read is a 0.75 s tax on every claim."""
    claim_kit.concepts.cached_index()  # write the cache for this tree, as a first claim does

    def rebuilt():
        raise RuntimeError("the index was rebuilt instead of read")

    monkeypatch.setattr(claim_kit.concepts, "index", rebuilt)

    assert claim_kit.concepts.cached_index(), "the rows came from the cache, not a rebuild"


# --- 5. the claim command ---------------------------------------------------


def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git checkout wired in as `lanes_ledger.ROOT`, so a claim writes a real ledger."""
    root = tmp_path / "repo"
    for path in (*CODE, "docs/one.md", "docs/two.md"):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("", encoding="utf-8")
    for command in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "init")):
        done = proc.run(
            ("git", "-c", "user.email=t@t", "-c", "user.name=t", *command),
            cwd=root,
        )
        assert done.code == 0, done.stderr
    monkeypatch.setattr(ledger, "ROOT", root)
    monkeypatch.delenv("TDT_LANES_DIR", raising=False)
    return root


def test_a_claim_prints_the_block_for_the_paths_this_command_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo(tmp_path, monkeypatch)

    assert lanes.main(["--claim", "scripts/a.py scripts/b.py", "--lane", "lane-a"]) == 0
    out = capsys.readouterr().out

    assert "claimed 2 path(s) as lane-a" in out
    assert "discover  scripts/a.py" in out and "discover  scripts/b.py" in out
    assert "NOT MEASURED" in out, "a scratch checkout's indexes are the real tree's: say so"


def test_a_claim_still_succeeds_when_the_answers_cannot_be_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The ledger must not depend on an index: a written claim is a promise already kept."""
    repo(tmp_path, monkeypatch)

    def explode(*_args, **_kwargs):
        raise RuntimeError("index missing")

    monkeypatch.setattr(claim_kit, "block", explode)

    assert lanes.main(["--claim", "scripts/a.py", "--lane", "lane-a"]) == 0
    assert "NOT MEASURED (claim_kit could not run: RuntimeError: index missing)" in (
        capsys.readouterr().out
    )


# --- 6. documentation does not consume a code slot ---------------------------


def test_docs_are_recorded_without_consuming_one_of_the_five_code_slots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lane that must ship its doc in the same commit paid three claims for one change.

    A `.md` cannot collide destructively — it is a review artefact, and two lanes editing one
    page is a merge, not a lost file — so it is recorded with the rest and takes no slot.
    """
    root = repo(tmp_path, monkeypatch)
    wider = " ".join(CODE[:5]) + " docs/one.md docs/two.md"

    assert lanes.main(["--claim", wider, "--lane", "d"]) == 0
    capsys.readouterr()

    record = (root / ".git" / "tea-lanes" / "d.json").read_text()
    assert "docs/one.md" in record and "docs/two.md" in record, "docs are recorded like any path"


def test_a_sixth_code_path_is_still_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    assert lanes.main(["--claim", " ".join(CODE), "--lane", "d"]) == 2
    err = capsys.readouterr().err

    assert "5 paths of code" in err, f"the refusal names the budget and what a doc is: {err}"
    assert not (root / ".git" / "tea-lanes" / "d.json").exists(), "nothing written"


def test_re_claiming_a_path_this_lane_already_holds_takes_no_new_slot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The first five-path claim of a lane is a widening of nothing; a repeat must not read as six.

    Measured 14 Dec: re-claiming the five paths a lane already held counted the request instead of
    the new paths and exited 2, so the very claim this block rides on could not be repeated.
    """
    repo(tmp_path, monkeypatch)

    assert lanes.main(["--claim", " ".join(CODE[:5]), "--lane", "d"]) == 0
    assert lanes.main(["--claim", " ".join(CODE[:5]), "--lane", "d"]) == 0
    assert "widened to 5 path(s) as d" in capsys.readouterr().out


def test_widening_with_a_sixth_code_path_is_refused_although_docs_are_free(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    assert lanes.main(["--claim", " ".join(CODE[:5]) + " docs/one.md", "--lane", "d"]) == 0
    assert lanes.main(["--claim", CODE[5], "--lane", "d"]) == 2
    assert "5 paths of code" in capsys.readouterr().err
    assert "docs/one.md" in (root / ".git" / "tea-lanes" / "d.json").read_text()
