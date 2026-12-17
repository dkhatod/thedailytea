"""`parameter proofs`: the page — which numbers a lane acts on, which proofs move them, which are
not.

`scripts/sabotage.py` proves a *guard* can fail by mutating code. It cannot see a **number**: on
15 Dec four counted claims were wrong or unmeasurable and every one was caught by a human asking,
not by a test — `impact-base` attributed 0 of 15 real commits; "nothing imports this, a change
here cannot reach a consumer" printed about `harness/tests/impact_fixture.py`, whose change
reddened 8 tests; a spawn counter that counted `subprocess.CompletedProcess` (a *result*) as a
spawn, so the pin said 117 where the tree had 115; and a size budget at 100 % that "cannot
detect growth" and did
(715/715 + one line → "1 over budget"). The technique that catches all four is metamorphic, and the
repo already used it ad hoc: hand-add a phantom card row → the guards red by name; change
`[visibility]` alone → the fan-in appears; append one line to a 715/715 file → "1 over budget".

Ad hoc, those were luck. This module and `harness/parameter_proofs.toml` are the registration:

- one **row per instrument** that prints a number a lane acts on: the file that computes it, the
  command, the number, the proof that moves it (`harness/parameter_proofs.toml`);
- one **function per proof**: change one input whose effect is predicted, assert the number moves
  *in that direction*, then put the tree back **byte for byte** and assert `git status --porcelain`
  is what it was (`restored` below). A proof that leaves the tree changed is a lane's edit wearing
  a test's clothes, and it fails as red;
- a **census** whose denominator is not this registry's own list. A registry that decides its own
  completeness can claim it by deleting a row, so every number here must also be named by a
  **witness** outside this file (`WITNESSES`, one row per number, each read before it is believed:
  `witness_gaps`). A witnessed number with no registry row prints `no proof` **by name** and exits
  2; a row no witness declares is red and exits 1, so deleting a row and adding one are both loud
  on the wall a lane types. The table lives here rather than in `scripts/tip_audit.py` because this
  is that wall; the audit imports it from here and neither keeps a second opinion. An instrument
  `harness/selftest.toml` declares as `expect = "row"` with no row here is still derived and named.

**Why the proofs are not pytest tests.** They change files other lanes' tests read, and
`make verify-fast` runs `pytest ... harness/tests scripts/tests -n auto`; a parameter proof running
in
that pool mutates `docs/harness/HEAD.md` and `harness/tests/test_selftest.py` while another worker
reads them. So they run one at a time, by the registry, as its own command — and a row whose
`proof` names no function in `PROOFS` is red, so deleting a proof cannot pass silently either.

**Exit codes** (`EXIT_CODES` in `scripts/check_examples.py`): 0 every registered number moved and
came back · 1 a proof is red (the number did not move, or the tree was left changed) · 2 at least
one instrument prints a number with no proof — `NOT MEASURED`, never a green.

**What this cannot see.** Whether the number is *right* — only that it responds to the input the
row names. And a number whose instrument is in neither `WITNESSES`, this registry, nor `PROOFS` is
**undeclared**: nothing in the tree declares it, so no wall can miss it until somebody names it in
the table above. That sentence is printed under the page, where a reader meets it.

**The two modules.** This one is the registry, the census and the exit codes;
`scripts/parameter_inputs.py` holds the six proofs (`PROOFS`) and the `restored` machinery that puts
the tree back byte for byte. The split is the 700-line ceiling — one page that also held six
fixtures would have no room for the seventh instrument.
"""

from __future__ import annotations

import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from parameter_inputs import PROOFS as GATE_PROOFS  # noqa: E402  # pyrefly: ignore[missing-import]
from parameter_inputs import ProofFailed  # noqa: E402  # pyrefly: ignore[missing-import]
from parameter_inputs_escape_rate import (  # noqa: E402  # pyrefly: ignore[missing-import]
    PROOFS as ESCAPE_RATE_PROOFS,
)
from parameter_inputs_pages import (  # noqa: E402  # pyrefly: ignore[missing-import]
    PROOFS as PAGE_PROOFS,
)

#: Every proof this registry can run. Three modules because the 700-line ceiling is real: the gate
#: outputs (`parameter_inputs`), the census pages (`parameter_inputs_pages`) and the escape-rate
#: lake fixture (`parameter_inputs_escape_rate`), merged here so a row names
#: one function and the page cannot tell which module it lives in.
PROOFS: dict[str, Any] = {**GATE_PROOFS, **PAGE_PROOFS, **ESCAPE_RATE_PROOFS}

MANIFEST = ROOT / "harness" / "parameter_proofs.toml"
SELFTEST_MANIFEST = ROOT / "harness" / "selftest.toml"

#: The three verdicts a row can print. `NO_PROOF` is the one that must never read as debt.
PROVED = "proved"
RED = "red"
NO_PROOF = "no proof"

LEGEND = (
    "0 every registered number moved and came back · 1 a proof is red · "
    "2 an instrument prints a number with no proof"
)


class ConfigError(Exception):
    """The registry is wrong, not the tree: a missing field is red here, never defaulted."""


@dataclass(frozen=True)
class Row:
    """One instrument that prints a number a lane acts on, and the proof that moves it."""

    name: str
    entry: str
    command: str
    number: str
    proves: str
    proof: str = ""
    unproved: str = ""


@dataclass(frozen=True)
class Verdict:
    """What one row did when it ran: a state, and the line that says what the number did."""

    row: Row
    state: str
    line: str


def _need(table: dict[str, Any], key: str, where: str) -> str:
    """A required non-empty string, or a ConfigError naming the row.

    `""` is not a value here: a blank `proves` is the placeholder that lets a row look registered
    while telling a reader nothing, which is the rot this file exists to stop.
    """
    value = table.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where} needs a non-empty '{key}' (every field is required)")
    return value


def load_registry(path: Path = MANIFEST) -> tuple[Row, ...]:
    """Read the registry; every field deciding is required and exactly one of proof/unproved."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as err:
        raise ConfigError(f"cannot read {path.name}: {err}") from None
    rows = raw.get("instrument")
    if not isinstance(rows, list) or not rows:
        raise ConfigError(f"{path.name} must hold at least one `[[instrument]]` row")
    out: list[Row] = []
    seen: set[str] = set()
    for entry in rows:
        if not isinstance(entry, dict):
            raise ConfigError(f"{path.name}: every `[[instrument]]` must be a table")
        name = _need(entry, "name", "a row")
        if name in seen:
            raise ConfigError(f"{path.name}: '{name}' is registered twice")
        seen.add(name)
        where = f"{path.name}: '{name}'"
        proof, unproved = entry.get("proof", ""), entry.get("unproved", "")
        if bool(proof) == bool(unproved):
            raise ConfigError(f"{where} needs exactly one of 'proof' and 'unproved'")
        if unproved and len(str(unproved).split()) < 5:
            raise ConfigError(f"{where}: 'unproved' must say what a proof would take, not a shrug")
        out.append(
            Row(
                name=name,
                entry=_need(entry, "entry", where),
                command=_need(entry, "command", where),
                number=_need(entry, "number", where),
                proves=_need(entry, "proves", where),
                proof=str(proof),
                unproved=str(unproved),
            )
        )
    return tuple(out)


def derived_numbers(path: Path = SELFTEST_MANIFEST) -> tuple[Row, ...]:
    """The numbers `harness/selftest.toml` already declares, as rows nobody had to remember.

    `expect = "row"` is that file's own statement that an instrument's answer is a line carrying a
    number. This is the second net, not the denominator: `WITNESSES` below is what a *deletion*
    reds against, and this is what catches the opposite arrival -- a new `row` instrument that
    landed in neither the registry nor the table -- so it is printed as `no proof`, by name, from
    the file that owns it, and exits 2.
    """
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    out: list[Row] = []
    for entry in raw.get("instrument", []):
        valid = entry.get("valid") if isinstance(entry, dict) else None
        if not isinstance(valid, dict) or valid.get("expect") != "row":
            continue
        out.append(
            Row(
                name=f"selftest/{entry.get('name', '?')}",
                entry=str(entry.get("entry", "?")),
                command=str(entry.get("command", "?")),
                number="a row of numbers (declared `expect = row`)",
                proves="nothing yet — no parameter proof names this number",
                unproved=(
                    f"derived from harness/selftest.toml, which declares this instrument answers"
                    f" `{entry.get('command', '?')}` with a row of numbers"
                ),
            )
        )
    return tuple(out)


# --- the witness table: the census' denominator, one owner, two readers -------------------
#: One witness per number a lane acts on: `(instrument, kind, artefact, needle)`.
#:
#: `kind = "row"` reads `harness/selftest.toml`: the manifest holding an `[[instrument]]` of that
#: name whose `expect = "row"` is its own statement that the answer is a line of numbers.
#: `kind = "text"` reads one artefact outside the registry -- the `make` target that prints the
#: number, the module that computes it, or the test that pins it -- and `needle` is the line that
#: stops existing with it.
#:
#: Why a table and not the registry: the registry cannot be its own denominator. A blind review
#: deleted the `spawn-pins` row on 15 Dec and every wall stayed green, because the census derived
#: its set from `selftest.toml`'s six `row` instruments and the other seven numbers had no witness
#: outside the file they were registered in -- so a deletion dropped both sides at once. `agree`
#: cannot see it either: it compares two numbers computed from the same file. A witness is a
#: *second* declaration, in a different owner, of the same fact ("this instrument prints a number a
#: lane reads"), and it is checked against its artefact before it is believed, so this table cannot
#: go on describing a target or a pin that is gone.
#:
#: Why here, and not in `scripts/tip_audit.py` where this table was cut: the wall a lane *types* is
#: `make parameter-proofs`, and while the only copy lived in the audit the page derived its
#: denominator
#: from `harness/selftest.toml` alone -- so deleting any number whose witness is not a `row`
#: instrument left this wall green while the audit beside it named the row. One owner, two readers:
#: `witness_gaps` below is the whole check and both call it, so neither keeps a second opinion. The
#: direction is *down* because `tip_audit` already imports this module (it reads `load_registry`),
#: and a page a lane runs must not depend on the audit that grades it.
WITNESSES: tuple[tuple[str, str, str, str], ...] = (
    # The six the manifest already declares: `expect = "row"` is selftest.toml saying "a line of
    # numbers", so these are not this table's opinion.
    ("capacity-report", "row", "harness/selftest.toml", ""),
    ("claims", "row", "harness/selftest.toml", ""),
    ("denominator", "row", "harness/selftest.toml", ""),
    ("parameter-proofs", "row", "harness/selftest.toml", ""),
    ("scenarios", "row", "harness/selftest.toml", ""),
    ("tier-census", "row", "harness/selftest.toml", ""),
    # The seven whose number is printed by a `make` target, computed by a module a target runs, or
    # pinned by the test that owns it. The needle is a fact, not a layout: the size gate's entry,
    # the card writer, the manifest counter, the citation sweep, the two lines `impact.py` prints,
    # and the pin table the spawn counter is held to.
    ("check-sizes", "text", "Makefile", "scripts/check_sizes.py"),
    ("card", "text", "Makefile", "scripts/toolbelt_card.py"),
    ("selftest-count", "text", "Makefile", "harness.core.selftest"),
    ("doc-citation-census", "text", "Makefile", "scripts/check_doc_citations.py"),
    ("impact-fan-in", "text", "scripts/impact.py", '_list_line("fan-in"'),
    ("impact-selected-tests", "text", "scripts/impact.py", "tests {len(tests)} reached"),
    ("spawn-pins", "text", "harness/tests/test_primitive_duplication.py", "OUTSIDE_PINS"),
    # Landed after this table was cut, and the census redded them by design: `trial-report` prints
    # a row of numbers (sessions, discovered, ttc, bypasses) and `adoption` the per-page table, and
    # both name themselves in the manifest.
    ("trial-report", "row", "harness/selftest.toml", ""),
    ("adoption", "row", "harness/selftest.toml", ""),
    # `make owns` was the manifest's ninth `expect = "row"` instrument with no registry row at
    # all, so the page printed it as `no proof` by name and exited 2. Like the eight above, the
    # manifest is the second owner that declares the number: `owns` answers with a row.
    ("owns", "row", "harness/selftest.toml", ""),
    # `make escapes` is the manifest's tenth: `make escapes` reads the reds ledger and answers
    # with a row of numbers, and the manifest declares that, not this table.
    ("escapes", "row", "harness/selftest.toml", ""),
    # `make escape-rate` is the manifest's eleventh: it reads the lake's recorded selections and
    # their `land-suite` truth runs and answers with a row of numbers (NOT MEASURED included).
    ("escape-rate", "row", "harness/selftest.toml", ""),
)


def _witness_holds(kind: str, artefact: Path, needle: str) -> str:
    """`""` when the artefact still speaks for its number, else the sentence naming what is gone.
    A witness is believed only after it is read: a `make` target that was deleted, a module whose
    printed line was refactored away, or a manifest row that lost `expect = "row"` is a number no
    longer measured, and a table that kept demanding it would be a catalogue of fiction.
    """
    if not artefact.is_file():
        return f"the witness {artefact.name} is gone: nothing in this tree computes this number"
    text = artefact.read_text(encoding="utf-8", errors="replace")
    if kind == "row":
        try:
            rows = tomllib.loads(text).get("instrument", [])
        except tomllib.TOMLDecodeError as err:
            return f"{artefact.name} will not parse ({err}): its `row` claim is unreadable"
        for entry in rows if isinstance(rows, list) else []:
            valid = entry.get("valid") if isinstance(entry, dict) else None
            if (
                isinstance(entry, dict)
                and entry.get("name") == needle
                and isinstance(valid, dict)
                and valid.get("expect") == "row"
            ):
                return ""
        return f"{artefact.name} no longer declares `{needle}` as a `row` instrument"
    if needle not in text:
        return f"{artefact.name} no longer holds {needle!r}: the number it prints lost its owner"
    return ""


def witness_gaps(root: Path = ROOT) -> tuple[tuple[str, str], ...]:
    """Every place the witness table and the registry disagree, as `(name, sentence)`.
    Three shapes, one sentence each, and all three are the same defect -- a number whose deletion
    no wall would notice. A witness that no longer holds (its target was deleted, its pinned line
    was refactored away); a witnessed number with no registry row (a row was deleted, and the
    owner outside the registry still demands it); a registry row no witness declares (a number
    landed, and nothing but this file would miss it). Empty means the pair agrees.
    `root` is a parameter because a deletion has to be measurable in a temp copy of the artefacts:
    no test deletes a row from the tree the page is measuring.
    """
    registry = load_registry(root / "harness" / "parameter_proofs.toml")
    registered = {row.name for row in registry}
    gaps: list[tuple[str, str]] = []
    for name, kind, where, needle in WITNESSES:
        missing = _witness_holds(kind, root / where, name if kind == "row" else needle)
        if missing:
            gaps.append((name, missing))
        elif name not in registered:
            gaps.append(
                (
                    name,
                    f"{where} still declares this number and harness/parameter_proofs.toml "
                    f"registers no"
                    f" row for it: {len(registry)} row(s), none of them this name",
                )
            )
    witnessed = {one[0] for one in WITNESSES}
    for row in registry:
        if row.name not in witnessed:
            gaps.append(
                (
                    row.name,
                    "registered, and no witness outside harness/parameter_proofs.toml declares "
                    "it: name"
                    " the artefact that would miss it, or deleting this row would red nothing",
                )
            )
    return tuple(gaps)


def rows_to_run(only: str, registry: tuple[Row, ...]) -> tuple[Row, ...]:
    """The rows a run covers: every registered row, or the single one a builder named."""
    if not only:
        return registry
    chosen = tuple(row for row in registry if row.name == only)
    if not chosen:
        names = ", ".join(row.name for row in registry)
        raise ConfigError(f"--only {only!r}: no row of that name (registered: {names})")
    return chosen


def verdict(row: Row) -> Verdict:
    """Run one row's proof and say what the number did."""
    if row.unproved:
        return Verdict(row, NO_PROOF, row.unproved)
    proof = PROOFS.get(row.proof)
    if proof is None:
        return Verdict(row, RED, f"no function {row.proof!r} in PROOFS: the proof was deleted")
    try:
        return Verdict(row, PROVED, proof())
    except ProofFailed as err:
        return Verdict(row, RED, str(err))
    except Exception as err:  # a proof that crashed proves nothing: red, with the type named
        return Verdict(row, RED, f"{type(err).__name__}: {err}")


def row_verdict(row: Row, gaps: dict[str, str]) -> Verdict:
    """Run one row's proof -- or print the census red that outranks it.
    A registered number no witness outside the registry declares is red *before* its proof runs,
    because the proof passing says nothing about the one question this row has to answer: would
    deleting it be noticed? This is the check a lane meets at the moment it adds a number, in the
    command it already types (`make parameter-proofs ARGS="--only NAME"`), instead of at merge time
    with a manager writing the witness line by hand.
    """
    if row.name in gaps:
        return Verdict(row, RED, gaps[row.name])
    return verdict(row)


def census_verdict(name: str, why: str) -> Verdict:
    """A number a witness outside the registry still declares and no row registers: `no proof`.
    That is a deleted row, or one that never landed, and it is the shape that stayed silent on
    every wall for seven of the numbers until the table moved here.
    """
    return Verdict(
        Row(
            name=name,
            entry="harness/parameter_proofs.toml",
            command="",
            number="a number a witness outside this registry still declares",
            proves="",
            unproved=why,
        ),
        NO_PROOF,
        why,
    )


def render(verdicts: tuple[Verdict, ...]) -> str:
    """The page: one line per instrument, then the counts, then the gap this page cannot see."""
    marks = {PROVED: "✓", RED: "✗", NO_PROOF: "—"}
    width = max(len(v.row.name) for v in verdicts)
    lines = [
        f"{marks[v.state]} {v.row.name.ljust(width)}  {v.row.number}: {v.line}" for v in verdicts
    ]
    proved = sum(1 for v in verdicts if v.state == PROVED)
    red = sum(1 for v in verdicts if v.state == RED)
    missing = sum(1 for v in verdicts if v.state == NO_PROOF)
    lines.append(
        f"parameter proofs: {len(verdicts)} number(s) · {proved} proved · {red} red · "
        f"{missing} with no proof"
    )
    if missing:
        named = ", ".join(v.row.name for v in verdicts if v.state == NO_PROOF)
        lines.append(
            f"parameter proofs: NOT MEASURED — {missing} number(s) no input has moved: {named}"
        )
    lines.append(
        "parameter proofs: what this cannot see — whether a number is *right*, and one whose "
        "instrument"
        " is in neither WITNESSES, this registry, nor PROOFS: it is undeclared, so no wall can"
        " miss it until somebody names it in the table above"
    )
    return "\n".join(lines)


def exit_code(verdicts: tuple[Verdict, ...], *, census: bool) -> int:
    """Red first, then the honest absence: a red proof is a defect, a missing one is no evidence."""
    if any(v.state == RED for v in verdicts):
        return 1
    if census and any(v.state == NO_PROOF for v in verdicts):
        return 2
    return 0


USAGE = "usage: parameter_proofs.py [--only NAME]"


def main(argv: list[str]) -> int:
    """Print the page. `--only NAME` runs one row's proof, for a builder checking its own seam.

    No `--list`: a census that does not run the proofs would print `proved` for a row nobody ran,
    and a page that reports a green it did not earn is the failure this whole module answers.

    An unknown argument is a refusal, not a shrug: a typo'd `--none` that printed the census and
    exited 0 would read as "every number moved" to whoever ran it.
    """
    only = ""
    rest = list(argv)
    if "--only" in rest:
        at = rest.index("--only")
        if at + 1 >= len(rest):
            print(
                f"parameter-proofs: --only needs a row name - nothing measured\n{USAGE}",
                file=sys.stderr,
            )
            return 2
        only = rest[at + 1]
        del rest[at : at + 2]
    if rest:
        print(
            f"parameter-proofs: no such argument {rest} - nothing measured\n{USAGE}",
            file=sys.stderr,
        )
        return 2
    try:
        registry = load_registry()
        gaps = dict(witness_gaps())
        chosen = rows_to_run(only, registry)
        unregistered = tuple(
            row for row in derived_numbers() if row.command not in {r.command for r in registry}
        )
    except ConfigError as err:
        print(f"parameter-proofs: CONFIG — {err}", file=sys.stderr)
        return 2
    registered = {row.name for row in registry}
    verdicts = tuple(row_verdict(row, gaps) for row in chosen)
    if not only:
        # A witnessed number whose row is gone: the registry says nothing and the second owner
        # outside it still does. Appended, never merged into a row's verdict -- there is no row.
        verdicts += tuple(
            census_verdict(name, why) for name, why in gaps.items() if name not in registered
        )
        verdicts += tuple(Verdict(row, NO_PROOF, row.unproved) for row in unregistered)
    print(render(verdicts))
    code = exit_code(verdicts, census=not only)
    print(f"parameter-proofs: exit {code} — {LEGEND}", file=sys.stderr)
    return code


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
