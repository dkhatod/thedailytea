"""`tip-audit`: do the four walls' certificates still hold at *this* sha, or only at theirs?

Night of 15 Dec: a blind review ran the four validation walls at the tip and returned **reject** on
two of them. Every finding had one shape. `make sabotage` was 25/26 at its own commit and 20/26 at
the tip; `make parameter-proofs` was 12/12 and read 10 proved / 2 red / 1 no proof, because a
`scenarios` registry row landed after it; two mutation **anchors silently stopped matching** when
other lanes refactored the lines they point at, and a mutation that stops matching says
`INEFFECTIVE` only on a full forty-second run, which nothing was watching. `sabotage` printed `0/15
instrument(s) with a parameter proof` because `PARAMETER_PROOFS = {}` was never wired, while the
sibling wall proved twelve in the same tree. And the owner was told all four numbers as current.

None of that needed a human. It needed a tool that reads what the walls already emit and asks
whether the four of them still describe the same tree. This is that tool, and it is deliberately
cheap: **no proof is re-run** (the mutation wall costs minutes and this costs 0.2 s), because every
defect above is visible in files the walls read.

Six checks, one verdict each -- red means a certificate in somebody's report is not true here:

- **anchor** -- a catalogue entry whose `find` no longer occurs in its target proves nothing about
  its guard. `INEFFECTIVE` is the mutation engine's own word for it and it costs a full run to
  learn; a substring test costs nothing. This is the check that would have caught both dead
  anchors the night they died.
- **census** -- every number a *witness* outside the registry declares
  (`parameter_proofs.WITNESSES`: a `make` target that prints it, an `[[instrument]]` row in
  `harness/selftest.toml` whose answer is a `row`, or the test that pins it) must have a row in
  `harness/parameter_proofs.toml`, and every row must have a witness. The table and the check are
  `parameter_proofs`' -- this audit reads them, and so does `make parameter-proofs` -- so neither
  keeps a second opinion. Neither side is derived from the other, and a witness is read before it
  is believed: the set was once derived from one file that declared six of the thirteen numbers, so
  on 15 Dec deleting any of the other seven left both sides of the comparison green. What it
  cannot see: a number whose instrument is in neither `WITNESSES`, the registry, nor `PROOFS` --
  nothing in the tree declares it, so no wall can miss it until somebody names it in the table.
- **agree** -- a wall may only name an instrument the catalogue has, and every wall's
  "instruments with a parameter proof" must be the *same* count, because they all read one file.
  This is the check that would have caught `0/15` beside the sibling wall's twelve.
- **shared** -- one number read by more than one wall must come from one owner. The spawn counter
  is the exemplar (the wall, the parameter proof and the scenario corpus all read it), so the table
  is data: a second shared instrument is a line here, not a new procedure.
- **pin** -- `scripts/reachable.py --check`'s verdict at *this* tree, read through the owner's own
  `judged`, `pins_of` and `check_lines` (no graph re-derived here). 16 Dec: kit-guard added
  `harness/core/guard_env.py` live, imported by `scripts/tests/test_kit_receipts.py` and
  `harness/core/capacity_guard.py`, without bumping `pinned.live`; both it and `lane/piped` graded
  45/45 green because no check here read the ratchet, and the composed tip landed at 281 against a
  pin of 280. A lane that adds a live module without its pin bump is red here, at its own tip.
- **suite** -- `evidence/suite_green.json`'s digest must equal this tree's `git ls-files -s`
  (receipt excluded), else red naming `make land-suite`; local digest compare, no wall inputs.
  It is a digest compare over the tracked tree, so it adds nothing to a wall's input closure.

**One line per wall: `wall · number · sha`** -- the metrology point of the review, and the shape
the repo already has (`expires` in `evidence/reds.jsonl`, the claim base in
`scripts/static_changed.py`). `sha` is the tree the reading was taken at, not the revision
somebody ran it at, so a reader can see that the last green claimed in a report predates a change
to the thing the wall measures. A wall whose input set has moved since that reading is `STALE`:
whatever its last green said, it was true at its own sha.

**The certificate is data, and every page refuses an unsigned one.** The input set is a number --
`git ls-tree` of the wall's own paths -- and `--record` writes it with the sha read at to
`scripts/tip_stamps.json`: two numbers, not two runs, and a diff a reviewer sees (15 Dec: four
walls quoted as current for three hours while each was green at its own sha).

**Only a run may sign a verdict.** `--record` alone is a person saying "I read it", so its stamp
carries no `state` and the page grades the wall `UNSIGNED`: current, unmeasured, red. Measured 17
Dec, `--record` on a two-red tree cleared it to `0 of 4 wall(s) STALE`, exit 0, no wall run, every
verdict dropped -- the mode that skips the reading is what a lane under pressure reaches for.

`certs` runs on every page: until 16 Dec it ran only under `--require-tip`, so the default
*computed* every wall's `STALE` and printed `0 red` over it. The flag now means what it always
meant, and line one carries the counts, the stale count and whether staleness was checked.

**This module grades a certificate; `scripts/tip_stamps.py` mints one.** The file, `record`, and
the `walls-refresh` verb that earns a certificate live there, one fact each, because the verb took
this module to 717 lines against a 700-line ceiling -- a ceiling is a design prompt, not a budget.
The direction of that import is the design, and it is the direction a page lanes run should point:
this module imports `tip_stamps` (it reads the certificate it grades), and `tip_stamps` imports this
one only inside the two functions that need the wall table -- so the verb a lane types loads without
pulling the audit's page into its own. A wall's `command` is what its input set derives from and its
`remedy` is the line `refresh` runs; the rows that need them to differ say why.

Exit 1 on any red -- including a `STALE` certificate, in every mode -- and 0 only when the four
walls describe one tree *and* staleness was checked to vouch for it.
"""

from __future__ import annotations

import hashlib
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import parameter_proofs  # noqa: E402  # pyrefly: ignore[missing-import]
import reachable  # noqa: E402  # pyrefly: ignore[missing-import]
import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_inputs  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]
from land_check import suite_green  # noqa: E402  # pyrefly: ignore[missing-import]


class Wall(NamedTuple):
    """One wall: its name, the number it prints, its inputs, the command it runs, how to re-read it.

    `declared` is the table a reader argues with -- "which files can make this number wrong" is a
    judgement, not a fact a program can have -- and `command` is its other half: `tip_inputs`
    derives the rest of the set from the command a wall *is*. Both, never one: the derivation was
    written against `parameter-proofs` and is blind on `parity` and `scenarios`, so substituting it
    for this table loses five of the fifteen declared inputs and a red wall keeps a green stamp. The
    measured four-wall table is in `scripts/tip_inputs.py`.

    `remedy` is the line a lane types to re-read this wall at this tree, and it is the same string
    as `command` wherever the canonical command is one any lane may run. Where it is not, the row
    says why: `parity`'s canonical command is asserted by two test modules while the reading that
    clears a Makefile edit is three, and deriving the input set from that third file would pull its
    whole import closure -- `backend/app/` and `pyproject.toml` -- into a wall that certifies the
    Makefile, so every backend commit would re-stale it. Two facts, one row, and each says what it
    is for; `test_every_wall_names_a_remedy_its_own_lane_may_run` holds them to it.
    """

    name: str
    number: str
    declared: tuple[str, ...]
    command: str
    remedy: str = ""
    #: A line the wall prints when its run *finished and reported*, whatever its exit code -- so a
    #: red wall is a red reading and a crash is not a reading at all. `refresh` signs the first and
    #: refuses the second, which is the `rg` 1-vs-127 distinction applied to a gate.
    verdict: str = ""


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
        "make sabotage",
        r"\bsabotage: \d+/\d+ guards bit",
    ),
    Wall(
        # Both proof modules and the registry: a stamp that watched only `parameter_proofs.py` read
        # older than the tree, because the proofs it runs live one file over and a commit can move a
        # proof without touching the page.
        "parameter-proofs",
        "numbers a lane acts on",
        (
            "scripts/parameter_proofs.py",
            "scripts/parameter_inputs.py",
            "scripts/parameter_inputs_pages.py",
            "harness/parameter_proofs.toml",
        ),
        "make parameter-proofs",
        "make parameter-proofs",
        r"\bparameter proofs: \d+ number",
    ),
    Wall(
        # The corpus *and* the instruments it judges: a change to a counter is a change to the
        # number this wall certifies, so it has to move the stamp.
        "scenarios",
        "cases per instrument",
        ("harness/scenarios/", "harness/bin/tdt_test_visibility/"),
        "make scenarios",
        "make scenarios",
        r"\bscenarios: \d+ cases",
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
        # The wall certifies that the Makefile, `selftest.toml` and the explain tables agree --
        # which is what these three files assert, in 8 s. `make verify-fast` was the old reading and
        # no lane may run it, so a Makefile edit left the certificate unclearable by rule: **a
        # reading must be a command the lane that moved the input may run** (measured 15 Dec).
        "uv run pytest scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py "
        "harness/tests/test_primitive_duplication.py -q",
        r"\b\d+ (?:passed|failed)",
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
        ("sabotage", "parameter-proofs", "scenarios"),
    ),
)

RED, OK, UNSIGNED = "RED", "ok", "UNSIGNED"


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
    #: `(name, number, sha, state, what that reading said)` -- `walls()` owns the shape.
    walls: list[tuple[str, str, str, str, str]] = field(default_factory=list)
    #: Whether `certs` ran: reported, never assumed -- a page that compared nothing is not `0 red`.
    staleness_checked: bool = False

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
#: The table is `parameter_proofs.WITNESSES` and the check is `parameter_proofs.witness_gaps`; this
#: audit reads both, and so does the wall a lane types when it adds a number (`make
#: parameter-proofs`, whose `--only NAME` form reds on the row being added). The table used to live
#: *here*, and the page beside it derived its denominator from `harness/selftest.toml`'s six `row`
#: instruments -- so seven of the numbers were loud in this audit and silent in the wall a lane
#: actually ran, which is the wall that has to catch a deletion. One owner, two readers, and the
#: direction is down: this module already imports `parameter_proofs` for `load_registry`, and a page
#: lanes run must not depend on the audit that grades it.
def census(audit: Audit, root: Path = ROOT) -> None:
    """Every witnessed number must have a registry row, and every row a witness.

    The pair is the check: a deletion reds *by name* because the witness outside the registry still
    demands the row, and a row added without naming where its number is printed reds because
    nothing else in the tree would miss it. Neither side is derived from the other, and the
    sentences are `witness_gaps`' own: a second wording here would be a second owner of the same
    fact, and the two would disagree the first time one of them changed.
    """
    registry = parameter_proofs.load_registry(root / "harness" / "parameter_proofs.toml")
    gaps = dict(parameter_proofs.witness_gaps(root))
    names = [one[0] for one in parameter_proofs.WITNESSES]
    names += [row.name for row in registry if row.name not in set(names)]
    for name in names:
        if name in gaps:
            audit.red("census", name, gaps[name])
        else:
            audit.ok("census", name)
    # The second, independent denominator: the proofs are *code*, so a deleted row orphans the
    # function it used to run. This is what catches a row whose witness is not in the table yet -- a
    # number landed by another lane in the same minute -- without asking the table to be right
    # first. No uniqueness: one proof may legitimately move two numbers.
    orphans = sorted(set(parameter_proofs.PROOFS) - {row.proof for row in registry})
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
    """`(with a parameter proof, in the catalogue)`, both from owners, never a wall."""
    catalogue = {
        entry.get("name")
        for entry in _selftest_rows()
        if isinstance(entry, dict) and entry.get("name")
    }
    proved = {row.name for row in parameter_proofs.load_registry() if row.proof} & catalogue
    return len(proved), len(catalogue)


def _selftest_rows() -> list:
    raw = tomllib.loads((ROOT / "harness" / "selftest.toml").read_text(encoding="utf-8"))
    rows = raw.get("instrument", [])
    return list(rows) if isinstance(rows, list) else []


def agree(audit: Audit, root: Path = ROOT) -> None:
    """The walls must not disagree about one instrument, and `0/15` beside twelve is a lie.

    The sabotage coverage line is read out of its own `Coverage` construction, not from a run: its
    numerator has to be the catalogue's instruments that carry a parameter proof, and its
    denominator the catalogue's own count. `PARAMETER_PROOFS = {}` made that numerator a constant
    zero while the sibling wall proved twelve in the same tree, and the owner was told the zero.
    """
    entries, unprovable, globs = _catalogue()
    in_catalogue = {name for name in (e.get("name") for e in _selftest_rows()) if name}
    with_proof, total = instrument_counts()
    claimed = sabotage.coverage_parameter_proofs(root)
    if claimed != with_proof:
        audit.red(
            "agree",
            "sabotage coverage",
            f"sabotage prints {claimed} instrument(s) with a parameter proof; the registry"
            f" and the catalogue say {with_proof} of {total}",
        )
    else:
        audit.ok("agree", "sabotage coverage")
    # The catalogue's *own* instruments are the only denominator this check may use: the registry
    # legitimately proves numbers for pytest instruments that are not selftest rows (`check-sizes`,
    # `spawn-pins`, `impact-fan-in`), and reding those would be the audit inventing a second
    # catalogue -- the exact failure the coverage number committed.
    unregistered = sorted({row.name for row in parameter_proofs.load_registry()} - in_catalogue)
    beyond = f"{len(unregistered)} registry row(s) beyond the catalogue"
    audit.ok("agree", f"{beyond}: {', '.join(unregistered) or 'none'}")
    del entries, unprovable, globs


# --- shared: one number, one owner, three readers ---------------------------------------
def shared(audit: Audit, root: Path = ROOT) -> None:
    """A number two walls read must come from one owner, and the owner must agree with its pin.

    Tonight the spawn counter was red in the wall, red in the parameter proof, and read by the
    scenario corpus, and nothing compared them. The rows are data (`SHARED`).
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


# --- pin: the reachability ratchet must hold at this tree, not at a lane's own tip -------
def reachability(audit: Audit, root: Path = ROOT) -> None:
    """`scripts/reachable.py --check` at this tree, in the owner's own words.

    One finding, not one per module: the ratchet is a single verdict (`check_lines` empty or not),
    and its sentences are `reachable`'s -- a second wording here would be a second owner of the
    same red and the two would disagree the first time the ratchet's message changed. Pure read
    (ASTs of the judged and test sources plus `reachable_pins.json`), measured 16 Dec at 1.9 s.
    """
    verdicts, live = reachable.judged(root)
    problems = reachable.check_lines(verdicts, reachable.pins_of(root), live)
    if problems:
        audit.red("pin", "reachable --check", "; ".join(problems))
    else:
        audit.ok("pin", "reachable --check")


# --- the sha a wall's number is true at -------------------------------------------------
def inputs_digest(paths: tuple[str, ...], root: Path = ROOT) -> str:
    """The wall's input set as one number: `git ls-tree` of exactly those paths at `HEAD`.

    Tree objects, not history: it answers in a depth-1 clone, and a revert to the same bytes is
    honestly the same input. Empty when those paths are not in this tree at all, which is never
    a certificate -- a wall whose subject has gone cannot be `ok`.
    """
    listing = git("ls-tree", "-r", "--full-tree", "HEAD", "--", *paths, root=root)
    return hashlib.sha256(listing.encode()).hexdigest()[:16] if listing else ""


def wall_paths(wall: Wall, root: Path = ROOT) -> tuple[str, ...]:
    """The files whose change invalidates this wall's certificate: declared, united with derived.

    One name for the union `tip_inputs.wall_inputs` computes, because three readers ask the same
    question -- the metrology line, the refusal's "how much moved", and `record`'s digest -- and a
    second spelling of it is a second answer the first time one of them changes.
    """
    return tip_inputs.wall_inputs(wall.command, wall.declared, root)


def walls(root: Path = ROOT) -> list[tuple[str, str, str, str, str]]:
    """`wall · number · sha` per wall: where its certificate was read, and whether it still holds.

    `sha` is the stamp's sha, the tree the reading was taken at -- not `HEAD`. A number is quoted
    with the tree it was true at, and `ok` means this tree is that tree for the files that make the
    number *and* that a run said so. Anything else is `STALE` (an input moved) or `UNSIGNED` (the
    inputs match and no verdict was recorded -- `--record`'s own shape, which may never read `ok`).
    The fifth field is what that reading *said*: `red`, `green`, or empty for `UNSIGNED`.
    """
    recorded = tip_stamps.stamps()
    head = git("rev-parse", "--short=9", "HEAD", root=root) or "?"
    out = []
    for wall in WALLS:
        paths = wall_paths(wall, root)
        name = wall.name
        stamp = recorded.get(name, {})
        sha = str(stamp.get("sha") or "") or (
            git("log", "-1", "--format=%h", "--abbrev=9", "--", *paths, root=root) or head
        )
        fresh = bool(stamp.get("inputs")) and stamp["inputs"] == inputs_digest(paths, root)
        read = str(stamp.get("state") or "")
        signed = (OK if read else UNSIGNED) if fresh else "STALE"
        out.append((name, wall.number, sha, signed, read))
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
    wall is *green* -- a red wall is `make sabotage`'s own verdict -- only that the number being
    quoted was read somewhere else. A stamp with no verdict is `UNSIGNED`: current, unmeasured.

    The refusal names the wall, its stamp sha, `HEAD`, and how many of how many inputs moved --
    the stamps carry 6 to 119, so a reader must be able to size the re-read it asks for.
    It computes `walls` when the caller did not, because an empty wall list disagrees with nothing.
    """
    audit.walls = audit.walls or walls(root)
    audit.staleness_checked = True
    head = git("rev-parse", "--short=9", "HEAD", root=root) or "?"
    recorded = tip_stamps.stamps()
    by_name = {wall.name: wall for wall in WALLS}
    for name, _number, sha, state, _read in audit.walls:
        if state == OK:
            continue
        wall = by_name.get(name)
        paths = wall_paths(wall, root) if wall else ()
        read = wall.remedy if wall else f"re-read {name}"
        why = (
            f"hand-signed at {sha} with no verdict: its inputs match and nothing was read"
            if state == UNSIGNED
            else f"its certificate was read at {sha} and this tree is {head}: "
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


def run_checks(root: Path = ROOT) -> Audit:
    """The six tree checks the walls page grades, before `certs` adds one red per stale wall.

    One call site for the page (`main`), the view (`view._audit`) and the census writer
    (`checked_count`), so a check added here moves all three and none can count a shorter list.
    """
    audit = Audit()
    for check in (anchors, census, agree, shared, reachability, suite_green):
        check(audit, root)
    return audit


def checked_count(root: Path = ROOT) -> int:
    """The walls page's clean-tree denominator: how many findings those six checks record.

    `evidence/projection/census.py` reads this instead of a hand-recorded count, so a new
    sabotage catalogue or parameter-proofs row moves the pin through `rederive.py` instead of
    leaving a recorded number stale until a clean-tree run reads the page.
    """
    return len(run_checks(root).findings)


def render(audit: Audit) -> str:
    """The audit: the verdict line first, then what disagrees, then one metrology line per wall."""
    stale = sum(1 for one in audit.walls if one[3] == "STALE")
    passed = len(audit.findings) - len(audit.failures)
    hand = sum(1 for one in audit.walls if one[3] == UNSIGNED)
    lines = [
        f"tip-audit: {passed}/{len(audit.findings)} check(s) pass · {len(audit.failures)} red · "
        f"{stale} of {len(audit.walls)} wall(s) STALE · "
        f"{f'{hand} hand-signed (no verdict) · ' if hand else ''}"
        f"{'staleness checked' if audit.staleness_checked else 'staleness NOT checked'} · at "
        f"{git('rev-parse', '--short=9', 'HEAD') or '?'} · tree {tree_condition()}"
    ]
    for one in audit.failures:
        lines.append(f"{one.state}  {one.check:<7} {one.subject}: {one.why}")
    lines.append("")
    for name, number, sha, state, read in audit.walls:
        said = f", {read} read" if read else ""
        lines.append(f"{name:<12} · {number:<26} · {sha} ({state}{said})")
    return "\n".join(lines)


USAGE = (
    "usage: tip_audit.py  (no arguments: the whole page, and a refusal when a certificate is "
    "older than HEAD -- staleness is not a flag)\n"
    "       tip_audit.py --require-tip  (the merge's argv: the same page and the same exit)\n"
    "       tip_audit.py --record  (record this tree as where each wall was read; clean tree "
    "only)\n"
    "       tip_audit.py --refresh  (`make walls-refresh`: re-read every stale wall with its own "
    "command, then record only the walls that ran)"
)


MODES = frozenset({"--require-tip", "--record", "--refresh"})


#: The two modes that write a certificate. They belong to `tip_stamps` -- the file, the record and
#: the verb that earns one are its facts -- and stay reachable from here because a lane that reads
#: this page's refusal types `make tip-audit ARGS=--record` next, and a documented command that
#: stops working is a wall wearing a gate's name. One dispatch, in that module's `main`.
WRITING = frozenset({"--record", "--refresh"})


def main(argv: list[str]) -> int:
    """Run the five checks and the staleness check. An argument is a refusal: a mode nobody
    audited must not read green."""
    unknown = [one for one in argv if one not in MODES]
    if unknown or len(set(argv)) != len(argv) or len(argv) > 1:
        print(
            f"tip-audit: no such argument {unknown or argv} - nothing audited\n{USAGE}",
            file=sys.stderr,
        )
        return 2
    if argv and argv[0] in WRITING:
        return tip_stamps.main(argv)
    audit = run_checks()
    certs(audit)
    print(render(audit))
    return 1 if audit.failures or not audit.staleness_checked else 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
