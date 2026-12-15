"""The registry that makes the hole countable: every row reads a source, or says why it cannot.

`scripts/denominator.py` is only worth its lines if each of these holds on a tree where the store is
absent, empty, or a lie. The seven rows are not the hard part; these are:

| rule | the accident it prevents |
| ---- | ------------------------ |
| absent store | a crash, or a `0/0 (0.0 %)` where nothing was tried |
| an empty store | `nothing eligible` printed as a confident zero |
| a row with no callable | a name counted as an instrument because it is in a list |
| a contradiction | an instrument counting more items than the population holds, looking fine |
| the real tree | a registry that is green because every row is UNKNOWN on any tree |
| the law fixture | a parse that counts headings instead of statuses |
| the claims fixture | a row that hard-codes 3/8 instead of reading the register |
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import scripts.denominator as registry  # noqa: E402

#: `make` on PATH, resolved once: a bare name is a partial executable path to a linter.
MAKE = shutil.which("make") or "make"


def test_every_row_on_an_empty_tree_is_unknown_with_a_reason_never_a_fraction(
    tmp_path: Path,
) -> None:
    """The store is absent on `tmp_path`: seven rows and seven reasons, and no invented zero."""
    for instrument in registry.INSTRUMENTS:
        assert instrument.read is not None, instrument.name
        reading = instrument.read(tmp_path)
        assert reading.measured is None and reading.eligible is None, instrument.name
        assert reading.reason, instrument.name


def test_an_empty_store_is_nothing_eligible_and_not_zero_percent(tmp_path: Path) -> None:
    """`claims.jsonl` that exists and holds no prediction: the defect ADR 0195 exists to kill."""
    (tmp_path / "claims.jsonl").write_text("", encoding="utf-8")
    reading = registry._claims(tmp_path)
    assert (reading.measured, reading.eligible) == (0, 0)
    lines, _code = registry.render(registry.INSTRUMENTS, tmp_path)
    claims_line = next(line for line in lines if line.startswith("claims"))
    assert "0/0 — UNKNOWN (nothing eligible)" in claims_line
    assert "0.0 %" not in "".join(lines)


def test_the_claims_row_reads_the_register_rather_than_a_constant(tmp_path: Path) -> None:
    """Two predictions, none judged: 0/2. Five with five judged: 5/5. A constant can do neither."""

    def register(count: int, judged: int) -> Path:
        rows = []
        for index in range(count):
            rows.append(
                {
                    "id": f"c{index}",
                    "lane": "lane-a",
                    "claim": "x",
                    "predicted": {"effect": "x", "confidence": 0.8},
                    "falsifier": "y",
                    "owner": "lane-a",
                    "implements": [],
                    "written": "2026-12-14T10:00Z",
                    "expires": "2099-12-21",
                }
            )
        for index in range(judged):
            rows.append(
                {
                    "outcome_of": f"c{index}",
                    "verdict": "held",
                    "evidence": "e",
                    "judged": "2026-12-14T12:00Z",
                }
            )
        path = tmp_path / f"claims-{count}-{judged}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return path

    register(2, 0).replace(tmp_path / "claims.jsonl")
    assert registry._claims(tmp_path) == registry.Reading(0, 2)
    register(5, 5).replace(tmp_path / "claims.jsonl")
    assert registry._claims(tmp_path) == registry.Reading(5, 5)


def test_the_law_row_counts_enforceable_rules_from_the_page(tmp_path: Path) -> None:
    """A rule is enforceable when its status line is `LANDED @ <sha>`, not when a heading exists."""
    page = tmp_path / "docs" / "harness" / "LAW-QUEUE.md"
    page.parent.mkdir(parents=True)
    page.write_text(
        "# Rules\n\n"
        "## 1 · one\n**LANDED @ abc123**\n\nbody\n\n"
        "## 2 · two\n**PROSE**\n\nbody\n\n"
        "## 3 · three\n**UNMERGED @ lane/x**\n\nbody\n\n"
        "## 4 · four\n**PROSE**\n\nbody\n",
        encoding="utf-8",
    )
    assert registry._law(tmp_path) == registry.Reading(1, 4)
    lines, code = registry.render((registry.INSTRUMENTS[3],), tmp_path)
    assert lines[1].endswith("1/4 — UNKNOWN (below 0.80)"), lines[1]
    assert code == 0


def test_a_name_with_no_callable_is_unregistered_and_red() -> None:
    """The ratchet: a row the count gained without a way to compute its numbers is exit 1."""
    lines, code = registry.render((registry.Instrument("newgate", "rate", None),), ROOT)
    assert code == 1
    assert lines[0] == "denominator: 1 instrument(s) · 0 DENOMINATED · 0 UNKNOWN · 1 UNREGISTERED"
    assert "UNREGISTERED" in lines[1]


def test_a_contradiction_is_red_and_not_counted_as_denominated() -> None:
    """An instrument that over-counts must not look fine: 16/15 is exit 1, not a 106 % rate."""
    over = registry.Instrument("over", "counted", lambda _root: registry.Reading(16, 15))
    lines, code = registry.render((over,), ROOT)
    assert code == 1
    assert lines[1].endswith("16/15 — CONTRADICTION"), lines[1]
    assert "0 DENOMINATED" in lines[0]


def test_the_real_tree_prints_a_denominator_or_a_reason_for_every_row() -> None:
    """On the tree this test runs in: seven rows, every one with a fraction or an UNKNOWN+reason."""
    lines, code = registry.render(registry.INSTRUMENTS, ROOT)
    assert code == 0, lines
    assert lines[0].startswith("denominator: 7 instrument(s) · ")
    assert len(lines) == 8
    assert "0 UNREGISTERED" in lines[0]
    for line in lines[1:]:
        assert "/" in line, line
        assert "UNKNOWN (" in line or "%)" in line, line
    counted = sum(int(part.split()[0]) for part in lines[0].split("·")[1:])
    assert counted == 7, lines[0]


def test_the_gate_prints_the_header_and_the_rows_through_make() -> None:
    """One command, and it is `make denominator`: a registry nothing invokes nobody reads."""
    done = subprocess.run(  # noqa: S603 - fixed argv, no shell; make is on PATH
        [MAKE, "-s", "denominator"], cwd=ROOT, capture_output=True, text=True, timeout=300
    )
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.startswith("denominator: 7 instrument(s) · "), done.stdout[:400]
    assert "UNREGISTERED" in done.stdout


def test_an_unknown_name_is_refused_rather_than_a_quiet_empty_page() -> None:
    """`--only` with a name nothing registers is exit 2: a filter that prints nothing is green for
    the wrong reason, and `make selftest` needs this refusal to prove the instrument can refuse."""
    done = subprocess.run(
        [sys.executable, "scripts/denominator.py", "--only", "no-such-instrument"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert done.returncode == 2, done.stdout + done.stderr
    assert "no instrument named 'no-such-instrument'" in done.stderr
    assert "claims, reviews, receipts, law, trial, quick, lake" in done.stderr


def test_only_prints_the_one_row_asked_for() -> None:
    done = subprocess.run(
        [sys.executable, "scripts/denominator.py", "--only", "claims"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("denominator: 1 instrument(s) · "), done.stdout
