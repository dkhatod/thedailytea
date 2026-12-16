"""The ratchet on the mirror count, and the five controls that prove the rule can exclude.

Two things are pinned here, and they are the two ways this tool can be wrong:

  * a queue that may grow -- growth means a signal that used to rescue a test stopped rescuing it,
    or the rule quietly loosened;
  * a rule that cannot exclude -- a value rule that queues everything is a delete-everything
    button, so five tests that are valuable by the rule are named and asserted absent from it.

Both read the COMMITTED queue (`harness/report/test-taxonomy-queue.json`) and never the cache: a
fresh clone has no `.cache/tdt-visibility/`, and a gate that needs a kill map would be green
exactly where nobody had measured anything. The measurement travels as a file; only regenerating
it needs the probe.

The reds are proved twice: over the committed file (the real numbers, today) and over a synthetic
document (so the assertions themselves are shown failing on the same input they must catch).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import test_taxonomy  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]
import test_value  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]


def committed() -> dict[str, Any]:
    if not test_taxonomy.QUEUE_FILE.is_file():
        pytest.skip(f"no committed queue at {test_taxonomy.QUEUE_FILE}")
    return json.loads(test_taxonomy.QUEUE_FILE.read_text(encoding="utf-8"))


def queued_roots(document: dict[str, Any]) -> dict[str, int]:
    found: dict[str, int] = {}
    for one in document.get("entries", []):
        found[one["root"]] = found.get(one["root"], 0) + 1
    return found


# --- the count that may only shrink -------------------------------------------------------------


def test_the_mirror_count_holds_at_its_pin() -> None:
    """Growth reds, and a shrink below the pin reds too -- that is the descent, not a pass.

    Both directions in one assertion because they are one fact: the pin is the measurement, and a
    number that differs from it in either direction is an unrecorded change.
    """
    document = committed()
    problems = test_taxonomy.check(document, test_taxonomy.PINNED)
    assert not problems, "; ".join(problems)


def test_no_pinned_root_is_zero() -> None:
    """A root whose every entry healed keeps no pin: a zero is not debt, it is a finished job."""
    zeroes = [root for root, (count, _why) in test_taxonomy.PINNED.items() if count == 0]
    assert not zeroes, (
        f"{zeroes} pinned at 0 -- delete the entry instead. A pin of 0 is a place to put growth"
    )


def test_every_pin_names_its_reason() -> None:
    """A number without a reason is a number nobody can lower honestly."""
    silent = [root for root, (_count, why) in test_taxonomy.PINNED.items() if not why.strip()]
    assert not silent, f"{silent} pin a count without saying why it is that count"


def test_the_count_cannot_drift_from_the_list() -> None:
    """The number an owner rules on is read by humans; the list is what a lane edits."""
    document = committed()
    assert document["count"] == len(document["entries"]), (
        "the committed count disagrees with the entries it counts -- one of the two was edited by"
        " hand; regenerate with `make test-taxonomy ARGS=--queue`"
    )


# --- the reds, proved on a synthetic document ---------------------------------------------------


def test_the_ratchet_reds_when_a_root_grows() -> None:
    found, pinned = {"backend/tests": 4}, {"backend/tests": (3, "why")}
    problems = test_taxonomy.ratchet(found, pinned)
    assert problems and "more than the last measurement" in problems[0]


def test_the_ratchet_reds_when_a_pinned_entry_heals() -> None:
    found, pinned = {"harness/tests": 0}, {"harness/tests": (3, "why")}
    problems = test_taxonomy.ratchet(found, pinned)
    assert problems and "every entry healed" in problems[0], (
        "a root that healed must say 'delete the entry', not pass silently"
    )


def test_the_ratchet_passes_at_the_pin() -> None:
    assert not test_taxonomy.ratchet({"backend/tests": 3}, {"backend/tests": (3, "why")})


def test_an_unpinned_root_reds() -> None:
    problems = test_taxonomy.ratchet({"docs/tests": 2}, {})
    assert problems and "docs/tests" in problems[0]


# --- every queued row is a mirror, checked from the file an owner edits --------------------------


def test_every_queued_row_is_a_mirror() -> None:
    """"A kill map reached it" and "all four signals measured-absent" must hold for every row.

    This is the check that a hand-edit cannot survive: adding a nodeid to the committed queue is
    the cheapest way to make a real test look like debt, so the file's own evidence is re-read
    against the rule rather than trusted.
    """
    document = committed()
    problems: list[str] = []
    for one in document.get("entries", []):
        if one["kind"] != "behaviour":
            problems.append(f"{one['nodeid']}: {one['kind']} is not a queuing class")
        if one["klass"] not in {"unproven", "redundant"}:
            problems.append(
                f"{one['nodeid']}: klass {one['klass']} -- no kill map reached this file, so 'no"
                " unique kill' is unknown, not zero"
            )
        absent = one.get("signals_absent") or {}
        if set(absent) != {"unique-kill", "defect-catch", "refusal-code", "fired-pin"}:
            problems.append(f"{one['nodeid']}: the four signals are not all recorded")
        elif any(absent.values()):
            problems.append(f"{one['nodeid']}: a signal is non-zero, so this is not a mirror")
    assert not problems, "; ".join(problems)


def test_the_queue_records_what_it_was_measured_against() -> None:
    """The denominator is the difference between a measurement and a coincidence.

    Without it, "no unique kill" in this file reads as a fact about the suite. It is a fact about
    the sampled mutants named beside it.
    """
    document = committed()
    denominator = document.get("denominator") or {}
    assert denominator.get("mutants_judged", 0) > 0, (
        "the queue records no mutants judged: 'no unique kill' would be an absent signal printed"
        " as a zero -- the exact lie this tool exists to prevent"
    )
    assert denominator.get("modules", 0) > 0


# --- the five controls: a valuable test is never in the queue ----------------------------------


def test_the_five_controls_are_valuable_and_not_queued() -> None:
    """The rule must be able to exclude, or it is not a rule.

    One exemplar per class the rule has to say no to. Each carries the conjunct it fails, so the
    exclusion is checkable in one sentence rather than trusted.
    """
    document = committed()
    controls = document.get("controls") or []
    assert len(controls) == 5, (
        f"{len(controls)} control(s), not 5 -- the five classes the rule must exclude each need a"
        f" named exemplar: {[one['kind'] for one in controls]}"
    )
    queued = {one["nodeid"] for one in document["entries"]}
    kinds = {one["kind"] for one in controls}
    assert kinds == set(test_taxonomy.CONTROL_KINDS), f"controls cover {kinds}"
    for one in controls:
        assert one["nodeid"] not in queued, (
            f"the control {one['nodeid']} ({one['kind']}) is IN the queue -- the rule let through"
            f" a test valuable by its own evidence: {one['excluded_by']}"
        )
        assert one["points"] > 0
        assert one["excluded_by"]


def test_the_five_controls_are_still_collected() -> None:
    """A control on a test that was deleted proves nothing about the rule that still runs."""
    document = committed()
    for one in document.get("controls") or []:
        path = ROOT / one["nodeid"].split("::", 1)[0]
        assert path.is_file(), f"control {one['nodeid']} points at a file that no longer exists"


# --- the two invariants the rule rests on -------------------------------------------------------


def test_points_and_the_rule_do_not_diverge() -> None:
    """`points` and the four conjuncts must name the same thing, or the queue measures neither."""
    mirror = test_value.Row(
        nodeid="backend/tests/test_x.py::test_y", area="a", klass="unproven", reason="r"
    )
    assert mirror.points == 0
    assert test_taxonomy.rule_holds(mirror) == ""
    valuable = test_value.Row(
        nodeid="backend/tests/test_x.py::test_z",
        area="a",
        klass="load-bearing",
        reason="unique-kill",
        unique=1,
    )
    assert valuable.points > 0
    assert test_taxonomy.rule_holds(valuable) == ""


def test_a_test_named_like_a_refusal_but_asserting_no_code_is_behaviour() -> None:
    """The brief's own trap: classify by signal, never by name.

    A test called `test_the_endpoint_refuses_a_missing_user` that asserts no refusal code is a
    behaviour test. If this ever returns `refuses`, something started reading names.
    """
    row = test_value.Row(
        nodeid="backend/tests/test_users.py::test_the_endpoint_refuses_a_missing_user",
        area="backend/tests:users",
        klass="unproven",
        reason="no-signal-in-a-measured-module",
    )
    kind, why = test_taxonomy.kind_of(row.nodeid, row, {})
    assert kind == "behaviour", f"{kind} came from the name, not a signal ({why})"


def test_an_unmeasured_file_is_never_queued() -> None:
    """Blindness is not evidence. The `klass` conjunct is what makes the zero a measurement."""
    row = test_value.Row(
        nodeid="backend/tests/test_x.py::test_y",
        area="a",
        klass="unmeasured",
        reason="no kill-map covers backend/tests/test_x.py",
    )
    kind, _why = test_taxonomy.kind_of(row.nodeid, row, {})
    assert kind == "behaviour"
    assert not test_taxonomy.is_mirror(row, kind), (
        "an unmeasured test satisfies points==0 and would queue every test in the tree if the"
        " klass conjunct were dropped"
    )
