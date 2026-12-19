"""Coverage debt is a reason, not a sentence -- and the reason names the test a lane added.

Two defects, one function, and a lane had to write each of them down:

* `unproved()` returned the **message** the engine prints, so the engine's own test had to assert
  the wording to pass -- *"prose here is a debt -- reasons are data"*. The repo's contract is
  `{kind, code, params}` (AGENTS.md, non-negotiable).
* the message named the file's **first** unproved test rather than the **new** one, so a lane that
  added a guard read a name it did not write and could not recognise.

So the finding carries its facts -- `path`, `guard`, `count`, `pin`, under `kind` and `code` -- and
`sentence()` is the one place the words live. The pinned cases stay honest in both directions: over
the pin names the guard past it, under the pin says `lower the pin`.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import sabotage_discovery as discovery  # noqa: E402  # pyrefly: ignore[missing-import]

GUARDS = "guards/test_guard.py"


def found(*names: str) -> list[str]:
    """Discovery's own shape: `path::test_name`, in the file's order."""
    return [f"{GUARDS}::{name}" for name in names]


def test_a_guard_added_past_the_pin_is_named_as_the_new_one() -> None:
    """The file's debt is `test_a` and `test_b` (pin 2); the lane appended `test_new_guard`."""
    findings = discovery.unproved(
        found("test_covered", "test_a", "test_b", "test_new_guard"),
        {f"{GUARDS}::test_covered"},
        {GUARDS: 2},
    )

    assert findings == [
        discovery.Unproved(
            path=GUARDS,
            guard="test_new_guard",
            count=1,
            pin=2,
            code="unproved_beyond_pin",
        )
    ], findings
    assert findings[0].kind == "sabotage.coverage"
    line = findings[0].sentence()
    assert "test_new_guard" in line and "test_a" not in line, line
    assert "pin of 2" in line, line


def test_an_inserted_guard_reports_a_neighbour_and_the_count_still_reds() -> None:
    """The limit of "new", stated where a reader meets it.

    Guards arrive in the file's own order and the pin is a prefix of that order, so the guard past
    the pin is the newest one *appended*. A lane that inserts above the pin gets its neighbour's
    name -- a count cannot name anything -- but the surplus count is exact, so the file still reds
    and the reader is one `git diff` from the right name.
    """
    findings = discovery.unproved(
        found("test_inserted", "test_a", "test_b", "test_c"),
        set(),
        {GUARDS: 2},
    )

    assert [(one.guard, one.count, one.pin) for one in findings] == [("test_b", 2, 2)], findings
    assert "test_inserted" not in findings[0].sentence(), findings[0].sentence()
    assert "and 1 other" in findings[0].sentence(), findings[0].sentence()


def test_a_file_below_its_pin_reds_to_lower_the_pin_by_name() -> None:
    """A deletion pays debt down: the pin is now a lie in the other direction, and it says so."""
    findings = discovery.unproved(found("test_old"), set(), {GUARDS: 3})

    assert findings == [
        discovery.Unproved(path=GUARDS, guard=None, count=-2, pin=3, code="pin_above_debt")
    ], findings
    line = findings[0].sentence()
    assert line.startswith(f"{GUARDS}: 1 unproved test(s) against a pin of 3"), line
    assert line.endswith("lower the pin"), line


def test_a_file_inside_its_pin_is_not_named() -> None:
    """The pin is the debt's size: at or below it there is nothing for a reader to pay."""
    assert discovery.unproved(found("test_old"), set(), {GUARDS: 1}) == []
