"""The deletion queue over `test_value`'s own classes, and a count of it that may only shrink.

`test_value` already owns the taxonomy and the rule this module would otherwise invent:

    load-bearing  earns its place -- a unique kill, a defect catch, a refusal code a reader is
                  shown, or a `# test-value: declare smoke|perf|oracle` reason.
                  DELETION RULE: never queued. Something measured names what it protects.
    redundant     a body-identical twin (same canonical AST body and kill-set) names the
                  costlier/unknown-cost side as the candidate. A kill-set subset or shadow with
                  a different body is a candidate lead, never a redundancy warrant.
                  DELETION RULE: queued -- the named body twin already holds the kill.
    unproven      inside a module a kill map covers, and none of the four signals earned it.
                  DELETION RULE: queued -- this is the mirror of the code: it fails with the code,
                  passes with the code, and no reader ever sees the difference.
    declared      exempted by a comment that states a reason.
                  DELETION RULE: never queued; a declaration without a reason exempts nothing.
    unmeasured    no kill map reaches this file. The model is BLIND here, not exonerating.
                  DELETION RULE: **never queued, and never pinned.** This class may fall only by
                  measuring a module, never by deleting a test.

So this module adds no sixth class and no fifth signal. It adds the three things the model cannot
give itself: the queue as a reviewed artefact, the headline read at its own denominator, and a
ratchet over the queue.

## The headline is `unmeasured`, and nothing here may say otherwise

The last complete run (`docs/test-value.md`) read:

    load-bearing 388 · redundant 9 · declared 0 · unproven 168 · unmeasured 6 602   of 7 167

Read alone, "9 redundant" suggests a lean suite. Read with its denominator it is the opposite:
**9 of 7 167 mirrors are known, and 6 602 tests -- 92 % -- cannot be judged at all**, because two
of the app's modules have a kill map. A value model's coverage is its bottleneck, not its
arithmetic, and every printed line here carries the denominator that says so.

The queue is therefore an *upper bound on known mirrors*, never a measure of suite quality, and
`--report` prints the two numbers together or not at all.

## Absence is not a zero

`value_signals` returns an empty mapping both when a signal was measured and found nothing and when
the data is absent; `test_value.main` is the one place that turns absence into exit 2. Kept here
structurally:

  * a row is queued only when its `klass` is `unproven` or `redundant`, i.e. a kill map REACHED its
    file. `points == 0` alone would queue every test in the tree;
  * `test_value`'s measured set is every file that *ran* a mutant, which is not every file that
    could *notice* one -- mapping `backend/app/core/matte.py` runs the ten files that import it, and
    most of them cannot detect a matte break. `detectors` keeps only files that killed a mutant;
  * each signal prints `MEASURED n` or `ABSENT` with the command that builds it, never `0`, and
    `--queue` REFUSES (exit 2) rather than writing a queue from a blind tree;
  * the committed queue carries the kill map's own denominator beside the claim it supports, so
    "no unique kill among 10 judged mutants of one module" can never read as "no unique kill".

## The ratchet, and what it refuses to pin

`PINNED` holds one number per test root for the QUEUE, with the reason it is that number.
`scripts/tests/test_taxonomy.py` reads the COMMITTED queue, so it runs on a fresh clone with no
`.cache/`:

  * red when a root's queue grew -- a signal that used to rescue a test stopped rescuing it;
  * red when it shrank below the pin -- an entry healed, and the descent is a commit that lowers the
    pin (and deletes the entry once it reaches 0);
  * red on a queued row outside a pinned root, or whose own evidence is not `unproven`/`redundant`;
  * **never a pin on `unmeasured`**. A pin there would make blindness a budget, and the cheapest way
    to satisfy it would be deleting tests instead of mapping a module. The class is reported with
    its denominator and is allowed to fall only by measuring.

## Which modules are worth a kill map

`--propose` ranks app modules by test files that reference them times commits that touched them,
and prints the cost of a `mutation_probe` call MEASURED on modules already mapped -- never an
estimate. The three mapped so far differ by two orders of magnitude, so an estimate would be wrong
for whichever module an owner picked first:

    backend/app/core/matte.py           82.8 s   12 mutants, 10 judged,  3 detector file(s)
    backend/app/core/weather_prefs.py    1.9 s    1 mutant,   1 judged,  1 detector file(s)
    backend/app/core/item_versions.py    0.0 s    1 mutant,   1 judged,  0 detector file(s)

Usage:

    make test-taxonomy                    # signals, classes, the headline, the queue, the controls
    make test-taxonomy ARGS=--queue       # rewrite the committed queue (the only map-needing
                                          # command)
    make test-taxonomy ARGS=--check       # the ratchet alone; exit 1 on red
    make test-taxonomy ARGS=--propose     # which modules to map next, with measured cost
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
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
from test_taxonomy_report import (  # noqa: E402 - the page  # pyrefly: ignore[missing-import]
    QUEUING,
    Signal,  # noqa: F401 - re-exported: scripts/tests builds synthetic documents
    document,
    excluded_by,
    headline,  # noqa: F401 - re-exported: scripts/tests calls test_taxonomy.headline
    kill_share,
    proposal,
    render,
    signal_states,
)

#: The committed queue. Committed on purpose: the ratchet must run on a fresh clone, where the kill
#: maps it was built from are absent, so the measurement travels as a file and only the regeneration
#: needs the probe.
QUEUE_FILE = ROOT / "harness" / "report" / "test-taxonomy-queue.json"

#: The kill maps that ship with the repo, so a fresh clone can measure the two modules the last run
#: used without rebuilding anything. `test_value`'s cache is machine-local; these are the maps that
#: are not.
COMMITTED_MAPS = ROOT / "harness" / "report" / "sources" / "kill-map"

#: One number per test root for QUEUED tests, which MAY ONLY SHRINK, with the reason it is that
#: number. A root at 0 keeps no entry: the entry is the debt, and a zero is not debt. A root whose
#: tests are not measured today keeps no entry either -- see `PINNED_UNMEASURED`.
PINNED: dict[str, tuple[int, str]] = {
    "backend/tests": (
        409,
        "THE QUEUE SIZE IS A FUNCTION OF HOW MANY MODULES ARE MAPPED, not of the suite alone."
        " Every map adds every test file that killed one of its mutants, because `detectors` is"
        " file-granular. Six maps added 16 Dec (`main`, `services/compose`, `config`, `worker`,"
        " `core/auth/service`, `api/v1/onboarding`) took maps 5 -> 11 and judged mutants 44 ->"
        " 111 (46 killed), and the queue rose 414 -> 611 here (+26 in scripts/tests below) while"
        " unmeasured fell 8 360 -> 7 584 of 9 243. `config.py` alone (12 mutants, 10 killed,"
        " 15 detector files) added the most; `core/auth/service.py` and `api/v1/onboarding.py`"
        " judged 20 mutants and killed none -- detection holes, no queue row. A rise after a new"
        " map is expected and is NOT a regression -- but a rise with no new map is, and that is"
        " what this pin is for. THE PIN HAS FALLEN TWICE: 417 -> 416 when the legacy-height"
        " duplicate in backend/tests/test_layout_height.py (deleted on 16 Dec) went as an exact"
        " duplicate of test_the_default_preset_is_valid in backend/tests/test_layout_service.py"
        " (both call validate_layout(DEFAULT_LAYOUT)); its KNOWN_UNASSERTED census entry went"
        " too. Then 416 -> 414 on 16 Dec, two more exact duplicates that survived the first"
        " pass: the third copy in backend/tests/test_layout_look_width.py (same body, same"
        " census entry, went too), and backend/tests/test_picture_facts_10.py::"
        "test_a_photograph_like_ground_states_no_box, whose fixture and assertion are identical"
        " to set 9's test_a_plain_picture_states_no_baked_text (that one kept: it runs without the"
        " model)."
        " EVIDENCE, measured: 226 of the 637 rows rest on their own file noticing exactly ONE"
        " distinct mutant; 411 rest on two or more and 207 on five or more. Read a low-share row"
        " as not-contradicted, not as a proved mirror. The first figure quoted for weak rows was"
        " 54, which was wrong -- kill_share counted killer nodeids instead of distinct mutants,"
        " inflating every share and hiding exactly the weak rows an owner needs to see first."
        " The 16 Dec subset-rule tightening moved every kill-set-shadow row from redundant to"
        " unproven (a body-identical twin is now the only redundancy warrant); both classes queue,"
        " so the pin is unchanged and the move is class honesty, not a deletion."
        " THE PIN FELL 611 -> 412 at land-76: the legacy-composer cutover (s3-qualifications-test)"
        " deleted the legacy composer suites and their mirrors."
        " THE PIN ROSE 412 -> 419 on 22 Dec when stale matte.py was re-probed; it FELL 419 -> 409"
        " on 27 Dec when the queue was regenerated on the current tree with the re-probed matte map"
        " (judged 16 -> 15, killed 15 -> 14): stale rows for moved or retired tests dropped and"
        " current rows entered, including test_cutout_absence.py as a matte detector file; no map"
        " module or rule was added.",
    ),
    "scripts/tests": (
        30,
        "THE FIRST PIN ON THIS ROOT -- it was unpinned-and-unmeasured until 16 Dec. The map of"
        " `backend/app/config.py` (12 mutants, 10 killed) made scripts/tests/test_config_explain.py"
        " and scripts/tests/test_kit_receipts.py detector files: a scripts test does import an app"
        " module, so they are judgeable rows. It ROSE 26 -> 30 on 27 Dec when the queue was"
        " regenerated: five new tests in those detector files entered and one left; no new map.",
    ),
}

#: Roots whose queue is unknown because no kill map reaches a module their tests assert. Named,
#: never pinned: a pin here would make blindness a budget, and deleting tests would satisfy it more
#: cheaply than measuring. `--report` prints these beside the pins so a green ratchet can never be
#: read as "the suite is lean".
PINNED_UNMEASURED: dict[str, str] = {
    "harness/tests": "no map covers a harness/ module: every test here is unmeasured, not a mirror",
}

Documents = Sequence[dict[str, Any]]


@dataclass(frozen=True)
class Entry:
    """One mirror: a test that earns nothing, on a file a kill map actually reached."""

    nodeid: str
    root: str
    klass: str
    reason: str
    seconds: float | None
    unseen: tuple[str, ...]
    #: The module(s) that judged this row, and how many of that map's mutants its OWN file killed.
    #: `detectors` is file-granular: one test noticing a break makes every test in its file look
    #: judged. One map with 15 such files took this queue from 34 to 208, and most of that growth is
    #: tests that never asserted the mapped module -- they share a file with a test that did. An
    #: owner needs to see whether "no unique kill" is a fact about the test or its neighbourhood.
    judged_by: tuple[tuple[str, int], ...] = ()


# --- what the map measured, and what it only ran ----------------------------------------------


def useful(paths: Sequence[Path]) -> tuple[list[Path], list[str]]:
    """The maps that judged at least one mutant, and the modules whose maps judged none.

    A map with `judged == 0` is not a small map, it is not a map: `mutation_probe` catalogued the
    file and found nothing it could break, so every claim resting on it is a claim about zero
    mutants. Two of them sat in this worktree's cache after a survey run -- `retention.py` (a
    frozenset of table names, 0 catalogued) and `item_versions.py` (1 catalogued, 1 judged) -- and
    `test_value` counts every document as a mapped module, so a report would have said "4 map(s)"
    and meant one.

    The queue was always safe, because `detectors` keeps a file that killed nothing out of it: with
    all four maps loaded the queue stayed at exactly its 22. The COUNT was not safe, and a coverage
    number that flatters is the thing this tool exists to prevent. Dropped rather than hidden, and
    the caller prints which modules bought nothing.
    """
    kept: list[Path] = []
    empty: list[str] = []
    for path in paths:
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if (document.get("judged") or 0) > 0:
            kept.append(path)
        else:
            empty.append(str(document.get("module") or path.name))
    return kept, empty


def detectors(documents: Documents) -> set[str]:
    """The test files that actually NOTICED a break in a mapped module.

    `test_value`'s measured set is every file that *ran* a mutant. Those are not the same set, and
    the difference is this queue's honesty: mapping `backend/app/core/matte.py` runs the ten files
    that import it, so all ten look measured -- while the cutout files among them cannot notice a
    matte break, because matte is not what they assert. Queuing their tests would make the queue a
    function of which module someone happened to map.

    A file that killed at least one mutant has shown it can detect a break in the mapped module, so
    "no unique kill" about its tests is a measurement of them. A file that killed nothing is
    unmapped in the only sense that matters.
    """
    found: set[str] = set()
    for doc in documents:
        for one in doc.get("mutants", []):
            if one.get("verdict") != "killed":
                continue
            for killer in one.get("killers") or ():
                found.add(str(killer).split("::", 1)[0])
    return found


def root_of(nodeid: str) -> str:
    """The test root a nodeid lives under (`<root>/<sub>/test_x.py::y` -> `<root>`)."""
    parts = nodeid.split("/")
    return "/".join(parts[:2]) if len(parts) > 2 else parts[0]


# --- the queue ---------------------------------------------------------------------------------


def queue_of(
    health: test_health.Health, documents: Documents = ()
) -> tuple[list[Entry], list[dict[str, Any]], list[str]]:
    """(queue, the five controls, problems).

    `test_value`'s rule, restricted to what was measured.
    """
    can_detect = detectors(documents)
    share = kill_share(documents)
    problems: list[str] = []
    queue: list[Entry] = []
    for nodeid in sorted(health.rows):
        row = health.rows[nodeid]
        if row.klass not in QUEUING:
            continue
        if row.points != 0:
            problems.append(
                f"{nodeid}: {row.klass} with {row.points} points -- the class and the arithmetic"
                " disagree, so the queue would not be the rule"
            )
            continue
        if can_detect and test_value.file_of(nodeid) not in can_detect:
            continue  # ran a mutant, never noticed one: unmapped in the only sense that matters
        queue.append(
            Entry(
                nodeid=nodeid,
                root=root_of(nodeid),
                klass=row.klass,
                reason=row.reason,
                seconds=row.seconds,
                unseen=row.unseen,
                judged_by=tuple(sorted(share.get(test_value.file_of(nodeid), {}).items())),
            )
        )
    return queue, controls(health, {one.nodeid for one in queue}, can_detect), problems


#: The five controls: four rescue paths that are always available, plus a fifth that names what
#: this tree can still show. `declared` is 0 today, and a control set that quietly became four
#: would stop proving that a declaration is exempt -- so the fifth slot falls back to the detector
#: gate (a test that RAN a mutant but never noticed one), which is the loudest alternative.
CONTROL_SIGNALS = ("unique", "defect", "code", "unmeasured")


def control_signal(row: test_value.Row) -> str:
    """Which signal earns this row, read from the row rather than from its class."""
    if row.unique:
        return "unique"
    if row.defects:
        return "defect"
    if row.codes:
        return "code"
    if row.declared:
        return "declared"
    return "unmeasured" if row.klass == "unmeasured" else "none"


def controls(
    health: test_health.Health, queued: set[str], can_detect: set[str]
) -> list[dict[str, Any]]:
    """Five valuable exemplars, each asserted absent from the queue.

    The fifth is `declared` when the tree declares anything, else the detector gate: a test that ran
    a mutant and noticed nothing has `points == 0` and the same class as a mirror, and is excluded
    only because its file proved it cannot detect a break in the mapped module. That exclusion is
    the one a reader is most likely to mistake for debt, which is why it is a control and not a
    footnote.
    """
    declares = any(row.declared for row in health.rows.values())
    wanted = [*CONTROL_SIGNALS, "declared" if declares else "detector"]
    found: list[dict[str, Any]] = []
    taken: set[str] = set()
    for want in wanted:
        for nodeid in sorted(health.rows):
            if nodeid in queued or nodeid in taken:
                continue
            row = health.rows[nodeid]
            if want == "detector":
                if (
                    row.klass not in QUEUING
                    or row.points
                    or test_value.file_of(nodeid) in can_detect
                ):
                    continue
                reason = (
                    "detector gate: its file ran a mutant and killed none, so matte is not what it"
                    " asserts -- 'no unique kill' about it is unknown, not zero"
                )
            elif control_signal(row) != want:
                continue
            else:
                reason = excluded_by(row)
            taken.add(nodeid)
            found.append(
                {
                    "nodeid": nodeid,
                    "klass": row.klass,
                    "signal": want,
                    "points": row.points,
                    "in_queue": False,
                    "excluded_by": reason,
                }
            )
            break
    return found


def ranked(queue: Sequence[Entry]) -> list[Entry]:
    """By cost, dearest first -- and an unknown cost is never cheap (it sorts last, labelled)."""
    return sorted(queue, key=lambda one: (one.seconds is None, -(one.seconds or 0.0), one.nodeid))


def counts(queue: Sequence[Entry]) -> dict[str, int]:
    """One number per test root; a root with no queue entry keeps no entry."""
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
                f"{root}: {have} mirror(s), pin {pin} -- {have - pin} more than the last"
                " measurement. Find the signal that used to rescue them, or raise the pin here with"
                " a reason"
            )
        elif pin and not have:
            problems.append(
                f"{root}: 0 mirror(s), pin {pin} -- every entry healed. Delete the PINNED entry; a"
                " zero is not debt"
            )
        else:
            problems.append(
                f"{root}: {have} mirror(s), pin {pin} -- fewer than the pin. Lower it in the same"
                " commit that earned it; that is the descent"
            )
    return problems


# --- the run -----------------------------------------------------------------------------------


def committed(path: Path = QUEUE_FILE) -> dict[str, Any]:
    """The committed queue, or an empty document. A missing file is not a zero: `check` says so."""
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def map_drift(document_: dict[str, Any], maps_dir: Path = COMMITTED_MAPS) -> list[str]:
    """The evidence the queue claims, against the evidence that ships with the repo.

    Without this, `--check` is green on a stale file: it compares the committed numbers with the
    committed pins, and both stay put while a new kill map is added or an old one is re-probed. It
    happened in this very lane -- `picture_scope.py` landed a second map, a fresh measurement said
    34 mirrors against a pin of 22, and `--check` still reported green because nobody had
    regenerated. The queue now records the sha of every map it was built from, so a map that
    appears, disappears or changes its file is caught without a collection and without a probe.
    """
    recorded = document_.get("maps") or {}
    on_disk: dict[str, str] = {}
    base = Path(maps_dir)
    for path in sorted(base.rglob("*.json")) if base.is_dir() else []:
        try:
            one = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if (one.get("judged") or 0) > 0:
            on_disk[str(one.get("module"))] = str(one.get("file_sha256"))
    problems: list[str] = []
    for module, sha in sorted(on_disk.items()):
        if module not in recorded:
            problems.append(
                f"{module} has a kill map the queue was not built from -- regenerate with"
                " `make test-taxonomy ARGS=--queue`, then raise the pin by what it finds"
            )
        elif recorded[module].get("file_sha256") != sha:
            problems.append(
                f"{module}'s map measured a different file than the queue records -- the queue's"
                " denominator is expired evidence; regenerate"
            )
    for module in sorted(set(recorded) - set(on_disk)):
        problems.append(
            f"the queue records a map for {module}, which is no longer in {maps_dir} -- regenerate"
        )
    return problems


def signal_gaps(document_: dict[str, Any]) -> list[str]:
    """The recorded signal states may not regress: a blind queue still satisfies the pin.

    The pass-2 finding: a regeneration in a worktree whose `.cache/` had no shared lake wrote
    `signals.cost.present: false` and 416 `seconds: null` rows, while the count held and the page
    still claimed dearest-first ranking. Reads the committed file only, so `--check` needs no
    cache; cost `present` must stay true and at least one row must carry a measured duration.
    """
    gaps: list[str] = []
    cost = (document_.get("signals") or {}).get("cost") or {}
    entries = document_.get("entries") or []
    if not cost.get("present"):
        gaps.append(
            "the committed queue records signals.cost ABSENT -- every row prints cost unknown and"
            " the queue ranks alphabetically, so it was built without the shared lake. Regenerate"
            " with `--lake` and `--memory` pointing at the shared cache"
        )
    elif not any(one.get("seconds") is not None for one in entries):
        gaps.append(
            "the committed queue carries 0 known durations: cost says measured and no row is"
            " priced. Regenerate against the lake that holds test_results.total_ms"
        )
    return gaps


def check(
    document_: dict[str, Any],
    pinned: dict[str, tuple[int, str]],
    maps_dir: Path | None = None,
) -> list[str]:
    """The ratchet over the committed file. Pure: no cache, no kill map, runs on a fresh clone."""
    if not document_:
        return [f"no committed queue at {QUEUE_FILE} -- run `make test-taxonomy ARGS=--queue`"]
    problems: list[str] = []
    entries = document_.get("entries", [])
    if document_.get("count") != len(entries):
        problems.append(
            f"count says {document_.get('count')} and entries holds {len(entries)} -- the number an"
            " owner rules on has drifted from the list it counts"
        )
    found: dict[str, int] = {}
    for one in entries:
        found[one.get("root", "")] = found.get(one.get("root", ""), 0) + 1
        if one.get("klass") not in QUEUING:
            problems.append(f"{one.get('nodeid')}: klass {one.get('klass')} is not a queuing class")
        absent = one.get("signals_absent") or {}
        if set(absent) != {"unique-kill", "defect-catch", "refusal-code", "declared"}:
            problems.append(f"{one.get('nodeid')}: the four signals are not all recorded absent")
        elif any(absent.values()):
            problems.append(f"{one.get('nodeid')}: a signal is non-zero, so this is not a mirror")
    problems.extend(ratchet(found, pinned))
    recorded = {root: one.get("count") for root, one in (document_.get("pinned") or {}).items()}
    expected = {root: count for root, (count, _why) in pinned.items()}
    if recorded != expected:
        problems.append(
            f"the committed queue records pins {recorded} and the code pins {expected} -- the file"
            " and the ratchet disagree about the number, so neither is the measurement. Lower a pin"
            " and regenerate the file in the same commit"
        )
    problems.extend(signal_gaps(document_))
    problems.extend(map_drift(document_, maps_dir if maps_dir is not None else COMMITTED_MAPS))
    denominator = document_.get("denominator") or {}
    if not denominator.get("mutants"):
        problems.append(
            "the queue records no mutant denominator: 'no unique kill' would be an absent signal"
            " read as a zero"
        )
    return problems


def parse(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--report", action="store_true", help="the taxonomy and the queue (default)"
    )
    parser.add_argument("--queue", action="store_true", help="rewrite the committed queue")
    parser.add_argument("--check", action="store_true", help="the ratchet alone")
    parser.add_argument("--propose", action="store_true", help="which modules to map next")
    parser.add_argument(
        "--kill-maps", default=str(COMMITTED_MAPS), help="maps for worth (default: the committed)"
    )
    parser.add_argument("--lake", default=str(value_signals.LAKE), help="the lake (read only)")
    parser.add_argument(
        "--memory", default=str(value_signals.MEMORY), help="the per-file memory rows"
    )
    parser.add_argument("--top", type=int, default=10, help="how many queue rows to print")
    parser.add_argument("--days", type=int, default=180, help="churn window for --propose")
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
    maps, empty = useful(maps)
    documents = value_signals.load_maps(maps)[0] if maps else []

    health = test_health.measure(
        tests=list(value_signals.TESTS), today=date.today(), kill_maps=maps, lake=lake
    )
    states = signal_states(maps, lake, empty, documents)

    if args.propose:
        for one in proposal(documents, detectors, args.days)[: args.top]:
            mapped = (
                f"mapped: {one['measured_seconds']}s, {one['judged_mutants']} judged,"
                f" {one['detector_files']} detector file(s)"
                if one["mapped"]
                else "not mapped"
            )
            cannot = "" if one["mutable_constructs"] else "  CANNOT BE MEASURED: nothing to mutate"
            print(
                f"{one['priority']:6}  {one['module']:52} {one['test_files_naming_it']:4} test"
                f" file(s) x {one['commits_touching_it']:4} commit(s)"
                f"  {one['mutable_constructs']:4} mutable  {mapped}{cannot}"
            )
        return 0

    for note in health.notes:
        print(f"note: {note}")
    queue, control_rows, problems = queue_of(health, documents)
    blind_roots = dict(PINNED_UNMEASURED)
    if args.queue:
        cost_absent = not any(one.name == "cost" and one.present for one in states)
        if not health.rows or cost_absent:
            print(
                "exit 2: no test has a verdict (no nodeid collection), or the cost signal is"
                " ABSENT, so the queue is UNKNOWN, not empty. Nothing was written."
            )
            return 2
        report = test_value.measure(
            kill_maps=maps,
            corpus=value_signals.CORPUS,
            lake=lake,
            memory=Path(args.memory),
            collected=value_signals.CACHE / "collected.json",
            cache=value_signals.CACHE,
        )
        QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
        QUEUE_FILE.write_text(
            json.dumps(
                document(
                    queue,
                    ranked(queue),
                    control_rows,
                    states,
                    report,
                    PINNED,
                    blind_roots,
                    documents,
                ),
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"wrote {QUEUE_FILE.relative_to(ROOT)}: {len(queue)} mirror(s)")
    print(
        render(
            health,
            counts(queue),
            ranked(queue),
            control_rows,
            states,
            problems,
            PINNED,
            blind_roots,
            top=args.top,
        )
    )
    if problems:
        print(f"\nexit 2: {len(problems)} rule divergence(s) -- the queue would not be the rule")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
