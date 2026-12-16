"""The default page is the brief, and the door back to the map is `--map`, byte for byte.

The rule this file guards: a tool's default output is what a reader would grep for. `make explain`
printed 17 332 B for a no-argument question and a lane that wanted the gate count piped it through
`head`; the default now carries the counts, the four exit codes and the two queries, and `--map`
carries the page it used to print.

The first test is the witness the brief asks for: revert the default to the map and it fails on the
byte count, not on a taste in wording.
"""

from __future__ import annotations

import re
import sys
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from harness.core import proc  # noqa: E402, I001 - the import order test_explain.py uses  # pyrefly: ignore[missing-import]

import explain  # noqa: E402  # pyrefly: ignore[missing-import]

EXPLAIN = REPO / "scripts" / "explain.py"


def run(*args: str) -> str:
    return proc.run([sys.executable, str(EXPLAIN), *args]).stdout


def test_the_default_is_at_most_400_bytes_and_the_map_is_not() -> None:
    """Revert the default to the map and this is the test that says so: 378 B against 17 332."""
    brief = run()
    assert len(brief.encode()) <= 400, brief
    assert len(run("--map").encode()) > 10_000


def test_the_default_carries_the_counts_the_exit_codes_and_a_named_query() -> None:
    """The four things a reader decides with; a brief that drops one is a redirect."""
    brief = run()
    assert re.search(
        r"^# \d+ gates · \d+ make targets · \d+ with an entry · \d+ alias · "
        r"\d+ declared non-gate · \d+ unclassified$",
        brief,
        re.M,
    ), brief
    for code in ("0 explained", "1 log with no signature", "2 unknown id", "3 a gate names no"):
        assert code in brief, brief
    assert "ARGS=--map" in brief, brief
    assert "ARGS=<gate-id>" in brief, brief


def test_map_is_the_page_the_default_used_to_print() -> None:
    """The compatibility contract: same two halves in the same two prints, so `cmp` holds."""
    code, census = explain.render_census()
    assert code == 0, census
    assert run("--map") == f"{explain.render_map()}\n{census}\n"


def test_the_census_exit_code_still_leaves_through_the_brief(monkeypatch) -> None:
    """A brief that swallowed exit 3 would turn "a gate cannot say it" into a green run."""
    failing = (replace(explain.explain_gates.GATES[0], decision=""),)
    monkeypatch.setattr(explain.explain_gates, "GATES", failing)
    monkeypatch.setattr(explain.explain_gates, "RETIRE", ())
    assert explain.main([]) == 3


def test_an_unknown_id_is_still_two_and_the_default_is_still_zero() -> None:
    """The two codes a reader hits first: a gate nobody catalogued, and no question at all."""
    for args, want in (((), 0), (("--map",), 0), (("no-such-gate",), 2)):
        told = proc.run([sys.executable, str(EXPLAIN), *args])
        assert told.code == want, (args, told.stdout[:200], told.stderr[:200])
