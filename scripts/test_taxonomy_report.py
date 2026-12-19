"""Turn the queue into the page an owner rules on — and nothing else.

The split is `test_value`/`value_report`'s, for the same reason: the decision lives in
`test_taxonomy.py`, and this module only formats a decision someone else made. Every line it prints
carries the denominator that makes it a measurement, because the one thing this page must never do
is show a mirror count that reads as a verdict on the suite.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

#: The repo root, and the signals module: this module formats what they measured and reads two
#: facts of its own for `--propose` (git churn and the mutation catalogue's size). It decides
#: nothing about a test's worth, so it imports neither `test_value` nor `test_health` at runtime.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import mutation_residue  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]
import value_signals  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]

if TYPE_CHECKING:  # `test_taxonomy` imports *this* module, never the reverse
    from collections.abc import Sequence

    from harness.core import proc  # noqa: F401  # pyrefly: ignore[missing-import]
    from test_health import Health  # pyrefly: ignore[missing-import]
    from test_taxonomy import Documents, Entry  # pyrefly: ignore[missing-import]
    from test_value import Report, Row  # pyrefly: ignore[missing-import]

#: The classes `test_value` decides, and the one conjunct of the rule each one answers. Read by
#: `render` so the taxonomy printed is the taxonomy enforced.
CLASSES = ("load-bearing", "redundant", "declared", "unproven", "unmeasured")

#: The two classes the deletion rule reaches. `unmeasured` is deliberately absent: blindness is not
#: evidence, and a queue that included it would be 92 % of the suite.
QUEUING = frozenset({"unproven", "redundant"})


@dataclass(frozen=True)
class Signal:
    """One of the four signals, as this run found it: measured with rows, or absent."""

    name: str
    present: bool
    rows: int
    note: str


# --- which modules are worth a kill map --------------------------------------------------------


def churn(days: int = 180) -> dict[str, int]:
    """Commits that touched each app module, from git.

    Zero here means 'not measured', not 'cold'.
    """
    from harness.core import proc  # local: this module is imported before ROOT is on sys.path

    ran = proc.run(
        ["git", "log", f"--since={days} days ago", "--name-only", "--pretty=format:"],
        cwd=ROOT,
        timeout=120,
    )
    found: dict[str, int] = {}
    for line in ran.output.splitlines():
        if line.startswith("backend/app/") and line.endswith(".py"):
            found[line] = found.get(line, 0) + 1
    return found


def references() -> dict[str, int]:
    """How many test files name each app module -- the blast radius a map would buy.

    Two spellings, because one alone undercounts and the undercount is silent: a test that writes
    `matte.py` is counted, and so is a test FILE named after the module (`test_retention.py` for
    `backend/app/core/retention.py`). Without the second, a module whose tests import its symbol
    rather than its path -- `from app.core.retention import RETENTION_REGISTRY` -- reads as having
    no tests at all, and `--propose` drops it from the ranking entirely.
    """
    found: dict[str, int] = {}
    for base in value_signals.TESTS:
        for path in base.rglob("test_*.py"):
            own = path.stem.removeprefix("test_").split("_")[0]
            found[own] = found.get(own, 0) + 1
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for stem in set(re.findall(r"\b([a-z][a-z0-9_]{3,})\.py\b", text)):
                found[stem] = found.get(stem, 0) + 1
    return found


def proposal(documents: Documents, detectors: Any, days: int = 180) -> list[dict[str, Any]]:
    """Modules to map next, by (test files that name them) x (commits that touched them).

    The cost column is MEASURED on modules already mapped, never estimated: the three mapped so far
    differ by two orders of magnitude, so an estimate would be wrong for whichever one an owner
    picked first.
    """
    mapped = {str(one.get("module")): one for one in documents}
    touched, named = churn(days), references()
    rows: list[dict[str, Any]] = []
    for path in sorted((value_signals.APP).rglob("*.py")):
        if path.name == "__init__.py":
            continue
        key = path.relative_to(ROOT).as_posix()
        reach = named.get(path.stem, 0)
        commits = touched.get(key, 0)
        if not reach and not commits:
            continue
        document = mapped.get(key)
        rows.append(
            {
                "module": key,
                "test_files_naming_it": reach,
                "commits_touching_it": commits,
                "priority": reach * commits,
                "mutable_constructs": mutable(path),
                "mapped": document is not None,
                "measured_seconds": (document or {}).get("seconds"),
                "judged_mutants": (document or {}).get("judged"),
                "detector_files": len(detectors([document])) if document else 0,
            }
        )
    # A module with nothing to mutate cannot be measured by line mutation, whatever its churn:
    # `backend/app/core/retention.py` is a frozenset of table names, and a probe on it returns
    # 0 of 0 judged. Churn x reach ranks it high; the catalogue is the thing that says no.
    return sorted(
        rows,
        key=lambda one: (one["mutable_constructs"] == 0, -one["priority"], one["module"]),
    )


def mutable(path: Path) -> int:
    """How many constructs the mutation catalogue can break here. 0 means unmeasurable.

    Read from `mutation_catalogue.mutations`, the probe's own generator, so this cannot drift from
    what the probe would do -- the same AST walk, run without writing or executing a mutant.
    """
    try:
        from mutation_catalogue import mutations  # pyrefly: ignore[missing-import]

        return len(mutations(path.read_text(encoding="utf-8", errors="ignore")))
    except (OSError, SyntaxError, ImportError):
        return 0


# --- report ------------------------------------------------------------------------------------


def headline(health: Health) -> list[str]:
    """The two numbers that must never be printed apart."""
    total = len(health.rows)
    if not total:
        return [
            "THE HEADLINE: unknown. No test has a verdict, because no nodeid collection"
            " covers this",
            "  tree -- the queue is unknown, not empty, and not 0.",
        ]
    blind = sum(1 for row in health.rows.values() if row.klass == "unmeasured")
    provable = total - blind
    share = 100.0 * provable / total
    return [
        f"THE HEADLINE: {blind} of {total} tests ({100 - share:.0f} %) are UNMEASURED -- no kill",
        "  map reaches them, so nothing can say they are mirrors. The queue below is what is"
        " KNOWN,",
        f"  over the {provable} test(s) ({share:.0f} %) a signal could judge: it is an upper bound",
        "  on mirrors, never a measure of suite quality.",
    ]


def render(
    health: Health,
    found: dict[str, int],
    ordered: Sequence[Entry],
    control_rows: Sequence[dict[str, Any]],
    states: Sequence[Signal],
    problems: Sequence[str],
    pinned: dict[str, tuple[int, str]],
    blind_roots: dict[str, str],
    *,
    top: int = 10,
) -> str:
    lines = [
        "test-taxonomy -- the deletion queue over test_value's classes, and its denominator",
        "",
        "SIGNALS (an absent signal is never a zero)",
    ]
    for one in states:
        lines.append(
            f"  {'MEASURED' if one.present else 'ABSENT  '} {one.name:9} {one.rows:6}  {one.note}"
        )
    lines.extend(["", "THE CLASSES test_value decides, and whether the deletion rule reaches them"])
    tally: dict[str, int] = dict.fromkeys(CLASSES, 0)
    for row in health.rows.values():
        tally[row.klass if row.klass in tally else "unproven"] += 1
    for klass in CLASSES:
        rule = (
            "a body-identical twin already holds the kill"
            if klass == "redundant"
            else (
                "no signal earned it, on a measured module"
                if klass == "unproven"
                else "no signal earned it, and no model reached it"
                if klass == "unmeasured"
                else "something measured names what it protects"
            )
        )
        reach = "QUEUE" if klass in QUEUING else "never"
        lines.append(f"  {klass:12} {tally[klass]:6}  {reach:5}  {rule}")
    lines.extend(["", *headline(health), ""])
    known = [s for s in states if s.name == "kill-map" and s.present]
    lines.append(
        f"DELETION QUEUE: {len(ordered)} mirror(s), over the kill maps that exist"
        f" ({known[0].rows if known else 0}) -- nothing is deleted by this tool"
    )
    shares = sorted((sum(count for _m, count in one.judged_by) for one in ordered), reverse=True)
    if shares:
        weak = sum(1 for one in shares if one <= 1)
        cuts = " · ".join(
            f">={floor}: {sum(1 for one in shares if one >= floor)}" for floor in (1, 2, 3, 5)
        )
        lines.append(
            f"  evidence: {weak} of {len(shares)} rows rest on their own file noticing ONE distinct"
            " mutant -- a sibling noticed the break, not the test"
        )
        lines.append(f"  rows by how many distinct mutants their file noticed: {cuts}")
    for root in sorted(set(found) | set(pinned)):
        have, pin = found.get(root, 0), pinned.get(root, (0, ""))[0]
        lines.append(f"  {'ok  ' if have == pin else 'RED '} {root:16} {have:5} pinned {pin}")
    for root, why in sorted(blind_roots.items()):
        lines.append(f"  --   {root:16} {'unknown':>5} not pinned  {why}")
    lines.extend(["", f"THE FIRST {min(top, len(ordered))} OF THE QUEUE (evidence per row)"])
    for number, one in enumerate(ordered[:top], start=1):
        cost = f"{one.seconds:.2f}s" if one.seconds is not None else "cost unknown (never cheap)"
        lines.append(f"  {number:2}. {one.nodeid}")
        lines.append(f"      {cost} · klass {one.klass} · {one.reason}")
        judged = (
            ", ".join(
                f"{module}×{count}"  # noqa: RUF001 - the page's shape
                for module, count in one.judged_by
            )
            or "nothing -- its file killed no mutant"
        )
        lines.append(
            "      signals: unique-kill 0 · defect-catch 0 · refusal-code 0 · declared none"
        )
        lines.append(f"      judged by: {judged}")
        for note in one.unseen:
            lines.append(f"      could not see: {note}")
    if control_rows:
        lines.extend(["", "THE CONTROLS (valuable by the rule, therefore not in the queue)"])
        for one in control_rows:
            lines.append(
                f"  {one['nodeid']}  [{one['klass']}, via {one['signal']}, {one['points']} points]"
            )
            lines.append(f"      excluded by {one['excluded_by']}")
    if problems:
        lines.extend(["", "RULE DIVERGENCE", *(f"  {one}" for one in problems)])
    return "\n".join(lines)


def document(
    queue: Sequence[Entry],
    ordered: Sequence[Entry],
    control_rows: Sequence[dict[str, Any]],
    states: Sequence[Signal],
    report: Report,
    pinned: dict[str, tuple[int, str]],
    blind_roots: dict[str, str],
    documents: Documents = (),
) -> dict[str, Any]:
    """The committed queue: its count cannot drift from its entries, and the denominator travels."""
    return {
        "about": (
            "The deletion queue from scripts/test_taxonomy.py over test_value's classes: unproven"
            " and redundant tests on files a kill map reached. Nothing here is deleted"
            " automatically, and unmeasured tests are never in it."
        ),
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "count": len(queue),
        "weak_evidence": sum(
            1 for one in queue if sum(count for _module, count in one.judged_by) <= 1
        ),
        # The same cut points `--report` prints, in the data an owner rules from. A reader who only
        # has the file (a reviewer, a later lane) must be able to draw the line without re-deriving
        # shares from the raw maps.
        "evidence_cuts": {
            f"noticed_{floor}_or_more": sum(
                1 for one in queue if sum(count for _m, count in one.judged_by) >= floor
            )
            for floor in (1, 2, 3, 5)
        },
        "denominator": {
            "modules": report.signals["kill-map"]["modules"],
            "mutants": report.signals["kill-map"]["mutants"],
            "measured_files": report.signals["kill-map"]["measured_files"],
            "judged_tests": len(report.rows),
            "unmeasured_tests": sum(1 for row in report.rows if row.klass == "unmeasured"),
            "note": (
                "'no unique kill' means no unique kill among these judged mutants. It is a measured"
                " zero over this denominator, not over the suite. `judged_tests` may breathe with"
                " the untracked artefacts a parametrised test discovers (measured: 8859, 8878,"
                " 8885 across this lane), while `count` -- the pinned number -- did not move at"
                " all."
                " Collection is deterministic given the filesystem: two back-to-back runs both read"
                " 8885 with identical nodeid sets"
            ),
        },
        "signals": {
            one.name: {"present": one.present, "rows": one.rows, "note": one.note} for one in states
        },
        "maps": {
            str(one.get("module")): {
                "file_sha256": one.get("file_sha256"),
                "judged": one.get("judged"),
            }
            for one in documents
        },
        "pinned": {
            root: {"count": count, "reason": why} for root, (count, why) in sorted(pinned.items())
        },
        "not_pinned": dict(sorted(blind_roots.items())),
        "controls": list(control_rows),
        "entries": [
            {
                "nodeid": one.nodeid,
                "root": one.root,
                "klass": one.klass,
                "reason": one.reason,
                "seconds": one.seconds,
                "unseen": list(one.unseen),
                "judged_by": dict(one.judged_by),
                "signals_absent": {
                    "unique-kill": 0,
                    "defect-catch": 0,
                    "refusal-code": 0,
                    "declared": 0,
                },
            }
            for one in ordered
        ],
    }


# --- the four signals, as states rather than counts -------------------------------------------


def signal_states(
    maps: Sequence[Path],
    lake: Path,
    empty: Sequence[str] = (),
    documents: Documents = (),
) -> list[Signal]:
    """What each of the four signals IS this run -- read from its own reader, never from a total.

    Each signal is asked separately, because they fail independently: a tree can hold a defect
    corpus and a refusal census and still have no kill map, and reporting the three it holds as
    absent would be as wrong as reporting the one it lacks as zero.
    """
    killed, judged, no_detection = detection(documents)
    states: list[Signal] = [
        Signal(
            "kill-map",
            bool(maps),
            len(maps),
            (
                f"{len(maps)} usable map(s): "
                + ", ".join(one.name for one in maps)
                + (f"; {killed} of {judged} judged mutants killed" if judged else "")
                + (
                    f"; NO DETECTION in {', '.join(no_detection)} -- judged mutants nothing"
                    " noticed, so no queue row can come from there"
                    if no_detection
                    else ""
                )
                + (
                    f"; {len(empty)} dropped for judging 0 mutants: {', '.join(empty)}"
                    if empty
                    else ""
                )
                if maps
                else "ABSENT -- not 0. Build one: uv run python scripts/mutation_probe.py"
                " <module> --keep-kills " + str(value_signals.CACHE / "kill-map")
            ),
        )
    ]
    try:
        _, corpus = value_signals.load_corpus(value_signals.CORPUS)
        states.append(
            Signal(
                "defect",
                corpus["caught"] > 0,
                corpus["caught"],
                f"{corpus['caught']} caught / {corpus['replayed']} replayed -- "
                + ("measured" if corpus["caught"] else "ABSENT: none replayed as caught"),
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
    count, whole_tree, standing = collection_state()
    states.append(
        Signal(
            "collection",
            bool(count) and whole_tree and not standing,
            count,
            collection_note(count, standing, whole_tree),
        )
    )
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


# --- the collection, as a state rather than a count -----------------------------------------


def collection_state() -> tuple[int, bool, bool]:
    """(nodeids, the cache covers all three roots, a mutation residue marker is standing).

    `value_signals.read_collected` returns the nodeids and does not check which roots they came
    from, while `collect` writes ONE cache file per call with whatever roots it was given. So a
    per-root collection -- the cheap way to measure one directory -- silently replaces the
    whole-tree cache with a partial one, and every reader after it judges a fraction of the
    suite without saying so. It happened here: after three per-root runs the cache held 1514 of
    8885.

    The roots are in the file, so the check is free. This module refuses to present a partial cache
    as the collection.
    """
    import json as _json

    path = value_signals.CACHE / "collected.json"
    standing = bool(mutation_residue.refusal(ROOT).strip())
    if not path.is_file():
        return 0, False, standing
    try:
        document = _json.loads(path.read_text(encoding="utf-8"))
    except (OSError, _json.JSONDecodeError):
        return 0, False, standing
    nodeids = list(document.get("nodeids") or ())
    want = {str(one) for one in value_signals.TESTS}
    return len(nodeids), set(document.get("roots") or ()) == want, standing


def collection_note(count: int, standing: bool, whole_tree: bool = True) -> str:
    """What the nodeid collection is worth, and why a count taken mid-probe is not it.

    `mutation_probe` writes a residue marker before it mutates a module **in place**, so a pytest
    collection taken during a probe is collected against a repository that is briefly not itself:
    the test files that import the mutated module lose their cases. Measured in this lane --
    `scripts/tests` read 1488 and 1507 while probes ran, against a clean 1514 read four times,
    including once with `.cache/` removed to rule artefacts out.

    A queue pinned on a short collection is a queue whose denominator is a moment of someone else's
    mutation. The marker is the only signal that says so, so it is printed as its own state.
    """
    if not count:
        return "ABSENT -- not 0. No nodeid collection: run `make test-value` once to cache it"
    if standing:
        return (
            f"{count} nodeid(s), but A MUTATION RESIDUE MARKER IS STANDING -- a collection taken"
            " while a probe mutates a module in place is short by the tests that import it"
            " (measured here: 1488 and 1507 against a clean 1514). Re-collect before pinning"
        )
    if not whole_tree:
        return (
            f"{count} nodeid(s) and THE CACHE IS A PARTIAL TREE -- it does not cover"
            f" {', '.join(str(one) for one in value_signals.TESTS)}; a per-root collect overwrote"
            " it. Re-collect all three roots or the queue judges a fraction of the suite"
        )
    return f"{count} nodeid(s) over all three roots, no residue marker standing"


# --- what the maps measured, summarised -------------------------------------------------------


def kill_share(documents: Documents) -> dict[str, dict[str, int]]:
    """file -> {module: mutants in that module this file killed}.

    The evidence behind `detectors`.
    """
    share: dict[str, dict[str, int]] = {}
    counted: set[tuple[str, str, str]] = set()
    for document in documents:
        module = str(document.get("module"))
        for one in document.get("mutants", []):
            if one.get("verdict") != "killed":
                continue
            ident = str(one.get("ident"))
            # DISTINCT mutants, once per file. A mutant killed by three tests in one file is one
            # mutant that file noticed, not three: counting killer nodeids made a file's share read
            # 97 against a map that judged 44, which is how this was caught.
            for file in {str(k).split("::", 1)[0] for k in (one.get("killers") or ())}:
                key = (module, ident, file)
                if key in counted:
                    continue
                counted.add(key)
                per = share.setdefault(file, {})
                per[module] = per.get(module, 0) + 1
    return share


# --- what the maps measured, summarised -------------------------------------------------------


def detection(documents: Documents) -> tuple[int, int, list[str]]:
    """(killed, judged, maps that killed nothing). A map is worth its detection, not its size.

    `source_tag_report.py` judged ten mutants and **killed none**: ten breaks in that module and
    nothing in the tree noticed one. Rendering that as "10 judged" beside matte's "10 judged, 9
    killed" makes the two look like the same purchase, when one is a map and the other is a
    detection hole. A zero-killed map also contributes no detector file, so it adds no row to the
    queue: it buys membership in `measured` and nothing else.
    """
    killed = sum(int(one.get("killed") or 0) for one in documents)
    judged = sum(int(one.get("judged") or 0) for one in documents)
    blind = [str(one.get("module")) for one in documents if not int(one.get("killed") or 0)]
    return killed, judged, blind


# --- what the maps measured, summarised -------------------------------------------------------


def excluded_by(row: Row) -> str:
    """The one sentence an owner can check the exclusion against."""
    if row.unique:
        return f"unique-kill: {row.unique} mutant(s) died only to this test"
    if row.defects:
        return f"defect-catch: {', '.join(row.defects)}"
    if row.codes:
        return f"refusal-code: {', '.join(row.codes)} ({row.code_owner})"
    if row.declared:
        return f"declared: {row.declared}"
    if row.klass == "unmeasured":
        return "unmeasured: no kill map reached its file, so 'no unique kill' is unknown, not zero"
    return f"klass={row.klass}: not a queuing class"
