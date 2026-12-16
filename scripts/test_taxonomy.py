"""Five test classes, one value rule, and a count of mirrors that may only shrink.

`make test-value` answers *does this test prove anything?* -- one verdict per test from four
measured signals. It has never said *what kind of thing a test is*, and a verdict without a kind is
a number an owner cannot rule on: a `refuses` test and a `behaviour` test that both earn nothing
are not the same debt. Deleting the first breaks a promise; deleting the second costs nothing.

This module adds the missing axis and nothing else. It reads no signal of its own: every
measurement comes from `test_value.measure`, reached through `test_health.measure` (which joins
worth with validity), and every judgement below is a *classification* of a row those modules
already decided. One question, one owner:

    purpose  (this module)   what the test is FOR       -- the five classes below
    verdict  (test_value)    whether it EARNS its place -- load-bearing/redundant/unproven/unmeasured
    validity (test_health)   whether what it asserts is STILL TRUE

## The five classes, the question each answers, and its deletion rule

    refuses
      Question: does this test prove the system rejects something on purpose -- in a sentence a
        reader is shown?
      Signal:   the refusal census names this nodeid as the owner of a code a reader is shown
        (`backend/tests/test_reason_coverage.py`, reused by import, never re-derived here).
      Rule:     NEVER queued by this tool. A code anything branches on is a product promise; the
        census decides its fate, not a value model.

    regression
      Question: did this bug actually ship, and would this test have caught it?
      Signal:   the defect corpus records this nodeid among the tests that failed on a replayed
        shipped defect (`scripts/defect_corpus.json`, written by `defect_replay.py`).
      Rule:     NEVER queued while the defect still replays as caught. A catch is evidence from a
        real bug, the strongest fact in this repo.

    invariant
      Question: does this test pin a value or property that must not drift (a golden mean, a
        corpus day with a stated lifetime)?
      Signal:   a validity citation that a pin MOVED -- `stale-golden` or `aged-fixture`, from
        `test_health`. A pin that fired is load-bearing by definition: someone must re-pin it, and
        the re-pin is the work. A pin that has never fired leaves no trace, so it is
        indistinguishable from behaviour and is judged as behaviour. Said plainly, not guessed.
      Rule:     queued only when no pin has fired AND the three signals below are silent.

    contract
      Question: does this test pin an interface another owner depends on (a symbol, a route)?
      Signal:   an `orphaned` citation -- it cites something the tree no longer defines. That
        citation is the only evidence this repo has that a test is a contract test; a resolved
        citation leaves no trace, so a contract test with a live contract falls to `behaviour`.
      Rule:     NEVER queued while it carries an unresolved citation: that is must-update work,
        the opposite of debt.

    behaviour
      Question: does this test observe what the code does, and would anything notice if it
        stopped?
      Signal:   the residual -- none of the four above.
      Rule:     **THE VALUE RULE.** A behaviour test with no unique kill, no defect catch, no
        refusal code anything branches on, and no fired pin is a MIRROR OF THE CODE: it fails with
        the code, passes with the code, and no reader ever sees the difference. Those, and only
        those, are the deletion queue.

    unclassifiable
      Earns its place on a signal that names no kind: a unique kill, a refusal code owned by its
        whole file, or a `# test-value: declare` reason. It is valuable (never queued) and its kind
        is not knowable from here. Named, not guessed -- this class exists so the other five do not
        absorb a test they cannot explain.

## The rule, mechanised

    queued(row)  <=>  row.points == 0                          # nothing earned it
                 and  row.klass in {"unproven", "redundant"}   # a kill map REACHED it
                 and  unique == 0 and defects == () and codes == () and not declared
                 and  kind == "behaviour"

`points` is `test_value`'s own arithmetic (`value_report.TENTHS`); the four conjuncts are spelled
out beside it, and the two are cross-checked on every run, so if `TENTHS` ever stops covering one
of them this module reds instead of quietly queuing a valuable test.

## Absence is not a zero -- the three places this queue would otherwise lie

`value_signals` returns an empty mapping both when a signal was measured and found nothing and
when the data is simply absent; `test_value.main` is the one place that turns absence into exit 2.
This module keeps that distinction structurally:

  * `points == 0` alone would queue every test in the tree. The `klass` conjunct is what makes it
    a measurement: `unmeasured` means no kill map reached the file, so "no unique kill" is
    UNKNOWN and the test is not queueable. Blindness is never evidence.
  * every signal prints its own state -- `absent` with the command that builds it, or `n rows`.
    Never `0`. `--queue` REFUSES (exit 2) rather than writing a queue from a blind tree.
  * the committed queue carries the kill-map denominator it was measured against, per module, so
    "no unique kill among N sampled mutants" can never be read as "no unique kill".

## The count that may only shrink

`PINNED` holds one number per test root with the reason it is that number. The ratchet lives in
`scripts/tests/test_taxonomy.py` and reads the COMMITTED queue, not the cache: it runs on a fresh
clone with no `.cache/`, reds when a root's queue grew, reds when it shrank below the pin (an
entry healed -- lower the pin, and delete the entry once it reaches 0), and reds on a queued test
outside a pinned root.

Usage:

    make test-taxonomy                    # the taxonomy, the signal state, the queue, the ratchet
    make test-taxonomy ARGS=--queue       # rewrite the committed queue (the one command needing a map)
    make test-taxonomy ARGS=--check       # the ratchet alone; exit 1 on red, 2 when unmeasured
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import test_health  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]
import test_value  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]
import value_signals  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]

#: The committed queue. Committed on purpose: the ratchet must run on a fresh clone, where the
#: kill maps it was built from are absent, so the *measurement* travels as a file and only the
#: regeneration needs the cache.
QUEUE_FILE = ROOT / "harness" / "report" / "test-taxonomy-queue.json"

#: The five classes plus the honest sixth. Order is the precedence a test with two signals is read
#: in: a promise outranks a bug, a bug outranks a pin, a pin outranks a citation.
KINDS = ("refuses", "regression", "invariant", "contract", "behaviour", "unclassifiable")

#: The classes whose deletion rule can put a test in the queue. Every other class is excluded by
#: construction, which is what makes the control set possible to state. eslint-disable-next-line
QUEUING = frozenset({"behaviour"})

#: Citation signal -> the class it evidences. `never-killed` is absent on purpose: it restates
#: `test_value`'s `unproven` verdict, which is a verdict, not a purpose. Reading it as a kind would
#: let the verdict smuggle itself into the taxonomy.
CITATION_KIND = {
    "stale-golden": "invariant",
    "aged-fixture": "invariant",
    "orphaned": "contract",
}

#: One number per test root that MAY ONLY SHRINK, with the reason it is that number today.
#: A root that reaches 0 keeps no entry: the entry is the debt, and a zero-entry is not debt.
PINNED: dict[str, tuple[int, str]] = {}

#: What a queued row must also carry to be honest: the module count the kill map reached it
#: through is in `Row.unseen` (test_value's own sentence), never recomputed here.
PROMISE = test_health.test_value.PROMISE

#: The kill-map documents, as objects, for the one question `test_value` cannot answer: *which*
#: files the map measured rather than merely ran. See `detectors`.
Documents = Sequence[dict[str, Any]]


@dataclass(frozen=True)
class Entry:
    """One mirror: a test that earns nothing, on a file a kill map actually reached."""

    nodeid: str
    root: str
    kind: str
    why: str
    seconds: float | None
    klass: str
    unseen: tuple[str, ...]


@dataclass(frozen=True)
class Signal:
    """One of the four signals, as this run found it: measured with rows, or absent."""

    name: str
    present: bool
    rows: int
    note: str


# --- classification: a kind is read from a signal, never from a test's name --------------------


def cited(health: test_health.Health) -> dict[str, list[str]]:
    """nodeid -> the validity signals `test_health` raised for it."""
    found: dict[str, list[str]] = {}
    for one in health.citations:
        found.setdefault(one.nodeid, []).append(one.signal)
    return found


def kind_of(nodeid: str, row: test_value.Row, flags: dict[str, list[str]]) -> tuple[str, str]:
    """(class, the signal that decided it). Precedence is `KINDS`' order, minus the residual.

    Every branch names a measurement this module did not make. There is no `name.startswith`
    anywhere in this file: a test called `test_refusal_...` that asserts no code is a behaviour
    test here, and that is the whole point of the brief.
    """
    if row.codes and row.code_owner == "nodeid":
        return "refuses", f"refusal-code: owns {', '.join(row.codes)}"
    if row.codes:  # a code the whole file asserts: the test is not named as its witness
        return "unclassifiable", (
            f"file-owned refusal code {', '.join(row.codes)}: the census cannot name this test"
        )
    if row.defects:
        return "regression", f"defect-catch: {', '.join(row.defects)}"
    for signal, kind in CITATION_KIND.items():
        if signal in flags.get(nodeid, ()):
            return kind, f"fired-{kind}-pin: {signal}"
    if row.points > 0:
        return "unclassifiable", f"earns {row.points} on {row.reason}, which names no kind"
    return "behaviour", "residual: no signal names a kind"


def is_mirror(row: test_value.Row, kind: str) -> bool:
    """The rule, spelled out. `points` is cross-checked against it in `rule_holds`."""
    return (
        kind in QUEUING
        and row.points == 0
        and row.klass in {"unproven", "redundant"}  # a kill map reached this file
        and row.unique == 0
        and not row.defects
        and not row.codes
        and not row.declared
    )


def rule_holds(row: test_value.Row) -> str:
    """`points == 0` must mean exactly the four conjuncts; "" when it does, else the divergence.

    A guard, not a formality: `points` is `value_report.TENTHS`' arithmetic, and if a signal is
    added to one and not the other, the queue starts measuring something the rule does not say.
    """
    earned = bool(row.unique or row.defects or row.codes or row.declared)
    return "" if (row.points > 0) == earned else (
        f"{row.nodeid}: points={row.points} but earned={earned}"
        " -- value_report.TENTHS and this rule have diverged"
    )


def root_of(nodeid: str) -> str:
    """The test root a nodeid lives under (`<root>/<sub>/test_x.py::y` -> `<root>`)."""
    parts = nodeid.split("/")
    return "/".join(parts[:2]) if len(parts) > 2 else parts[0]


# --- the four signals, as states rather than counts -------------------------------------------


def signal_states(maps: Sequence[Path], lake: Path) -> list[Signal]:
    """What each of the four signals IS this run -- read from its own reader, never from a total.

    Each signal is asked separately, because they fail independently: a tree can hold a defect
    corpus and a refusal census and still have no kill map, and reporting the three it holds as
    absent would be as wrong as reporting the one it lacks as zero. A reader that raises `Missing`
    is absent and carries the command that builds it; a reader that returns rows has a measured
    count. Nothing here prints `0` for a signal it could not measure.
    """
    states: list[Signal] = []
    states.append(
        Signal(
            "kill-map",
            bool(maps),
            len(maps),
            f"{len(maps)} map(s): " + (
                ", ".join(one.name for one in maps)
                if maps
                else "ABSENT -- not 0. Build one: uv run python scripts/mutation_probe.py"
                " <module> --keep-kills " + str(value_signals.CACHE / "kill-map")
            ),
        )
    )
    try:
        _, corpus = value_signals.load_corpus(value_signals.CORPUS)
        states.append(
            Signal(
                "defect",
                corpus["caught"] > 0,
                corpus["caught"],
                f"{corpus['caught']} caught / {corpus['replayed']} replayed -- "
                + ("measured" if corpus["caught"] else "ABSENT: no defect replayed as caught"),
            )
        )
    except value_signals.Missing as gap:
        states.append(Signal("defect", False, 0, f"ABSENT -- not 0. {gap.why}: {gap.command}"))
    try:
        owners = value_signals.census_owners(
            value_signals.APP, list(value_signals.TESTS), value_signals.CACHE
        )
        mine = sum(1 for _owners, kind in owners.values() if kind == "nodeid")
        states.append(
            Signal(
                "refusal",
                bool(owners),
                len(owners),
                f"{len(owners)} code(s) a reader is shown, {mine} owned by one test -- "
                + ("measured" if owners else "ABSENT: the census found no code"),
            )
        )
    except value_signals.Missing as gap:
        states.append(Signal("refusal", False, 0, f"ABSENT -- not 0. {gap.why}: {gap.command}"))
    seconds, _flake, cost = value_signals.load_cost(lake)
    states.append(
        Signal(
            "cost",
            bool(seconds),
            cost["rows"],
            f"{cost['known']} test(s) with a duration of {cost['rows']} lake row(s) -- "
            + ("measured" if seconds else "ABSENT: no row carries a duration"),
        )
    )
    return states


# --- the queue ---------------------------------------------------------------------------------


def detectors(documents: Documents) -> set[str]:
    """The test files that actually NOTICED a break in a mapped module.

    `test_value`'s `measured` set is every file that *ran* a mutant. Those are not the same set,
    and the difference is the whole honesty of this queue: mapping `backend/app/core/matte.py`
    runs the ten cutout files that import it, so all ten look measured -- while not one of them
    kills a matte mutant, because matte is not what they assert. Calling those tests `unproven`
    makes the queue a function of which module someone happened to map.

    A file that killed at least one mutant has demonstrated it can detect a break in the mapped
    module, so "no unique kill" about its tests is a measurement of them. A file that killed
    nothing is unmapped in the only sense that matters, and its tests stay out of the queue --
    blindness, again, is not evidence.
    """
    found: set[str] = set()
    for document in documents:
        for one in document.get("mutants", []):
            if one.get("verdict") != "killed":
                continue
            for killer in one.get("killers") or ():
                found.add(str(killer).split("::", 1)[0])
    return found


def build(
    health: test_health.Health, documents: Documents = ()
) -> tuple[list[Entry], list[dict[str, Any]], list[str]]:
    """(queue, the five controls, problems). The controls prove the rule can exclude."""
    flags = cited(health)
    can_detect = detectors(documents)
    problems = [bad for row in health.rows.values() if (bad := rule_holds(row))]
    queue: list[Entry] = []
    for nodeid in sorted(health.rows):
        row = health.rows[nodeid]
        kind, why = kind_of(nodeid, row, flags)
        if not is_mirror(row, kind):
            continue
        if can_detect and test_value.file_of(nodeid) not in can_detect:
            continue  # ran a mutant, never noticed one: unmapped in the only sense that matters
        queue.append(
            Entry(
                nodeid=nodeid,
                root=root_of(nodeid),
                kind=kind,
                why=why,
                seconds=row.seconds,
                klass=row.klass,
                unseen=row.unseen,
            )
        )
    return queue, controls(health, flags, {one.nodeid for one in queue}), problems


#: Five tests that are valuable BY THE RULE, one per signal that can rescue a test. Chosen from the
#: measurement, never named by hand, and then asserted absent from the queue: if the rule ever
#: loosens, the control that depends on the loosened signal stops holding and the gate says so.
CONTROL_KINDS = ("refuses", "regression", "invariant", "contract", "unclassifiable")


def controls(
    health: test_health.Health, flags: dict[str, list[str]], queued: set[str]
) -> list[dict[str, Any]]:
    """One valuable exemplar per class the rule must be able to exclude, with its evidence."""
    found: list[dict[str, Any]] = []
    for wanted in CONTROL_KINDS:
        for nodeid in sorted(health.rows):
            if nodeid in queued:
                continue
            row = health.rows[nodeid]
            kind, why = kind_of(nodeid, row, flags)
            if kind != wanted or row.points <= 0:
                continue
            found.append(
                {
                    "nodeid": nodeid,
                    "kind": kind,
                    "why": why,
                    "points": row.points,
                    "in_queue": False,
                    "excluded_by": _excluded_by(row, kind),
                }
            )
            break
    return found


def _excluded_by(row: test_value.Row, kind: str) -> str:
    """The conjunct of the rule this test fails -- the one sentence an owner can check."""
    if row.unique:
        return f"unique-kill: {row.unique} mutant(s) died only to this test"
    if row.defects:
        return f"defect-catch: {', '.join(row.defects)}"
    if row.codes:
        return f"refusal-code: {', '.join(row.codes)} ({row.code_owner})"
    if row.declared:
        return f"declared: {row.declared}"
    return f"kind={kind}: not behaviour, so the behaviour rule does not reach it"


def ranked(queue: Sequence[Entry]) -> list[Entry]:
    """By cost, dearest first -- and an unknown cost is never cheap (it sorts last, labelled)."""
    return sorted(queue, key=lambda one: (one.seconds is None, -(one.seconds or 0.0), one.nodeid))


def counts(queue: Sequence[Entry]) -> dict[str, int]:
    """One pinned number per test root; a root with no queue entry keeps no entry."""
    found: dict[str, int] = {}
    for one in queue:
        found[one.root] = found.get(one.root, 0) + 1
    return found


def ratchet(found: dict[str, int], pinned: dict[str, tuple[int, str]]) -> list[str]:
    """Growth reds, a shrink below the pin reds (an entry healed), an unpinned root reds."""
    problems: list[str] = []
    for root in sorted(set(found) | set(pinned)):
        have, pin = found.get(root, 0), pinned.get(root, (0, ""))[0]
        if have == pin:
            continue
        if have > pin:
            problems.append(
                f"{root}: {have} mirror(s), pin {pin} -- {have - pin} more than the last "
                "measurement. Find the signal that used to rescue them, or raise the pin with a "
                "reason here"
            )
        elif pin and not have:
            problems.append(
                f"{root}: 0 mirror(s), pin {pin} -- every entry healed. Delete the PINNED entry; "
                "a zero is not debt"
            )
        else:
            problems.append(
                f"{root}: {have} mirror(s), pin {pin} -- fewer than the pin. Lower it in the same "
                "commit that earned it (that is the descent)"
            )
    return problems


# --- report ------------------------------------------------------------------------------------


def render(
    health: test_health.Health,
    queue: Sequence[Entry],
    control_rows: Sequence[dict[str, Any]],
    states: Sequence[Signal],
    problems: Sequence[str],
    pinned: dict[str, tuple[int, str]],
    *,
    top: int = 10,
) -> str:
    lines = [
        "test-taxonomy -- what kind of thing each test is, and which mirrors of the code it holds",
        "",
        "SIGNALS (an absent signal is never a zero)",
    ]
    for one in states:
        lines.append(f"  {'MEASURED' if one.present else 'ABSENT  '} {one.name:9} {one.rows:6}"
                     f"  {one.note}")
    judged = len(health.rows)
    lines.extend(
        [
            "",
            f"tests with a verdict: {judged} of a tree whose collection is measured by"
            " `make test-value` (unmeasured files are named below, never counted as zero)",
            "",
            "THE FIVE CLASSES",
        ]
    )
    flags = cited(health)
    tally: dict[str, int] = {kind: 0 for kind in KINDS}
    for nodeid, row in health.rows.items():
        tally[kind_of(nodeid, row, flags)[0]] += 1
    for kind in KINDS:
        rule = "QUEUE: " + ("the value rule below" if kind in QUEUING else "never")
        lines.append(f"  {kind:15} {tally[kind]:6}  {rule}")
    closed = sum(tally.values())
    if judged and closed != judged:
        lines.append(f"  UNCLASSIFIED   {judged - closed:6}  a test this list did not reach")
    found = counts(queue)
    lines.extend(["", f"DELETION QUEUE: {len(queue)} mirror(s) -- behaviour tests no signal earned",
                  "  (nothing is deleted by this tool; this is a list an owner rules on)"])
    for root in sorted(set(found) | set(pinned)):
        have, pin = found.get(root, 0), pinned.get(root, (0, ""))[0]
        mark = "ok  " if have == pin else "RED "
        lines.append(f"  {mark} {root:16} {have:5} pinned {pin}")
    lines.extend(["", f"THE FIRST {min(top, len(queue))} OF THE QUEUE (evidence per row)"])
    for number, one in enumerate(ranked(queue)[:top], start=1):
        cost = f"{one.seconds:.2f}s" if one.seconds is not None else "cost unknown (never cheap)"
        lines.append(f"  {number:2}. {one.nodeid}")
        lines.append(f"      {cost} · {one.klass} · {one.why}")
        lines.append(
            "      four signals: unique-kill 0 (a kill map reached this file) · defect-catch 0 ·"
            " refusal-code 0 · fired-pin 0"
        )
        for note in one.unseen:
            lines.append(f"      could not see: {note}")
    if control_rows:
        lines.extend(["", "THE CONTROLS (valuable by the rule, therefore not queued)"])
        for one in control_rows:
            lines.append(f"  {one['nodeid']}  [{one['kind']}, {one['points']} points]")
            lines.append(f"      excluded by {one['excluded_by']}")
    if problems:
        lines.extend(["", "RULE DIVERGENCE", *(f"  {one}" for one in problems)])
    return "\n".join(lines)


def document(
    queue: Sequence[Entry],
    control_rows: Sequence[dict[str, Any]],
    states: Sequence[Signal],
    report: test_value.Report,
) -> dict[str, Any]:
    """The committed queue. Its `count` cannot drift from its `entries`, and the denominator that
    makes 'no unique kill' a measurement travels beside every claim that rests on it."""
    ranked_queue = ranked(queue)
    return {
        "about": (
            "The deletion queue from scripts/test_taxonomy.py: behaviour tests no signal earned, "
            "on files a kill map reached. Nothing here is deleted automatically."
        ),
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "count": len(queue),
        "denominator": {
            "modules": report.signals["kill-map"]["modules"],
            "mutants_judged": report.signals["kill-map"]["mutants"],
            "measured_files": report.signals["kill-map"]["measured_files"],
            "note": (
                "'no unique kill' below means no unique kill among these sampled mutants. It is a"
                " measured zero over this denominator, not over the suite"
            ),
        },
        "signals": {one.name: {"present": one.present, "rows": one.rows, "note": one.note}
                    for one in states},
        "pinned": {root: {"count": count, "reason": why}
                   for root, (count, why) in sorted(PINNED.items())},
        "controls": list(control_rows),
        "entries": [
            {
                "nodeid": one.nodeid,
                "root": one.root,
                "kind": one.kind,
                "why": one.why,
                "klass": one.klass,
                "seconds": one.seconds,
                "unseen": list(one.unseen),
                "signals_absent": {
                    "unique-kill": 0,
                    "defect-catch": 0,
                    "refusal-code": 0,
                    "fired-pin": 0,
                },
            }
            for one in ranked_queue
        ],
    }


# --- the run -----------------------------------------------------------------------------------


def measure(*, kill_maps: Sequence[Path], lake: Path, lifetime: int) -> test_health.Health:
    """Worth and validity from their owners; this module owns neither."""
    return test_health.measure(
        tests=list(value_signals.TESTS),
        today=date.today(),
        lifetime=lifetime,
        kill_maps=kill_maps,
        lake=lake,
    )


def report_of(health: test_health.Health, kill_maps: Sequence[Path], lake: Path) -> test_value.Report | None:
    """The `Report` the signals live on, or None when the worth model is blind.

    `test_health.measure` keeps the rows but not the Report, and the signal states are the Report's.
    Re-measuring is cheap: the slow parts (collection, the refusal census) are cached, and the kill
    maps are JSON on disk. A blind tree returns None rather than a confident zero.
    """
    if not kill_maps:
        return None
    collected = value_signals.CACHE / "collected.json"
    if not value_signals.read_collected(collected):
        return None
    try:
        return test_value.measure(
            kill_maps=kill_maps,
            corpus=value_signals.CORPUS,
            lake=lake,
            memory=value_signals.MEMORY,
            collected=collected,
            cache=value_signals.CACHE,
        )
    except test_value.Missing:
        return None


def committed(path: Path = QUEUE_FILE) -> dict[str, Any]:
    """The committed queue, or an empty document. A missing file is not a zero: `check` says so."""
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def check(document_: dict[str, Any], pinned: dict[str, tuple[int, str]]) -> list[str]:
    """The ratchet over the committed file. Pure: no cache, no kill map, runs on a fresh clone."""
    if not document_:
        return [f"no committed queue at {QUEUE_FILE} -- run `make test-taxonomy ARGS=--queue`"]
    problems: list[str] = []
    entries = document_.get("entries", [])
    if document_.get("count") != len(entries):
        problems.append(
            f"count says {document_.get('count')} and entries holds {len(entries)} -- the number"
            " an owner rules on has drifted from the list it counts"
        )
    found: dict[str, int] = {}
    for one in entries:
        found[one.get("root", "")] = found.get(one.get("root", ""), 0) + 1
        absent = one.get("signals_absent") or {}
        if one.get("kind") != "behaviour":
            problems.append(f"{one.get('nodeid')}: queued as {one.get('kind')}, not behaviour")
        if one.get("klass") not in {"unproven", "redundant"}:
            problems.append(
                f"{one.get('nodeid')}: klass {one.get('klass')} -- no kill map reached it, so"
                " 'no unique kill' is unknown, not zero"
            )
        if set(absent) != {"unique-kill", "defect-catch", "refusal-code", "fired-pin"} or any(
            absent.values()
        ):
            problems.append(f"{one.get('nodeid')}: the four signals are not all measured-absent")
    problems.extend(ratchet(found, pinned))
    denominator = document_.get("denominator") or {}
    if not denominator.get("mutants_judged"):
        problems.append(
            "the queue records no mutants judged: 'no unique kill' would be an absent signal read"
            " as a zero"
        )
    return problems


def parse(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", action="store_true", help="the taxonomy and the queue (default)")
    parser.add_argument("--queue", action="store_true", help="rewrite the committed queue")
    parser.add_argument("--check", action="store_true", help="the ratchet alone")
    parser.add_argument("--kill-maps", default=str(value_signals.CACHE / "kill-map"))
    parser.add_argument("--lake", default=str(value_signals.LAKE), help="the lake (read only)")
    parser.add_argument("--lifetime-days", type=int, default=test_health.LIFETIME_DAYS)
    parser.add_argument("--top", type=int, default=10, help="how many queue rows to print")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse(argv)
    if args.check:
        problems = check(committed(), PINNED)
        for one in problems:
            print(f"RED  {one}")
        print("test-taxonomy: " + ("RED" if problems else "green (the count holds)"))
        return 1 if problems else 0

    maps_dir = Path(args.kill_maps)
    maps = [maps_dir] if maps_dir.is_file() else value_signals.kill_maps_in(maps_dir)
    lake = Path(args.lake)
    health = measure(kill_maps=maps, lake=lake, lifetime=args.lifetime_days)
    report = report_of(health, maps, lake)
    states = signal_states(maps, lake)
    documents = value_signals.load_maps(maps)[0] if maps else []

    if report is None:
        for note in health.notes:
            print(f"note: {note}")
        print(render(health, [], [], states, [], PINNED, top=args.top))
        print(
            "\nexit 2: the kill-map signal is ABSENT, so no test can be shown to have no unique"
            " kill -- the queue is unknown, not empty. Nothing was written."
        )
        return 2

    queue, control_rows, problems = build(health, documents)
    if args.queue:
        QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
        QUEUE_FILE.write_text(
            json.dumps(document(queue, control_rows, states, report), indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {QUEUE_FILE.relative_to(ROOT)}: {len(queue)} mirror(s)")
    print(render(health, queue, control_rows, states, problems, PINNED, top=args.top))
    if problems:
        print(f"\nexit 2: {len(problems)} rule divergence(s) -- the queue would not be the rule")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
