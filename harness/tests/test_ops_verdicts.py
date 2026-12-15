"""Every step's verdict comes from its own line, and a step that prints none is `broken`.

The ops loop used to understand **one** line: `quick: exit N — …`. Every other step fell through to
`tail(4)[:300]` plus the exit code, and `make` turns every failed recipe into 2 -- so a step whose
page said `exit 1` (a finding) read `NOT MEASURED` (a refusal), and the one page that decides the
night, `selftest`'s, lost its verdict line to a 300-character cut of a 343-character tail.

Two proofs per rule, and both here: the **page** (captured whole, `selftestfix.py`) and the
**process** (a real `make` over a real module that dies at import, so the crash is measured, not
described).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import ops  # noqa: E402  # pyrefly: ignore[missing-import]
import ops_types  # noqa: E402  # pyrefly: ignore[missing-import]

from harness.tests import selftestfix  # noqa: E402  # the captured pages, not a paste
from harness.tests.test_ops import full  # noqa: E402


@pytest.fixture
def page_dir(tmp_path: Path) -> Path:
    """A directory the loop writes its page into, so no assertion reads the tree's own page."""
    return tmp_path / "ops"


def step(key: str) -> ops.Step:
    """The plan's own `Step`, so the legend and `unmeasured_codes` under test are the real ones."""
    return next(one for one in ops.plan("2026-12-15", json_mode=False) if one.key == key)


# --- 1. the page's own line, wherever it is printed --------------------------------------------
def test_the_real_selftest_page_names_its_verdict_and_the_tail_cut_cannot() -> None:
    """`status_of` classified by `tail(4)[:300]`; `selftest` prints its verdict *last*, 343
    characters into a 4-row tail, so the reader cut the line off the end and never saw it.

    Measured on the captured page: the verdict is the last line and it is **not** in the slice the
    old reader used. Before this, `page_verdict` understood `quick: exit` and nothing else, so it
    returned `None` for a page that names its state in words.
    """
    verdict, cut = selftestfix.tail_cut_drops_the_verdict()

    assert verdict == "selftest: exit 0 — all green", verdict
    assert verdict not in cut, "the fixture stopped being a tail-cut case; re-capture it"
    assert ops_types.page_verdict(step("selftest"), selftestfix.GREEN) == (ops.OK, verdict)


def test_a_real_red_selftest_page_is_red_with_its_count_whatever_make_exits() -> None:
    """The page says `exit 1`; `make` says 2 for *any* failed recipe (LAW-QUEUE 57).

    So the only witness to a red ruler is the line the ruler printed, and reading the process code
    instead made this page `NOT MEASURED` -- a refusal, which the loop records and continues past,
    on the one step that is `hard` and stops the night.
    """
    ran = ops.Ran(
        code=2,  # measured: `make selftest` exits 2 on a page whose last line says `exit 1`
        seconds=2.8,
        out=selftestfix.RED,
        err="make: *** [Makefile:805: selftest] Error 1\n",
    )
    status, detail = ops.status_of(step("selftest"), ran)

    assert status == ops.RED, detail
    assert detail == "selftest: exit 1 — 1 red(s)", detail
    assert "1 red(s)" in detail


# --- 2. the table: one row per step, the line its own producer prints ---------------------------
#
# Each line is quoted from the producer, not invented: the file and line are in the comment, and
# the shapes differ -- a legend after the dash means "read my code", a word means "read me".
STEP_LINES = [
    # `scripts/reap.py` prints `reap: nothing to reap (…)`; the recipe adds the code
    # (`Makefile:954`), so a candidate it could not end is a finding, not a refusal.
    (
        "reap",
        "reap: exit 1 — 0 nothing to reap · 1 candidates listed, nothing killed · 2 usage",
        ops.RED,
    ),
    (
        "reap",
        "reap: exit 0 — 0 nothing to reap · 1 candidates listed, nothing killed · 2 usage",
        ops.OK,
    ),
    # `scripts/quick.py:677`: the one line the old reader understood.
    ("quick", "quick: exit 1 — red, 2 red(s), 22.3 s of 60 s", ops.RED),
    ("quick", "quick: exit 0 — green, 0 red(s), 1.0 s of 60 s", ops.OK),
    ("quick", "quick: exit 2 — unmeasurable, 0 red(s), 9.7 s of 60 s", ops.UNMEASURED),
    # `scripts/reds.py:408`: it refuses a dirty tree, on stderr, before it measures anything.
    (
        "reds",
        "reds: exit 2 — this tree has uncommitted work, so its reds are a lane's, not the "
        "branch's: commit or stash first",
        ops.UNMEASURED,
    ),
    # `Makefile:566` REDS_LEGEND, after `scripts/reds.py` answered.
    (
        "reds",
        "reds: exit 1 — 0 nothing open and every acceptance valid; 1 an untracked, open, expired "
        "or regressed red; 2 it could not vouch for itself (dirty tree, no report)",
        ops.RED,
    ),
    # `Makefile:552` SCORECARD_LEGEND: under --check, 1 is drift -- a finding with no page line of
    # its own, so the code on the legend is the only witness -- and it read as a refusal.
    (
        "scorecard",
        "scorecard: exit 1 — 0 every fact measured; 2 a fact this page could not measure; under "
        "--check: 1 drift, 2 uncommitted tree",
        ops.RED,
    ),
    # `harness/scorecard/__init__.py:318`: a fact it could not measure.
    (
        "scorecard",
        "scorecard: exit 2 — 5 fact(s) NOT MEASURED (0 every fact measured; 2 a fact)",
        ops.UNMEASURED,
    ),
    # `Makefile:534` REPORT_LEGEND, the same shape one target over.
    (
        "report",
        "report: exit 1 — 0 every fact measured; 1 --check found drift; 2 a fact this page could "
        "not measure",
        ops.RED,
    ),
    # `scripts/report.py:499`: the page's own words, which start with a count and are read by code.
    (
        "report",
        "report: exit 2 — 3 fact(s) NOT MEASURED (0 every fact measured)",
        ops.UNMEASURED,
    ),
    # `scripts/life.py:624`: the one step whose refusal names its state and prints no code.
    (
        "life",
        "life: NOT MEASURED (no events at /events.jsonl: nothing has claimed, run or landed)",
        ops.UNMEASURED,
    ),
    # `harness/bin/claims.py:529`, :532, :566.
    ("claims", "claims: exit 0 — register sound", ops.OK),
    ("claims", "claims: exit 1 — 2 defect(s) in 40 prediction(s), 12 outcome row(s)", ops.RED),
    ("claims", "claims: exit 2 — no register at evidence/claims.jsonl", ops.UNMEASURED),
]


@pytest.mark.parametrize(("key", "line", "state"), STEP_LINES)
def test_each_step_is_classified_by_the_line_its_own_producer_prints(
    key: str, line: str, state: str
) -> None:
    """Parametrised over the real shapes: one row per (step, line) pair, so a step that grows a new
    return line fails here instead of silently falling back to `make`'s 2.

    `make` exits 2 for every failed recipe, so every case below runs with `code=2` -- the hardest
    input: whatever the answer is, the process code did not carry it.
    """
    ran = ops.Ran(code=2, seconds=1.0, out=line + "\n", err="make: *** [Makefile:1: x] Error 1\n")
    got, detail = ops.status_of(step(key), ran)

    assert got == state, f"{detail} (want {state})"
    assert detail == line, "the detail is the page's own line, verbatim"


def test_a_step_ignores_another_steps_line() -> None:
    """A page may carry several `NAME: exit` lines (the recipe echoes after the child). Keyed by the
    step's own name, so `reds` cannot be classified by a `quick` line that a wrapper or a child's
    own output happened to leave behind."""
    ran = ops.Ran(
        code=2,
        seconds=1.0,
        out="quick: exit 1 — red, 3 red(s), 4.0 s of 60 s\n",
        err="",
    )
    status, detail = ops.status_of(step("reds"), ran)

    assert status == ops.UNMEASURED, detail  # 2, its own legend's "could not vouch"
    assert detail != "quick: exit 1 — red, 3 red(s), 4.0 s of 60 s"


# --- 3. a step that dies before printing anything is `broken`, and `broken` halts ---------------
#
# The crash is produced, not described: a real module that raises at import (and one that imports a
# sibling that is not there), run through a real `make` that erases the child's code to 2 exactly
# as this repo's recipes do. The first version of this test would pass on a `Ran` built by hand --
# and would then prove nothing about the thing that actually failed to print.

CRASH_BODIES = {
    "a module-level raise before anything can be printed": "raise RuntimeError('boom at import')",
    "an imported sibling that is gone": "import sibling_that_no_branch_has",
}


@pytest.mark.parametrize("body", CRASH_BODIES.values(), ids=CRASH_BODIES.keys())
@pytest.mark.parametrize("echo", [True, False], ids=["recipe-echoes-its-code", "recipe-is-silent"])
def test_a_step_that_dies_before_printing_is_broken(
    tmp_path: Path, body: str, echo: bool
) -> None:
    """0 bytes on stdout is the whole point: the page cannot read its own failure.

    Both recipe shapes matter. `selftest`'s recipe is silent, so the only evidence is a traceback.
    `reds`/`scorecard`/`report`/`claims`/`reap` echo `NAME: exit $$rc — <legend>` *after* the child
    dies, and `$$rc` is then 1 -- which a reader that trusts the code calls `red`, a finding. The
    traceback outranks the code on the same line, because nothing was measured.
    """
    if shutil.which("make") is None:
        pytest.skip("no make on PATH")
    (tmp_path / "probe.py").write_text(body + "\n")
    recipe = f"\t@{sys.executable} probe.py"
    if echo:
        recipe += (
            '; rc=$$?; echo "selftest: exit $$rc — 0 all answered · 1 a finding · 2 could not'
            ' vouch" >&2; exit $$rc'
        )
    (tmp_path / "Makefile").write_text(f"selftest:\n{recipe}\n")

    ran = ops.run(["make", "selftest"], cwd=tmp_path, timeout=60)

    assert ran.out.strip() == "", f"the crash printed a page after all: {ran.out!r}"
    assert ran.code == 2, "make's own 2 for any failed recipe -- the code that carries nothing"
    status, detail = ops.status_of(step("selftest"), ran)
    assert status == ops.BROKEN, detail
    assert "no verdict line" in detail, detail
    wants = "RuntimeError: boom at import" if "raise" in body else "ModuleNotFoundError"
    assert wants in detail, detail


def test_a_broken_step_halts_the_loop_before_the_next_one(
    monkeypatch: pytest.MonkeyPatch, page_dir: object
) -> None:
    """`selftest` is the loop's hard step, so its crash stopped the night *by accident* -- it
    happened to be `hard`. `reds` is not, and a crashed `reds` used to be recorded and continued:
    four more steps measured by a ledger that never opened. LAW-QUEUE 41.

    Gives the loop a crashed `reds` (a real crash shape: nothing on stdout, a traceback on stderr,
    make's 2) and asserts that nothing after it ran.
    """
    crashed = ops.Ran(
        code=2,
        seconds=0.6,
        out="",
        err=(
            "Traceback (most recent call last):\n"
            '  File "scripts/reds.py", line 12, in <module>\n'
            "    raise RuntimeError('boom at import')\n"
            "RuntimeError: boom at import\n"
            "reds: exit 1 — 0 nothing open and every acceptance valid; 1 an untracked red\n"
            "make: *** [Makefile:569: reds] Error 1\n"
        ),
    )
    fake = full(("make reds", crashed))
    monkeypatch.setattr(ops, "run", fake)

    outcome = ops.loop(dry_run=False, page_dir=page_dir, today="2026-12-14")

    assert outcome.code == ops.EXIT_HARD, outcome.code
    assert not fake.ran("make scorecard"), "a broken ledger must not be read as a refusal"
    assert not fake.ran("make report")
    assert not fake.ran("make claims")
    reds = next(m for m in outcome.measures if m.key == "reds")
    assert reds.status == ops.BROKEN, reds.status
    assert "RuntimeError: boom at import" in reds.detail, reds.detail
