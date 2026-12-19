"""The answer: the facts a verdict rests on, and the one rule set that reads them.

`decide` is a pure function of the facts its gatherers hand it, and that is the whole
design. A verdict that could consult the clock, the tree or the suite would be untestable
exactly where it matters -- in the rules that decide whether *absence* of evidence counts
as a pass -- so every fact arrives with its provenance beside it and nothing is read here.

The three states exist because two would lie:

    SAFE      every required gate produced evidence, and this change introduced nothing
    NOT SAFE  this change introduced a failure, or a recorded run measured a module and
              skipped its owner tests; the first one is named
    UNKNOWN   something that could have answered was not measured, so nothing may claim
              the change is safe

A gate that did not run, a suite run that covered part of the tree, a changed file outside
every scope, a red with no base run to attribute it, and a gate whose output could not be
read all say UNKNOWN. So does a module no run in the lake recorded evidence for: absence is
unmeasurable, never unsafe (ADR-0194), so it names the gap and the one command that fills it.
A block requires evidence that something is wrong, and a gate that ran vacuous ("nothing
changed, so nothing was checked") is reported rather than answered: it measured nothing
because there was nothing in its scope. An introduced failure outranks every one of them:
a red is a red.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass

import explain_gates  # pyrefly: ignore[missing-import] - scripts/ is not on pyrefly's search path

#: The gates this verdict must hear from before it can say SAFE. Everything else in the
#: catalogue is disclosed as not run (`not_run`) and is never silently assumed green.
REQUIRED: tuple[str, ...] = ("verify-static", "check-sizes", "verify-fast")


def executed(path: str, tested: Iterable[str]) -> bool:
    """Whether a test path has a row in the lake: the path, or its tail.

    The lake records a Vitest node's path without the `frontend/` prefix
    (`src/lib/paper/sources.test.ts`) while the tree has `frontend/src/...`, so an exact join
    would report every frontend test as unexecuted. Match the path or its tail — the same rule
    `make who` prints, and both call this one function so the two answers cannot drift.
    """
    return any(path == one or path.endswith("/" + one) for one in tested)


@dataclass(frozen=True)
class Ran:
    """One gate that produced evidence: the command, its exit, and what it said.

    `vacuous` is a green that measured nothing ("nothing changed, so nothing was
    checked"); `explained` is false when the gate exited non-zero for a reason the
    gatherer could not name; `covered`/`expected` are a suite run's test-file coverage.
    """

    gate: str
    command: str
    code: int
    detail: str
    vacuous: bool = False
    explained: bool = True
    covered: int | None = None
    expected: int | None = None


@dataclass(frozen=True)
class Missing:
    """A required gate with no usable evidence, and the command that would produce it."""

    gate: str
    command: str
    why: str


@dataclass(frozen=True)
class Red:
    """A failure: what kind, where, the premise it relied on, and who said so."""

    name: str
    gate: str
    detail: str = ""
    fix: str = ""
    command: str = ""


@dataclass(frozen=True)
class Found:
    """One thing a gate named, and the command whose output named it."""

    one: str
    command: str
    note: str = ""


@dataclass(frozen=True)
class Escalated:
    """A changed path the declared list says this gate cannot judge, and who judges instead.

    The list is a review artefact (`scripts/escalation_paths.json`), not a heuristic: a path
    landing on it means the evidence question has no answer here, so the honest reply is the
    name of the gate that does have one. `reason` is the file's own sentence, never ours.
    """

    path: str
    family: str
    reason: str


@dataclass(frozen=True)
class Gap:
    """One module this change touched, and the executed evidence it has (none, or some).

    `owners` empty is a different failure from `owners` present and none executed: nothing
    *could* run, against nothing *did* run. The first needs a test written, the second needs
    one run, and the remedy line says which — a gap whose remedy is unnamed is a wall.

    `run_recorded` is the fact that separates a hole from an absence (ADR-0194): true when a
    run in the lake measured content equal to HEAD for this module, so its missing owner
    evidence is a hole in *this change's* measurement; false when no run measured it at all,
    which is unmeasurable and never unsafe. Only a hole may block.
    """

    module: str
    owners: tuple[str, ...] = ()
    executed: tuple[str, ...] = ()
    run_recorded: bool = False

    def detail(self) -> str:
        if not self.owners:
            return "no test names it"
        return f"{len(self.executed)} of {len(self.owners)} owner test(s) executed"

    def blocks(self) -> bool:
        """Whether this gap is evidence something is wrong, or only an absence.

        One way to be evidence: an owner test exists and a run that measured this module's
        content did not execute it (a hole in this change's measurement). A module no test
        names cannot block either — nothing could run, and a naming gap is a defect in the
        test tree, not in this change (ADR-0194).
        """
        return bool(self.owners) and self.run_recorded

    def unmeasured_reason(self) -> str:
        """Why this gap cannot speak: the sentence the UNKNOWN answer carries."""
        if not self.owners:
            return "no test names it, so nothing could run"
        return f"{self.detail()} and no run recorded for this content"

    def remedy(self) -> str:
        """The one command (or act) that produces the evidence this gap lacks."""
        if not self.owners:
            return "write a test that names it"
        return NO_EVIDENCE_REMEDY


@dataclass(frozen=True)
class Basis:
    """Everything the verdict is allowed to know: facts, each with its provenance."""

    base: str
    base_sha: str
    head_sha: str
    ran: tuple[Ran, ...]
    missing: tuple[Missing, ...]
    introduced: tuple[Red, ...]
    at_base: tuple[Red, ...]
    fixed: tuple[Found, ...]
    unattributed: tuple[Red, ...]
    outside_scope: tuple[Found, ...]
    debt: tuple[Found, ...]
    gaps: tuple[Gap, ...] = ()
    escalated: tuple[Escalated, ...] = ()
    branch: str = ""
    changed: tuple[str, ...] = ()
    base_why: str = ""
    memory: tuple[Found, ...] = ()
    unmeasured: tuple[Found, ...] = ()
    optional: tuple[Ran, ...] = ()


#: The one command that produces the evidence a gap asks for. It is the observed cut, so the
#: run it makes is a lake row at this sha -- the gate's own input, produced by the gate's own tool.
NO_EVIDENCE_REMEDY = "make test-visible"


@dataclass(frozen=True)
class Verdict:
    """The answer and the one line that carries it."""

    state: str  # "SAFE" | "NOT SAFE" | "UNKNOWN"
    reason: str = ""

    def line(self) -> str:
        if self.state == "SAFE":
            return "VERDICT: SAFE TO MERGE" + (f"  ({self.reason})" if self.reason else "")
        return f"VERDICT: {self.state}: {self.reason}"


def decide(basis: Basis) -> Verdict:
    """The answer, from the facts alone: a red first, then every way of not knowing.

    The order is the contract, and each step is a measured fact, never a judgement:

    1. an introduced failure -- a red is an answer, so it outranks even escalation;
    2. a red nobody can attribute (no run at base): the one case a base run is needed for;
    3. a changed file outside every scope: no run, however complete, could measure it;
    4. **escalated**: the declared list says this gate cannot answer, so it names the gate
       that can (`run verify-fast`) instead of pretending coverage is enough;
    5. **gaps that block**: a module whose content a run measured and whose owner tests did
       not execute -- evidence this change was not measured where it was measured before;
    6. a gate that exited non-zero for a reason no reader could name;
    7. a required gate with no evidence at all;
    8. **gaps that do not block**: a module nothing recorded evidence for. Absence is
       unmeasurable, never unsafe (ADR-0194), so it says UNKNOWN and names the remedy.

    Vacuity is not one of those steps. A gate that measured nothing because nothing in its
    scope changed ("nothing changed, so nothing was checked") is *reported* -- in `WHAT RAN`,
    marked `VACUOUS`, and in a SAFE answer's first line -- and inherits the answer the rest of
    the basis produced. It may not manufacture a block: that clause came first, so a change
    touching no size-measured file could never be SAFE, in any tree, with any amount of
    evidence (ADR-0194; measured on 5 of main's 20 newest revisions).

    Everything below 1 is UNKNOWN or a named gap, never SAFE: evidence that measures nothing
    cannot be counted as a pass just because nothing in it failed. The suite-wide coverage
    fraction (`Ran.covered/expected`) is *reported*, not decided on: the bar is the modules
    this change touched, because demanding the whole suite is what blocked six lanes on
    somebody else's reds (14 Dec).
    """
    head = basis.head_sha[:8]
    if basis.introduced:
        first = sorted(basis.introduced, key=lambda red: (red.name, red.gate))[0]
        return Verdict("NOT SAFE", f"{first.gate} in {first.name}")
    if basis.unattributed:
        first = sorted(basis.unattributed, key=lambda red: (red.name, red.gate))[0]
        return Verdict(
            "UNKNOWN",
            f"{len(basis.unattributed)} red(s) at {head} and no run at {base_label(basis)} to say"
            f" whose they are: {first.name}",
        )
    if basis.outside_scope:
        first = sorted(basis.outside_scope, key=lambda found: found.one)[0]
        return Verdict(
            "UNKNOWN",
            f"{len(basis.outside_scope)} changed file(s) outside every scope, so unmeasured:"
            f" {first.one}",
        )
    if basis.escalated:
        first = sorted(basis.escalated, key=lambda one: (one.path, one.family))[0]
        return Verdict("UNKNOWN", f"escalated: {first.path} — run verify-fast")
    blocking = sorted((gap for gap in basis.gaps if gap.blocks()), key=lambda gap: gap.module)
    if blocking:
        first = blocking[0]
        rest = f" (+{len(blocking) - 1} more)" if len(blocking) > 1 else ""
        return Verdict(
            "NOT SAFE", f"no executed evidence for {first.module}: {first.detail()}{rest}"
        )
    for one in basis.ran:
        if one.code and not one.explained:
            return Verdict(
                "UNKNOWN",
                f"{one.gate} exited {one.code} and this verdict could not say why: {one.detail}",
            )
    if basis.missing:
        first = sorted(basis.missing, key=lambda miss: miss.gate)[0]
        return Verdict("UNKNOWN", f"{first.gate}: {first.why}")
    unmeasured = sorted((gap for gap in basis.gaps if not gap.blocks()), key=lambda gap: gap.module)
    if unmeasured:
        first = unmeasured[0]
        rest = f" (+{len(unmeasured) - 1} more)" if len(unmeasured) > 1 else ""
        return Verdict(
            "UNKNOWN", f"{first.module}: {first.unmeasured_reason()}{rest} -> {first.remedy()}"
        )
    return Verdict("SAFE", _vacuous_note(basis))


def _vacuous_note(basis: Basis) -> str:
    """The gates that measured nothing, in one clause, for a SAFE answer to carry.

    Silence is not the same as a pass, so a SAFE that rests partly on a gate with nothing in
    its scope says so on its own first line rather than in a body a reader skims.
    """
    quiet = [one.gate for one in basis.ran if one.vacuous]
    if not quiet:
        return ""
    return f"nothing in scope to check: {', '.join(quiet)} measured nothing"


def measured(basis: Basis) -> set[str]:
    """The catalogue gates this basis actually heard from, by id."""
    return {one.gate for one in (*basis.ran, *basis.optional)}


def not_run(basis: Basis) -> tuple[explain_gates.Gate, ...]:
    """Every gate that could be red and was not measured here, from the one catalogue.

    Nothing is omitted and nothing is assumed: a gate missing from this list is a gate
    with evidence above. `tool` entries are not gates, and a gate listed under EVIDENCE
    MISSING is disclosed there instead of twice.
    """
    heard = measured(basis) | {miss.gate for miss in basis.missing}
    return tuple(
        gate for gate in explain_gates.GATES if gate.kind != "tool" and gate.id not in heard
    )


#: Items printed per section before "… and N more". The count is always stated, and the
#: command that lists them all is in the section header: a cap, never an omission.
MAX_SHOWN = 12

#: How much of a gate's own sentence is quoted before it stops earning its line.
DETAIL_CHARS = 150


def _header(title: str, commands: set[str]) -> str:
    """The section's provenance: one command when they agree, none when each says its own."""
    if len(commands) == 1:
        return f"{title}  — from {commands.pop()}"
    return title


def _tail(total: int) -> list[str]:
    if total <= MAX_SHOWN:
        return []
    return [f"  … and {total - MAX_SHOWN} more (the command above lists them all)"]


def _found(items: tuple[Found, ...]) -> list[str]:
    """One line per named thing, with the command in the header when they share one."""
    commands = {item.command for item in items if item.command}
    lines: list[str] = []
    for item in items[:MAX_SHOWN]:
        lines.append(f"  {item.one}" + (f"  [{item.note}]" if item.note else ""))
        if len(commands) > 1 and item.command:
            lines.append(f"      from  {item.command}")
    return lines + _tail(len(items))


def _reds(items: tuple[Red, ...]) -> list[str]:
    commands = {red.command for red in items if red.command}
    lines: list[str] = []
    for red in items[:MAX_SHOWN]:
        lines.append(f"  {red.gate}  {red.name}")
        if red.detail:
            lines.append(f"      premise  {red.detail[:DETAIL_CHARS]}")
        if red.fix:
            lines.append(f"      fix      {red.fix}")
        if len(commands) > 1 and red.command:
            lines.append(f"      from  {red.command}")
    return lines + _tail(len(items))


def base_label(basis: Basis) -> str:
    """The base as a reader should see it, once: `ref (sha8)`, or the sha8 when it *is* a sha.

    A lane's base is the commit it claimed at, so `base` holds 40 characters there and printing
    both would spell the same commit twice; the first line already carries it.
    """
    if basis.base == basis.base_sha:
        return basis.base_sha[:8]
    return f"{basis.base} ({basis.base_sha[:8]})"


def first_line(said: Verdict, basis: Basis) -> str:
    """The verdict and the base it was measured against, in one line.

    A count without its base is the defect this gate exists to catch: 646 changed files read as a
    catastrophe against `origin/main` and as one lane's work against the sha it claimed at, and
    the number alone cannot tell a reader which one it holds. So the base is never omitted --
    `base <sha8> (<why>)` rides beside every state, and an older caller that supplies no why still
    gets its sha.
    """
    why = f" ({basis.base_why})" if basis.base_why else ""
    return f"{said.line()}   base {basis.base_sha[:8]}{why}"


def render(said: Verdict, basis: Basis) -> str:
    """The block: the answer on the first line, then every fact the answer rests on."""
    where = f"BASE  {base_label(basis)} -> HEAD {basis.head_sha[:8]}"
    if basis.branch:
        where += f"  {basis.branch}"
    out = [
        first_line(said, basis),
        "",
        where + f"  {len(basis.changed)} file(s) changed",
        "",
        "WHAT RAN",
    ]
    if not basis.ran:
        out.append("  nothing: no gate produced evidence here")
    for one in basis.ran:
        mark = "  VACUOUS" if one.vacuous else ("" if one.explained else "  UNEXPLAINED")
        out.append(f"  {one.gate:<14} exit {one.code}  {one.detail}{mark}")
        out.append(f"      from  {one.command}")
    for one in basis.optional:
        out.append(f"  {one.gate:<14} exit {one.code}  {one.detail}")
        out.append(f"      from  {one.command}  (optional: not part of the merge bar)")

    if basis.missing:
        out += ["", "EVIDENCE MISSING (this is why the verdict is not SAFE)"]
        for miss in basis.missing:
            out.append(f"  {miss.gate:<16} {miss.why}")
            out.append(f"      would come from  {miss.command}")

    if basis.gaps:
        # One line per module, because a lane acts on a module. The remedy is printed beside the
        # finding: the same tool produces the row this gate reads, so the gap is one command away.
        # A gap that cannot block says so, because a reader who cannot tell absence from a fault
        # treats every line here as a red (ADR-0194).
        out += [
            "",
            f"NO EVIDENCE FOR ({len(basis.gaps)} module(s) this change touched, one command each)",
        ]
        for gap in sorted(basis.gaps, key=lambda one: one.module)[:MAX_SHOWN]:
            out.append(f"  {gap.module}  {gap.detail()}  ->  {gap.remedy()}")
            if not gap.blocks():
                out.append(f"      not a block: {gap.unmeasured_reason()} (ADR-0194)")
        out += (
            [
                f"  … and {len(basis.gaps) - MAX_SHOWN} more module(s); {NO_EVIDENCE_REMEDY}"
                " measures every one of them"
            ]
            if len(basis.gaps) > MAX_SHOWN
            else []
        )

    if basis.escalated:
        out += ["", "ESCALATED BY THE DECLARED LIST (this gate cannot answer here)"]
        for one in sorted(basis.escalated, key=lambda one: (one.family, one.path)):
            out.append(f"  {one.path}  [{one.family}]  ->  make verify-fast")
            if one.reason:
                out.append(f"      why: {one.reason}")

    unmeasured = not_run(basis)
    out += [
        "",
        f"NOT RUN (named, never omitted): {len(unmeasured)} gate(s). This verdict is silent"
        " about every one of them.",
    ]
    out += [f"  {gate.id:<22} {gate.reproduce}" for gate in unmeasured]

    sections = (
        (
            "INTRODUCED BY THIS CHANGE (blocking)",
            _reds(basis.introduced),
            {red.command for red in basis.introduced if red.command},
        ),
        (
            "RED AT THIS SHA, WITH NO BASE RUN TO ATTRIBUTE IT",
            _reds(basis.unattributed),
            {red.command for red in basis.unattributed if red.command},
        ),
        (
            "ALREADY RED AT BASE (this change did not do this; not blocking)",
            _reds(basis.at_base),
            {red.command for red in basis.at_base if red.command},
        ),
        (
            "FIXED BY THIS CHANGE",
            _found(basis.fixed),
            {item.command for item in basis.fixed if item.command},
        ),
        (
            "OUTSIDE EVERY SCOPE (unmeasured, so not safe)",
            _found(basis.outside_scope),
            {item.command for item in basis.outside_scope if item.command},
        ),
        (
            "NAMED DEBT (written down, not absorbed)",
            _found(basis.debt),
            {item.command for item in basis.debt if item.command},
        ),
        (
            "MEMORY AT THIS SHA (largest single process, not the tree)",
            _found(basis.memory),
            {item.command for item in basis.memory if item.command},
        ),
        (
            "UNMEASURED (the per-test alarm took it: the machine, not the code)",
            _found(basis.unmeasured),
            {item.command for item in basis.unmeasured if item.command},
        ),
    )
    for title, body_lines, commands in sections:
        if body_lines:
            out += ["", _header(title, set(commands)), *body_lines]
    return "\n".join(out) + "\n"


def as_json(said: Verdict, basis: Basis) -> str:
    """The same facts for a machine reader: every item keeps its own command."""
    payload = {
        "verdict": {"state": said.state, "reason": said.reason, "line": first_line(said, basis)},
        "basis": {
            **asdict(basis),
            "not_run": [gate.id for gate in not_run(basis)],
            "required": list(REQUIRED),
        },
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"
