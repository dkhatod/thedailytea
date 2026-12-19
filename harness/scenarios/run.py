"""Generate the corpus, judge the instruments, print one table, and refuse a fall below a floor.

    make scenarios                      # the table; exit 1 if any instrument is below its floor
    make scenarios ARGS="--instrument impact"
    make scenarios ARGS="--keep /tmp/corpus"   # leave the trees and labels for a reader

One command, two steps that are deliberately separate in the code: `generate` writes a labelled
corpus (a temp tree per case, `labels/<instrument>.jsonl`), then `judge` reads those labels back
from disk and asks each instrument. A label is therefore a file between the mutation and the
verdict, not a variable shared by them.

**Why a floor, and why these numbers.** Recall is exact for every instrument: a missed test hides a
regression, and a missed doc finding is a silent miss -- the two failures this corpus exists for.
The `impact` fallback is also exact (`verify-changed` must never scope over a conftest, a
deletion, a load site or an unattributed file); precision tolerates one flag in ten, because an
extra selected test costs a run while a missed one costs coverage, and the two are not the same
mistake. The counter has no precision axis: an integer is right or wrong.

This is a floor, not a ceiling. A mutation not listed here is not measured, and the last line prints
the case count so the gap is a number rather than an impression.
"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from harness.scenarios import trees
from harness.scenarios.cases import Case
from harness.scenarios.cases_docs import BASELINE as DOCS_BASELINE
from harness.scenarios.cases_docs import CASES as DOCS_CASES
from harness.scenarios.cases_impact import BASELINE as IMPACT_BASELINE
from harness.scenarios.cases_impact import CASES as IMPACT_CASES
from harness.scenarios.cases_spawn import CASES as SPAWN_CASES
from harness.scenarios.labels import Labelled, read_labels, write_labels
from harness.scenarios.observe import Answer, observe


@dataclass(frozen=True)
class Floor:
    """An instrument's declared minimum, and the reason a reader can argue with."""

    cases: int
    recall: float
    precision: float | None
    fallback: float | None
    why: str


#: One row per instrument, and no row is a default: a new instrument has to declare its own line.
FLOORS: dict[str, Floor] = {
    "impact": Floor(
        cases=10,
        recall=1.0,
        precision=0.90,
        fallback=1.0,
        why=(
            "15 Dec: `impact` attributed 0 of 15 real commits and nobody knew the rate. Recall and "
            "the fallback are exact because a missed test hides a regression and a scoped gate "
            "over a conftest, a deletion, a load site or an unimported file is worse than the slow "
            "one; precision allows one extra flag in ten, which costs a run and not coverage."
        ),
    ),
    "doc-gates": Floor(
        cases=10,
        recall=1.0,
        precision=0.90,
        fallback=None,
        why=(
            "`impact` recall below 1.0 was the morning's number; a doc gate below 1.0 is worse -- "
            "it is silent, so the corpus is the only place the miss can be seen. Precision allows "
            "one false red in ten: a nuisance a lane can read, never a lie."
        ),
    ),
    "spawn-counter": Floor(
        cases=10,
        recall=1.0,
        precision=None,
        fallback=None,
        why=(
            "An integer answer has no ratio: `subprocess.CompletedProcess` read as a spawn is off "
            "by one and that is the whole defect (15 Dec). The Popen/CompletedProcess pair is one "
            "case each, so the defect cannot come back without a named red."
        ),
    ),
}

#: instrument -> (baseline, cases, does the tree need a commit). The spawn counter reads a file, so
#: it needs no repo at all; the doc sweeps read the index; `impact` needs a base revision.
SOURCES: dict[str, tuple[dict[str, str], tuple[Case, ...], bool]] = {
    "impact": (IMPACT_BASELINE, IMPACT_CASES, True),
    "doc-gates": (DOCS_BASELINE, DOCS_CASES, False),
    "spawn-counter": ({}, SPAWN_CASES, False),
}

#: Only `impact` has a scoped/unscoped decision to be right about.
FALLBACK_AXIS = frozenset({"impact"})


@dataclass
class Outcome:
    """One instrument's judged run: the numbers the table prints and the cases behind them."""

    instrument: str
    cases: int
    recall: float
    precision: float | None
    fallback: float | None
    failures: list[tuple[str, list[str]]]

    def problems(self, floor: Floor) -> list[str]:
        """Every way this run is below the floor, in the words a reader acts on."""
        found: list[str] = []
        if self.cases < floor.cases:
            found.append(f"{self.cases} cases is below the declared {floor.cases}")
        if self.recall < floor.recall:
            found.append(f"recall {self.recall:.2f} < {floor.recall:.2f}")
        if floor.precision is not None and (self.precision or 0.0) < floor.precision:
            found.append(f"precision {self.precision or 0.0:.2f} < {floor.precision:.2f}")
        if floor.fallback is not None and (self.fallback or 0.0) < floor.fallback:
            found.append(f"fallback-correct {self.fallback or 0.0:.2f} < {floor.fallback:.2f}")
        return found


def generate(out: Path, instruments: tuple[str, ...]) -> dict[str, list[Labelled]]:
    """Build every case's tree from its baseline plus one mutation, then write its labels file."""
    generated: dict[str, list[Labelled]] = {}
    for instrument in instruments:
        baseline, cases, commit = SOURCES[instrument]
        rows: list[Labelled] = []
        for case in cases:
            tree = out / instrument / case.name
            trees.build(tree, baseline)
            if baseline:
                trees.init(tree, commit=commit)
            trees.build(tree, case.files)
            for rel in case.remove:
                (tree / rel).unlink()
            if baseline:
                trees.stage(tree)
            rows.append(
                Labelled(
                    instrument=instrument,
                    case=case.name,
                    mutation=case.mutation,
                    observe=case.observe,
                    expect=case.expect,
                    tree=str(tree),
                )
            )
        write_labels(out / "labels" / f"{instrument}.jsonl", rows)
        generated[instrument] = read_labels(out / "labels" / f"{instrument}.jsonl")
    return generated


def _listed(value: object) -> tuple[str, ...]:
    """A string list an expectation carries: the case builders write tuples, JSON writes lists."""
    if not isinstance(value, list | tuple):
        return ()
    return tuple(str(item) for item in value)


def _checks(expect: dict[str, object], answer: Answer) -> list[str]:
    """Every expectation this case states and the answer does not meet, named one by one."""
    problems: list[str] = []
    if answer.broke:
        problems.append(f"the instrument did not answer: {answer.broke}")
    expected = expect.get("fallback")
    if expected is not None:
        wanted = str(expected)
        if not answer.fallback:
            problems.append(f"no fallback was printed; expected one carrying {wanted!r}")
        elif wanted not in answer.fallback:
            problems.append(f"fallback {answer.fallback!r} does not carry {wanted!r}")
    if "items" in expect:
        want, got = set(_listed(expect["items"])), set(answer.items)
        missing, extra = sorted(want - got), sorted(got - want)
        if missing:
            problems.append(f"items missing {missing}")
        if extra:
            problems.append(f"items not expected {extra}")
    for phrase in _listed(expect.get("contains")):
        if str(phrase) not in answer.text:
            problems.append(f"output is missing {phrase!r}")
    for phrase in _listed(expect.get("caller")):
        if str(phrase) not in answer.caller:
            problems.append(f"the consumer is missing {phrase!r}")
    if "count" in expect and answer.count != expect["count"]:
        problems.append(f"count {answer.count} != {expect['count']}")
    return problems


def judge(instrument: str, rows: list[Labelled]) -> Outcome:
    """Read each tree through its instrument and score the run against the labels."""
    failures: list[tuple[str, list[str]]] = []
    passed = hits = extras = compared = 0
    fallback_right = fallback_seen = 0
    for row in rows:
        answer = observe(row, Path(row.tree))
        problems = _checks(row.expect, answer)
        if problems:
            failures.append((row.case, problems))
        else:
            passed += 1
        if "items" in row.expect:
            want, got = set(row.expect["items"]), set(answer.items)
            hits, extras, compared = hits + len(want & got), extras + len(got - want), compared + 1
        if instrument in FALLBACK_AXIS:
            fallback_seen += 1
            expected = row.expect.get("fallback")
            if expected is None:
                fallback_right += answer.fallback == ""
            else:
                fallback_right += bool(answer.fallback) and str(expected) in answer.fallback
    return Outcome(
        instrument=instrument,
        cases=len(rows),
        recall=passed / len(rows) if rows else 0.0,
        precision=(hits / (hits + extras)) if compared and (hits + extras) else None,
        fallback=(fallback_right / fallback_seen) if fallback_seen else None,
        failures=failures,
    )


def _cell(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}"


def _floor_cell(floor: Floor) -> str:
    parts = [f"c{floor.cases}", f"r{floor.recall:.2f}"]
    if floor.precision is not None:
        parts.append(f"p{floor.precision:.2f}")
    if floor.fallback is not None:
        parts.append(f"f{floor.fallback:.2f}")
    return " ".join(parts)


def render(outcomes: list[Outcome]) -> list[str]:
    """The table, one line per instrument, and a RED line for every case behind a miss."""
    header = ("instrument", "cases", "recall", "precision", "fallback", "floor", "verdict")
    body = [
        (
            outcome.instrument,
            str(outcome.cases),
            _cell(outcome.recall),
            _cell(outcome.precision),
            _cell(outcome.fallback),
            _floor_cell(FLOORS[outcome.instrument]),
            "BELOW FLOOR" if outcome.problems(FLOORS[outcome.instrument]) else "OK",
        )
        for outcome in outcomes
    ]
    widths = [max(len(row[column]) for row in (header, *body)) for column in range(len(header))]
    lines = ["  ".join(word.ljust(width) for word, width in zip(header, widths, strict=True))]
    lines.extend(
        "  ".join(word.ljust(width) for word, width in zip(row, widths, strict=True))
        for row in body
    )
    for outcome in outcomes:
        for case, problems in outcome.failures:
            lines.append(f"  RED {outcome.instrument}/{case}: " + "; ".join(problems))
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--instrument",
        action="append",
        choices=sorted(FLOORS),
        help="judge only this instrument (repeatable; default: all)",
    )
    parser.add_argument(
        "--keep", metavar="DIR", help="write the trees and labels here instead of a temp dir"
    )
    parser.add_argument("--json", action="store_true", help="the same run as one JSON object")
    args = parser.parse_args(argv)
    instruments = tuple(args.instrument or sorted(FLOORS))

    out = Path(args.keep) if args.keep else Path(tempfile.mkdtemp(prefix="tdt-scenarios-"))
    started = time.monotonic()
    try:
        generated = generate(out, instruments)
        outcomes = [judge(name, generated[name]) for name in instruments]
    finally:
        if not args.keep:
            shutil.rmtree(out, ignore_errors=True)
    seconds = time.monotonic() - started

    below = {
        outcome.instrument: outcome.problems(FLOORS[outcome.instrument]) for outcome in outcomes
    }
    below = {name: why for name, why in below.items() if why}
    total = sum(outcome.cases for outcome in outcomes)
    if args.json:
        print(
            json.dumps(
                {
                    "seconds": round(seconds, 2),
                    "cases": total,
                    "outcomes": [asdict(outcome) for outcome in outcomes],
                    "below_floor": below,
                },
                indent=2,
            )
        )
    else:
        print("\n".join(render(outcomes)))
        for instrument, reasons in sorted(below.items()):
            print(f"  FLOOR {instrument}: " + "; ".join(reasons))
        if args.keep:
            print(f"labels: {out / 'labels'} (one JSONL per instrument)")
        verdict = (
            f"{len(below)} instrument(s) below floor: " + ", ".join(sorted(below))
            if below
            else "every instrument at or above its floor"
        )
        print(f"scenarios: {total} cases · {seconds:.1f} s · {verdict}")
    return 1 if below else 0


if __name__ == "__main__":
    raise SystemExit(main())
