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
- **census** -- every instrument `harness/selftest.toml` declares with `expect = "row"` (a line
  carrying a number) must have a row in `harness/knob_proofs.toml`. The denominator is the
  catalogue, never the registry: a registry that decides its own completeness can be green by
  deleting a row.
- **agree** -- a wall may only name an instrument the catalogue has, and every wall's
  "instruments with a knob proof" must be the *same* count, because they all read one file. This
  is the check that would have caught `0/15` beside the sibling wall's twelve.
- **shared** -- one number read by more than one wall must come from one owner. The spawn counter
  is the exemplar (the wall, the knob proof and the scenario corpus all read it), so the table is
  data: a second shared instrument is a line here, not a new procedure.

**One line per wall: `wall · number · sha`** -- the metrology point of the review, and the shape
the repo already has (`expires` in `evidence/reds.jsonl`, the claim base in
`scripts/static_changed.py`). `sha` is the revision the wall's *inputs* last moved at, not the
revision somebody ran it at, so a reader can see that the last green claimed in a report predates a
change to the thing the wall measures. A wall whose inputs moved at `HEAD` is `STALE`: whatever its
last green said, it was true at its own sha.

Exit 1 on any red, 0 when the four walls describe one tree.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import knob_proofs  # noqa: E402  # pyrefly: ignore[missing-import]
import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]

#: What each wall *is*, and the files whose change invalidates its certificate. Data, one row per
#: wall, because "which files can make this number wrong" is a choice a reader must be able to
#: argue with -- and because a wall that is not in this table is a wall nobody audits.
WALLS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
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
    ),
    (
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
    ),
    (
        # The corpus *and* the instruments it judges: a change to a counter is a change to
        # the number this wall certifies, so it has to move the stamp.
        "scenarios",
        "cases per instrument",
        ("harness/scenarios/", "harness/bin/tdt_test_visibility/"),
    ),
    (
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


# --- census: the denominator is the catalogue, not the registry --------------------------
def census(audit: Audit) -> None:
    """Every `expect = "row"` instrument in the catalogue must have a knob proof.

    The set is `knob_proofs.derived_numbers`, which is what the sibling wall already uses -- one
    owner, so the two walls cannot disagree about which numbers need proving.
    """
    registry = knob_proofs.load_registry()
    registered = {row.command for row in registry}
    for row in knob_proofs.derived_numbers():
        if row.command in registered:
            audit.ok("census", row.name)
        else:
            audit.red(
                "census",
                row.name,
                f"{row.command} answers with a row of numbers and no knob proof names it",
            )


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
    import tomllib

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
def walls(root: Path = ROOT) -> list[tuple[str, str, str, str]]:
    """`wall · number · sha` per wall: the revision that wall's inputs last moved at.

    `sha` is a claim base, not a run stamp: a report quoting a number is only good while the files
    that make the number are the files it was read from. `HEAD` in the same list means the
    certificate predates a change to its own subject, which is exactly how a wall reads green in a
    report and red at the tip.
    """
    head = git("rev-parse", "--short", "HEAD", root=root) or "?"
    moved = set(git("diff", "--name-only", "HEAD~1", "HEAD", root=root).splitlines())
    out = []
    for name, number, paths in WALLS:
        sha = git("log", "-1", "--format=%h", "--", *paths, root=root) or head
        # Every path, not just the first: a wall whose *second* input moved at HEAD is exactly
        # as stale as one whose first did, and checking `paths[0]` alone made this check
        # under-report -- the wall that proves numbers read `ok` while its registry had just
        # been rewritten under it.
        boundary = sorted(one for one in moved if any(_under(one, path) for path in paths))
        state = "STALE" if boundary else ("HEAD" if sha == head else "ok")
        out.append((name, number, sha, state))
    return out


def _under(changed: str, path: str) -> bool:
    """Is `changed` the path, or a file inside it when the path names a directory?"""
    return changed == path or (path.endswith("/") and changed.startswith(path))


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


USAGE = "usage: tip_audit.py  (no arguments: the audit is the whole page)"


def main(argv: list[str]) -> int:
    """Run the four checks. An argument is a refusal: a mode nobody audited must not read green."""
    if argv:
        print(f"tip-audit: no such argument {argv} - nothing audited\n{USAGE}", file=sys.stderr)
        return 2
    audit = Audit()
    anchors(audit)
    census(audit)
    agree(audit)
    shared(audit)
    audit.walls = walls()
    print(render(audit))
    return 1 if audit.failures else 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
