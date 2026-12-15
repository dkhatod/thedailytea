"""`tip-audit`: do the four walls' certificates still hold at *this* sha, or only at theirs?

Night of 15 Dec: a blind review ran the four validation walls at the tip and returned **reject** on
two of them. Every finding had one shape. `make sabotage` was 25/26 at its own commit and 20/26 at
the tip; `make knob-proofs` was 12/12 and read 10 proved / 2 red / 1 no proof, because a
`scenarios` registry row landed after it; two mutation **anchors silently stopped matching** when
other lanes refactored the lines they point at, and a mutation that stops matching says
`INEFFECTIVE` only on a full forty-second run, which nothing was watching. `sabotage` printed
`0/15 instrument(s) with a knob proof` because `KNOB_PROOFS = {}` was never wired, while the
sibling wall proved twelve in the same tree. And the owner was told all four numbers as current.

None of that needed a human. It needed a tool that reads what the walls already emit and asks
whether the four of them still describe the same tree. This is that tool, and it is deliberately
cheap: **no proof is re-run** (the mutation wall costs 40 s and this costs 0.2 s), because every
defect above is visible in files the walls read.

Four checks, one verdict each -- red means a certificate in somebody's report is not true here:

- **anchor** -- a catalogue entry whose `find` no longer occurs in its target proves nothing about
  its guard. `INEFFECTIVE` is the mutation engine's own word for it and it costs a full run to
  learn; a substring test costs nothing. This is the check that would have caught both dead
  anchors the night they died.
- **census** -- every number a *witness* outside the registry declares (`knob_proofs.WITNESSES`:
  a `make` target that prints it, an `[[instrument]]` row in `harness/selftest.toml` whose answer
  is a `row`, or the test that pins it) must have a row in `harness/knob_proofs.toml`, and every
  row must have a witness. The table and the check are `knob_proofs`' -- this audit reads them,
  and so does `make knob-proofs` -- so neither keeps a second opinion. Neither side is derived
  from the other, and a witness is read before it is believed: the set was once derived from one
  file that declared six of the thirteen numbers, so on 15 Dec deleting any of the other seven
  left both sides of the comparison green. What it cannot see: a number whose instrument is in
  neither `WITNESSES`, the registry, nor `PROOFS` -- nothing in the tree declares it, so no wall
  can miss it until somebody names it in the table.
- **agree** -- a wall may only name an instrument the catalogue has, and every wall's
  "instruments with a knob proof" must be the *same* count, because they all read one file. This
  is the check that would have caught `0/15` beside the sibling wall's twelve.
- **shared** -- one number read by more than one wall must come from one owner. The spawn counter
  is the exemplar (the wall, the knob proof and the scenario corpus all read it), so the table is
  data: a second shared instrument is a line here, not a new procedure.

**One line per wall: `wall · number · sha`** -- the metrology point of the review, and the shape
the repo already has (`expires` in `evidence/reds.jsonl`, the claim base in
`scripts/static_changed.py`). `sha` is the tree the reading was taken at, not the revision
somebody ran it at, so a reader can see that the last green claimed in a report predates a change
to the thing the wall measures. A wall whose input set has moved since that reading is `STALE`:
whatever its last green said, it was true at its own sha.

**The certificate is data, and the merge refuses it (`--require-tip`).** A wall's input set is a
number -- `git ls-tree` of the wall's own paths -- and `--record` writes it, with the sha it was
read at, to `scripts/tip_stamps.json`. The comparison is then two numbers, not two runs. Why a
file: the audit could always *print* `STALE`, and a printed warning is what a manager scrolls
past; on the night of 15 Dec four walls were quoted as current for three hours while each was
green at its own sha. Why `--record` and not a run stamp: nothing in this tree records when a
wall last ran, so the only honest certificate is one a reader signs after reading -- and a signed
one is a diff a reviewer sees, unlike a run nobody re-read. The refusal names the wall, the sha
its reading was taken at, and `HEAD`.

Exit 1 on any red, 0 when the four walls describe one tree (and, with `--require-tip`, when no
certificate is older than `HEAD`).
"""

from __future__ import annotations

import hashlib
import json
import sys
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import knob_proofs  # noqa: E402  # pyrefly: ignore[missing-import]
import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_inputs  # noqa: E402  # pyrefly: ignore[missing-import]


class Wall(NamedTuple):
    """One wall: its name, the number it prints, the inputs a human declared, and its command.

    `declared` is the table a reader argues with -- "which files can make this number wrong" is a
    judgement, not a fact a program can have -- and `command` is the other half, which
    `tip_inputs.wall_inputs` derives the rest of the set from. Both, never one: the derivation was
    written against `knob-proofs` and is blind on `parity` and `scenarios`, so substituting it for
    this table loses five of the fifteen declared inputs and a red wall keeps a green stamp. The
    measured four-wall table is in `scripts/tip_inputs.py`.
    """

    name: str
    number: str
    declared: tuple[str, ...]
    command: str


#: What each wall *is*, the files that invalidate its certificate, and the command it runs. Data,
#: one row per wall, because "which files can make this number wrong" is a choice a reader must be
#: able to argue with -- and because a wall that is not in this table is a wall nobody audits.
WALLS: tuple[Wall, ...] = (
    Wall(
        "sabotage",
        "guards that bit",
        (
            "scripts/sabotage.py",
            "scripts/sabotage_catalogue.py",
            "scripts/sabotage_catalogue_gates.py",
            "scripts/sabotage_discovery.py",
            "scripts/sabotage_selftest.py",
            "harness/selftest.toml",
        ),
        "make sabotage",
    ),
    Wall(
        # Both proof modules and the registry: a stamp that watched only
        # `knob_proofs.py` read older than the tree, because the proofs it runs live one
        # file over and a commit can move a proof without touching the page.
        "knob-proofs",
        "numbers a lane acts on",
        (
            "scripts/knob_proofs.py",
            "scripts/knob_inputs.py",
            "scripts/knob_inputs_pages.py",
            "harness/knob_proofs.toml",
        ),
        "make knob-proofs",
    ),
    Wall(
        # The corpus *and* the instruments it judges: a change to a counter is a change to
        # the number this wall certifies, so it has to move the stamp.
        "scenarios",
        "cases per instrument",
        ("harness/scenarios/", "harness/bin/tdt_test_visibility/"),
        "make scenarios",
    ),
    Wall(
        "parity",
        "make targets · instruments",
        (
            "harness/tests/test_selftest.py",
            "harness/tests/test_primitive_duplication.py",
            "Makefile",
            "harness/selftest.toml",
            "scripts/explain_gates.py",
            "scripts/explain_provenance.py",
            "scripts/explain_non_gates.py",
        ),
        "uv run pytest harness/tests/test_selftest.py "
        "harness/tests/test_primitive_duplication.py -q",
    ),
)

#: One number, one owner, several walls. `(instrument, owner module, counter, key, walls that read
#: it)` -- the audit calls the owner once and compares what each named wall believes.
SHARED: tuple[tuple[str, str, str, str, tuple[str, ...]], ...] = (
    (
        "spawn counter",
        "harness/tests/test_primitive_duplication.py",
        "outside_counts",
        "harness",
        ("sabotage", "knob-proofs", "scenarios"),
    ),
)

RED = "RED"
OK = "ok"

#: Where each wall's certificate lives: `{wall: {sha, inputs}}`. Data, beside the catalogues it
#: names, because a certificate a reviewer cannot read in a diff is not a claim anyone can audit.
STAMPS = ROOT / "scripts" / "tip_stamps.json"

#: How to re-read a wall, so the refusal prints the command that clears it -- and, one table, two
#: readers, so the refresh runs exactly the line the refusal names. A lane never retypes a recipe.
READ = {
    "sabotage": "make sabotage",
    "knob-proofs": "make knob-proofs",
    "scenarios": "make scenarios",
    # The wall certifies that the Makefile, selftest.toml and the explain tables agree — which is what
    # these three test files assert, in 8 s. `make verify-fast` was the old reading, and no lane may run
    # it (the protocol forbids it), so a Makefile edit left the certificate unclearable by rule. The
    # reading must be a command the lane that moved the input is allowed to run (measured 15 Dec).
    "parity": (
        "uv run pytest scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py "
        "harness/tests/test_primitive_duplication.py -q"
    ),
}

#: What one wall's command may spend before it is a hang rather than a read. The harness's own caps
#: are 500/900 s (`docs/harness/CAPACITY.md`), and a wall that outlives this is a finding, never a
#: refresh: the cap exists so a wedged command cannot freeze the lane that typed the remedy.
RUN_CAP = 900.0


@dataclass
class Finding:
    """One check's verdict: the check, its subject, and the sentence a reader acts on."""

    check: str
    subject: str
    state: str = OK
    why: str = ""


@dataclass
class Audit:
    findings: list[Finding] = field(default_factory=list)
    walls: list[tuple[str, str, str, str]] = field(default_factory=list)  # wall, number, sha, state

    def red(self, check: str, subject: str, why: str) -> None:
        self.findings.append(Finding(check, subject, RED, why))

    def ok(self, check: str, subject: str) -> None:
        self.findings.append(Finding(check, subject))

    @property
    def failures(self) -> list[Finding]:
        return [one for one in self.findings if one.state == RED]


def git(*args: str, root: Path = ROOT) -> str:
    """One git question through the repo's one subprocess seam; empty when git cannot answer."""
    done = sabotage.proc.run(("git", *args), cwd=root)
    return done.stdout.strip() if done.code == 0 else ""


def tree_condition(root: Path = ROOT) -> str:
    """`clean` or `dirty`: the ambient condition this audit measured under.

    A mutation wall edits a file and restores it, so an audit read *during* one sees an anchor
    that is not there and would name a dead row that is alive. That is not hypothetical: it
    happened to this instrument on its own author, and the red said `INEFFECTIVE` about a guard
    whose anchor was intact at HEAD. A measurement carries its conditions, so this one does.
    """
    return "dirty" if git("status", "--porcelain", root=root) else "clean"


def _catalogue() -> tuple[list, dict[str, str], tuple[str, ...]]:
    entries, unprovable, globs = sabotage._catalogue()
    return entries, dict(unprovable), tuple(globs)


# --- anchor: a mutation whose anchor moved proves nothing --------------------------------
def anchors(audit: Audit, root: Path = ROOT) -> None:
    """Every catalogue entry's anchor must still occur in its target.

    `INEFFECTIVE` is the engine's word for a stale anchor and it costs a full mutation run to
    reach. The predicate is `sabotage._touches`, so this check cannot drift from the engine's own
    answer: it is the same function, called without mutating anything.
    """
    entries, _, _ = _catalogue()
    # Read once: the flag is about the tree the whole check just read, not about each row.
    in_flight = (
        " -- and the tree is DIRTY, so a mutation wall may be holding its own edit: re-run quiet"
        if tree_condition(root) == "dirty"
        else ""
    )
    for entry in entries:
        if sabotage._touches(root, entry):
            audit.ok("anchor", entry.name)
        else:
            audit.red(
                "anchor",
                entry.name,
                f"the anchor does not occur in {entry.target}: "
                f"this row proves nothing (INEFFECTIVE){in_flight}",
            )


# --- census: the denominator is a witness per number, and one owner holds the table ----------
#: The table is `knob_proofs.WITNESSES` and the check is `knob_proofs.witness_gaps`; this audit
#: reads both, and so does the wall a lane types when it adds a number (`make knob-proofs`, whose
#: `--only NAME` form reds on the row being added). The table used to live *here*, and the page
#: beside it derived its denominator from `harness/selftest.toml`'s six `row` instruments -- so
#: seven of the numbers were loud in this audit and silent in the wall a lane actually ran, which
#: is the wall that has to catch a deletion. One owner, two readers, and the direction is down:
#: this module already imports `knob_proofs` for `load_registry`, and a page lanes run must not
#: depend on the audit that grades it.
def census(audit: Audit, root: Path = ROOT) -> None:
    """Every witnessed number must have a registry row, and every row a witness.

    The pair is the check: a deletion reds *by name* because the witness outside the registry still
    demands the row, and a row added without naming where its number is printed reds because
    nothing else in the tree would miss it. Neither side is derived from the other, and the
    sentences are `witness_gaps`' own: a second wording here would be a second owner of the same
    fact, and the two would disagree the first time one of them changed.
    """
    registry = knob_proofs.load_registry(root / "harness" / "knob_proofs.toml")
    gaps = dict(knob_proofs.witness_gaps(root))
    names = [one[0] for one in knob_proofs.WITNESSES]
    names += [row.name for row in registry if row.name not in set(names)]
    for name in names:
        if name in gaps:
            audit.red("census", name, gaps[name])
        else:
            audit.ok("census", name)
    # The second, independent denominator: the proofs are *code*, so a deleted row orphans the
    # function it used to run. This is what catches a row whose witness is not in the table yet --
    # a number landed by another lane in the same minute -- without asking the table to be right
    # first. No uniqueness: one proof may legitimately move two numbers.
    orphans = sorted(set(knob_proofs.PROOFS) - {row.proof for row in registry})
    if orphans:
        audit.red(
            "census",
            "proof coverage",
            f"{len(orphans)} proof function(s) run by no registered row: {', '.join(orphans)}"
            " -- a row was deleted, or a proof was written for a number nobody registered",
        )
    else:
        audit.ok("census", "proof coverage")


# --- agree: one file decides how many instruments have a proof --------------------------
def instrument_counts() -> tuple[int, int]:
    """`(with a knob proof, in the catalogue)`, both read from the owners, neither from a wall."""
    catalogue = {
        entry.get("name")
        for entry in _selftest_rows()
        if isinstance(entry, dict) and entry.get("name")
    }
    proved = {row.name for row in knob_proofs.load_registry() if row.proof} & catalogue
    return len(proved), len(catalogue)


def _selftest_rows() -> list:
    raw = tomllib.loads((ROOT / "harness" / "selftest.toml").read_text(encoding="utf-8"))
    rows = raw.get("instrument", [])
    return list(rows) if isinstance(rows, list) else []


def agree(audit: Audit, root: Path = ROOT) -> None:
    """The walls must not disagree about one instrument, and `0/15` beside twelve is a lie.

    The sabotage coverage line is read out of its own `Coverage` construction, not from a run: its
    numerator has to be the catalogue's instruments that carry a knob proof, and its denominator the
    catalogue's own count. `KNOB_PROOFS = {}` made that numerator a constant zero while the sibling
    wall proved twelve in the same tree, and the owner was told the zero.
    """
    entries, unprovable, globs = _catalogue()
    in_catalogue = {name for name in (e.get("name") for e in _selftest_rows()) if name}
    with_proof, total = instrument_counts()
    claimed = sabotage.coverage_knob_proofs(root)
    if claimed != with_proof:
        audit.red(
            "agree",
            "sabotage coverage",
            f"sabotage prints {claimed} instrument(s) with a knob proof; the registry"
            f" and the catalogue say {with_proof} of {total}",
        )
    else:
        audit.ok("agree", "sabotage coverage")
    # The catalogue's *own* instruments are the only denominator this check may use: the registry
    # legitimately proves numbers for pytest instruments that are not selftest rows (`check-sizes`,
    # `spawn-pins`, `impact-fan-in`), and reding those would be the audit inventing a second
    # catalogue -- the exact failure the coverage number committed.
    unregistered = sorted({row.name for row in knob_proofs.load_registry()} - in_catalogue)
    beyond = f"{len(unregistered)} registry row(s) beyond the catalogue"
    audit.ok("agree", f"{beyond}: {', '.join(unregistered) or 'none'}")
    del entries, unprovable, globs


# --- shared: one number, one owner, three readers ---------------------------------------
def shared(audit: Audit, root: Path = ROOT) -> None:
    """A number two walls read must come from one owner, and the owner must agree with its pin.

    Tonight the spawn counter was red in the wall, red in the knob proof, and read by the scenario
    corpus, and nothing compared them. The rows are data (`SHARED`).
    """
    import importlib.util

    for instrument, owner, counter, key, walls in SHARED:
        path = root / owner
        if not path.is_file():
            audit.red("shared", instrument, f"the owner {owner} is gone: nothing measures this")
            continue
        spec = importlib.util.spec_from_file_location(f"_audit_{instrument}", path)
        if spec is None or spec.loader is None:
            audit.red("shared", instrument, f"cannot read the owner {owner}")
            continue
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        real = getattr(module, counter, None)
        if real is None:
            audit.red("shared", instrument, f"{owner} has no {counter}(): no owner for the number")
            continue
        counted = real().get(key)
        pinned = getattr(module, "OUTSIDE_PINS", {}).get(key)
        if counted == pinned:
            audit.ok("shared", instrument)
        else:
            audit.red(
                "shared",
                instrument,
                f"{len(walls)} wall(s) read {instrument}: {owner} counts {counted} against a pin "
                f"of {pinned}, so {', '.join(walls)} cannot all be right",
            )


# --- the sha a wall's number is true at -------------------------------------------------
def inputs_digest(paths: tuple[str, ...], root: Path = ROOT) -> str:
    """The wall's input set as one number: `git ls-tree` of exactly those paths at `HEAD`.

    Tree objects, not history: it answers in a depth-1 clone, and a revert to the same bytes is
    honestly the same input. Empty when those paths are not in this tree at all, which is never
    a certificate -- a wall whose subject has gone cannot be `ok`.
    """
    listing = git("ls-tree", "-r", "--full-tree", "HEAD", "--", *paths, root=root)
    return hashlib.sha256(listing.encode()).hexdigest()[:16] if listing else ""


def stamps(root: Path = ROOT) -> dict[str, dict[str, str]]:
    """The recorded certificates, `{wall: {sha, inputs}}`; empty when the file is unreadable."""
    try:
        raw = json.loads(STAMPS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    walls = raw.get("wall") if isinstance(raw, dict) else None
    return (
        {k: v for k, v in walls.items() if isinstance(v, dict)} if isinstance(walls, dict) else {}
    )


def walls(root: Path = ROOT) -> list[tuple[str, str, str, str]]:
    """`wall · number · sha` per wall: where its certificate was read, and whether it still holds.

    `sha` is the stamp's sha, the tree the reading was taken at -- not `HEAD`. A number is quoted
    with the tree it was true at, and `ok` means this tree is that tree for the files that make
    the number. Anything else is `STALE`, the state the merge step refuses: the certificate is
    older than the tree it is being carried onto.
    """
    recorded = stamps(root)
    head = git("rev-parse", "--short", "HEAD", root=root) or "?"
    out = []
    for wall in WALLS:
        paths = tip_inputs.wall_inputs(wall.command, wall.declared, root)
        name = wall.name
        stamp = recorded.get(name, {})
        sha = str(stamp.get("sha") or "") or (
            git("log", "-1", "--format=%h", "--", *paths, root=root) or head
        )
        fresh = bool(stamp.get("inputs")) and stamp["inputs"] == inputs_digest(paths, root)
        out.append((name, wall.number, sha, OK if fresh else "STALE"))
    return out


def _moved(paths: tuple[str, ...], sha: str, root: Path = ROOT) -> list[str] | None:
    """Which of a wall's inputs differ between the stamped tree and `HEAD`, or `None` if unknown.

    `git diff` and not a second digest: the refusal has to say *how many* and *which*, because
    "the files that make its number have moved" cannot tell a reader whether to re-read one wall or
    all four. A stamp whose sha this checkout does not have returns `None` -- the sentence then
    reports the input count it does know rather than a count of zero it does not.
    """
    if not paths or not git("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", root=root):
        return None
    listing = git("diff", "--name-only", sha, "HEAD", "--", *paths, root=root)
    return [one for one in listing.split("\n") if one]


def _moved_clause(moved: list[str] | None, paths: tuple[str, ...]) -> str:
    """`3 of 44 inputs have changed since (a, b, +1 more)` -- the accusation, quantified."""
    if not moved:
        return f"its input set is not the one recorded ({len(paths)} input(s) at this tree)"
    shown = ", ".join(moved[:3]) + (f", +{len(moved) - 3} more" if len(moved) > 3 else "")
    return f"{len(moved)} of {len(paths)} input(s) have changed since ({shown})"


def certs(audit: Audit, root: Path = ROOT) -> None:
    """A certificate older than this tree is a red: the wall, its stamp sha, and `HEAD`.

    This is the metrology rule the page prints, made blocking. It says nothing about whether a
    wall is *green* -- a red wall is `make sabotage`'s own verdict, tonight 23/26 at this tip for
    reasons in other lanes' material -- it says the number being quoted was read somewhere else.

    The refusal names the wall, the sha its reading was taken at, `HEAD`, and **how much moved**:
    these stamps carry 6 to 119 inputs, so without the count and the first few paths a reader
    cannot tell a one-file re-read from a re-read of all four.
    """
    head = git("rev-parse", "--short", "HEAD", root=root) or "?"
    recorded = stamps(root)
    by_name = {wall.name: wall for wall in WALLS}
    for name, _number, sha, state in audit.walls:
        if state == OK:
            continue
        read = READ.get(name, f"re-read {name}")
        wall = by_name.get(name)
        paths = tip_inputs.wall_inputs(wall.command, wall.declared, root) if wall else ()
        why = (
            f"its certificate was read at {sha} and this tree is {head}: "
            f"{_moved_clause(_moved(paths, sha, root), paths)}"
            if recorded.get(name)
            else f"no certificate is recorded and this tree is {head}: nobody has read it here"
        )
        audit.red(
            "sha",
            name,
            f"{why} -- run `make walls-refresh`: it re-reads the walls that are stale with their "
            f"own commands (`{read}` for this one) and records only the walls that ran",
        )


def _refuse_dirty() -> int:
    """The one sentence for a stamp on a checkout that is not a commit: `record` and `refresh`."""
    print(
        "tip-audit: refusing to record on a dirty tree - a stamp names a commit, and this "
        "checkout is not one",
        file=sys.stderr,
    )
    return 2


def record(
    root: Path = ROOT,
    only: frozenset[str] | None = None,
    seconds: Mapping[str, float] | None = None,
) -> int:
    """Write the input set of every wall whose inputs moved, with the sha it was read at.

    A dirty tree is a refusal (2): the stamp names a commit, and a checkout mid-edit is not one.
    What the file asserts is that somebody read the wall here -- true or red, `make sabotage`'s
    own verdict stays the wall's -- so the next tree that moves an input has to read it again.
    A wall whose inputs did *not* move keeps its older reading: `--record` may never upgrade a
    certificate nobody re-read, which would let one lane's re-read sign for the other three.

    `only` narrows that further, to the walls a caller actually ran (`refresh` below), so a
    refresh that read three walls cannot sign the fourth; `seconds` is what each of those reads
    cost, kept beside the certificate because the next lane has to be told the price before it
    pays it.
    """
    if tree_condition(root) != "clean":
        return _refuse_dirty()
    head = git("rev-parse", "--short", "HEAD", root=root) or "?"
    kept = stamps(root)
    rows: dict[str, dict[str, str]] = {}
    moved: list[str] = []
    for wall in WALLS:
        name = wall.name
        paths = tip_inputs.wall_inputs(wall.command, wall.declared, root)
        digest = inputs_digest(paths, root)
        if not digest:
            print(
                f"tip-audit: {name} has no input set at {head} - nothing recorded", file=sys.stderr
            )
            return 2
        if only is not None and name not in only:
            if kept.get(name):
                rows[name] = kept[name]
            continue
        if kept.get(name, {}).get("inputs") == digest:
            rows[name] = kept[name]
            continue
        stamp = {"sha": head, "inputs": digest}
        cost = (seconds or {}).get(name, kept.get(name, {}).get("seconds"))
        if isinstance(cost, (int, float)):
            stamp["seconds"] = round(float(cost), 1)
        rows[name] = stamp
        moved.append(name)
    STAMPS.write_text(json.dumps({"wall": rows}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"tip-audit: recorded {', '.join(moved) or 'nothing new'} at {head} in {STAMPS.name} - "
        "that says each was read at this tree, so the next tree that moves an input must read "
        "it again; "
        f"kept {sorted(set(rows) - set(moved)) or 'none'} at their own shas"
    )
    return 0


def _secs(seconds: float) -> str:
    """One duration, one decimal, a unit: a number a lane compares against its own clock."""
    return f"{float(seconds):.1f} s"


def _cost(seconds: object) -> str:
    """What this wall's last read cost, or the cap when nobody has measured it on this tree."""
    if isinstance(seconds, (int, float)):
        return f"{_secs(seconds)}, last read"
    return f"unmeasured, {RUN_CAP:g} s cap"


def refresh(root: Path = ROOT, commands: Mapping[str, str] | None = None) -> int:
    """Re-read every stale wall with its own command, then record -- nothing that did not run.

    The refusal above used to name one of four recipes and leave the rest to memory (`--record`
    came last, and under pressure it arrives alone: a certificate that lies, which is worse than
    no check). This is the remedy as one verb: it computes each wall's digest, says which are
    stale, states what each of those cost the last time it was read and the total, runs exactly
    their commands, and records *after* the loop rather than inside it.

    Three prices, all paid here rather than discovered later: a wall whose command exits non-zero
    is not recorded (its old certificate stands, and the exit names it), a wall whose digest did
    not move is not run at all, and one command's failure does not throw away the reads beside it
    -- `record` is asked for the walls that ran, so a lane that paid 48 s for `sabotage` keeps it
    when `parity` reds.
    """
    if tree_condition(root) != "clean":
        return _refuse_dirty()
    head = git("rev-parse", "--short", "HEAD", root=root) or "?"
    table = dict(READ if commands is None else commands)
    current = walls(root)
    stale = [name for name, _number, _sha, state in current if state != OK]
    if not stale:
        print(
            f"walls-refresh: 0 of {len(current)} wall(s) stale at {head} - nothing to re-read, "
            "nothing spent"
        )
        return 0
    kept = stamps(root)
    cost = {name: kept.get(name, {}).get("seconds") for name in stale}
    print(f"walls-refresh: {len(stale)} of {len(current)} wall(s) stale at {head}:")
    for name in stale:
        print(f"  {name:<12} {_cost(cost[name]):<26} {table.get(name, 'no command declared')}")
    measured = [one for one in cost.values() if isinstance(one, (int, float))]
    unmeasured = len(stale) - len(measured)
    print(
        f"  {'total':<12} {_secs(sum(measured))} measured"
        + (f" + {unmeasured} unmeasured" if unmeasured else "")
        + ", then recorded"
    )
    read: dict[str, float] = {}
    red: list[tuple[str, str]] = []
    for name in stale:
        command = table.get(name)
        if not command:
            red.append((name, "no command says how to re-read it"))
            continue
        print(f"  reading {name}: {command}", flush=True)
        kind, out, seconds = sabotage.run_gate(root, command, RUN_CAP)
        print(f"  {name:<12} {kind} in {_secs(seconds)}", flush=True)
        if kind == "green":
            read[name] = seconds
        else:
            said = sabotage._last_line(out) or "it printed nothing"
            red.append((name, f"{kind} in {_secs(seconds)}: {said}"))
    if red:
        for name, why in red:
            print(f"tip-audit: NOT RECORDED {name}: {why}", file=sys.stderr)
        print(
            "tip-audit: a stamp says the wall was read *here*, and a command that exited non-zero "
            "did not read it: those certificates keep their own shas. The walls that did run are "
            "recorded, so a second attempt pays only for these",
            file=sys.stderr,
        )
        if read:
            record(root, only=frozenset(read), seconds=read)
        return 2
    return record(root, only=frozenset(read), seconds=read)


def render(audit: Audit) -> str:
    """The audit: what disagrees, then the metrology line, then the count -- red first."""
    lines = []
    for one in audit.failures:
        lines.append(f"{one.state}  {one.check:<7} {one.subject}: {one.why}")
    counted: dict[str, int] = {}
    for one in audit.findings:
        counted[one.check] = counted.get(one.check, 0) + 1
    lines.append("")
    for name, number, sha, state in audit.walls:
        lines.append(f"{name:<12} · {number:<26} · {sha} ({state})")
    passed = len(audit.findings) - len(audit.failures)
    lines.append(
        f"tip-audit: {passed}/{len(audit.findings)} check(s) pass · "
        f"{len(audit.failures)} red · {len(audit.walls)} wall(s) stamped · at "
        f"{git('rev-parse', '--short', 'HEAD') or '?'} · tree {tree_condition()}"
    )
    return "\n".join(lines)


USAGE = (
    "usage: tip_audit.py  (no arguments: the audit is the whole page)\n"
    "       tip_audit.py --require-tip  (the page, and a refusal when a certificate is older "
    "than HEAD)\n"
    "       tip_audit.py --refresh  (re-read every stale wall with its own command, then record "
    "only the walls that ran; clean tree only)\n"
    "       tip_audit.py --record  (record this tree as where each wall was read; clean tree only)"
)


MODES = frozenset({"--require-tip", "--record", "--refresh"})


def main(argv: list[str]) -> int:
    """Run the four checks. An argument is a refusal: a mode nobody audited must not read green."""
    unknown = [one for one in argv if one not in MODES]
    if unknown or len(set(argv)) != len(argv):
        print(
            f"tip-audit: no such argument {unknown or argv} - nothing audited\n{USAGE}",
            file=sys.stderr,
        )
        return 2
    if "--refresh" in argv:
        if len(argv) > 1:
            print(
                "tip-audit: --refresh is a mode of its own - it runs the walls and then records "
                f"them, so pairing it with {[one for one in argv if one != '--refresh']} would "
                f"record one tree and claim another\n{USAGE}",
                file=sys.stderr,
            )
            return 2
        return refresh()
    if "--record" in argv:
        return record()
    audit = Audit()
    anchors(audit)
    census(audit)
    agree(audit)
    shared(audit)
    audit.walls = walls()
    if "--require-tip" in argv:
        certs(audit)
    print(render(audit))
    return 1 if audit.failures else 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
