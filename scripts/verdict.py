"""One block that answers "should I merge this change?", and states the basis for it.

The harness can tell you a hundred facts; nobody can ask it the one question that
matters. This runs the cheap gates, reads what the lake already recorded, and prints one
answer in three states with the evidence under it, so the answer can be checked rather
than trusted:

    uv run python scripts/verdict.py                    # seconds: static delta, sizes, lake
    uv run python scripts/verdict.py --slow             # ... and the mutation (sabotage) set
    uv run python scripts/verdict.py --json             # the same facts for a machine

It rebuilds none of those gates: `static_delta`, `check_sizes`, `verify_tally`, the
visibility lake and `explain_gates` are the owners of what they know, and this file only
runs them and hands their words to `verdict_answer` (the rules) through `verdict_sources`
(the readers). Coverage is `verify_tally.test_files()` -- the fast gate's own list -- so a
run that covered 12 of 213 files cannot pass for the suite.

Exit codes, the same shape the observer uses: 0 SAFE, 1 NOT SAFE, 2 UNKNOWN -- so a
caller that checks only for zero can never mistake "no evidence" for a pass.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # `harness.core.proc` is the repo's one proc primitive

import base_refusal  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
import check_sizes  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
import explain_gates  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
import quarantine  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
import verdict_base  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
import verify_tally  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from verdict_answer import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    Basis,
    Escalated,
    Found,
    Missing,
    Ran,
    Red,
    Verdict,
    as_json,
    decide,
    render,
)
from verdict_lake import lake_evidence  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from verdict_sources import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    LAKE_COMMAND,
    SIZES_COMMAND,
    STATIC_COMMAND,
    EscalationError,
    SizesRead,
    StaticRead,
    read_escalations,
    read_sizes,
    read_static,
    sizes_argv,
)

#: The exit contract. UNKNOWN is 2, the observer's own "no evidence" code, never zero.
EXITS = {"SAFE": 0, "NOT SAFE": 1, "UNKNOWN": 2}
#: A usage error gets its own code: `make` returns 2 for any failed recipe, so a mistyped flag
#: that exited 2 would be indistinguishable from "this gate could not measure".
USAGE = 3

#: What every gate command inherits. TMPDIR is resolved on purpose: `static_delta` checks
#: its base ref out under `tempfile.mkdtemp()`, and on this host that name is `/var/.../T/x`
#: while ruff reports `/private/var/.../T/x`. Every base signature is then relativised into
#: `../../../..`, matches nothing, and a tree with no change at all reports five introduced
#: failures -- a false NOT SAFE, measured twice on the same tree (see the tests). Handing
#: the child a resolved temp dir makes the two spellings agree. The defect belongs to
#: `scripts/static_delta.py`; this is the one line a caller can own instead of editing it.
GATE_ENV = {**os.environ, "TMPDIR": str(Path(tempfile.gettempdir()).resolve())}


class BrokenBase(RuntimeError):
    """The base ref does not resolve: no attribution is possible, so nothing is safe."""


def exit_code(state: str) -> int:
    return EXITS[state]


def repo_root() -> Path:
    """This checkout, from the file rather than the cwd, so `make -C` cannot move it."""
    return Path(__file__).resolve().parents[1]


def gate(argv: Sequence[str], timeout: float) -> tuple[int, str]:
    """One gate command, its exit code and both streams -- no shell, our own timeout."""
    done = proc.run(["uv", "run", "python", *argv], cwd=repo_root(), env=GATE_ENV, timeout=timeout)
    if done.timed_out:
        return proc.TIMEOUT, f"killed at the {timeout:.0f} s budget: {' '.join(done.argv)}"
    return done.code, done.output


def git(*args: str) -> str:
    done = proc.run(["git", *args], cwd=repo_root())
    if done.code != 0:
        raise BrokenBase(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def memory_rows(sha: str) -> tuple[Found, ...]:
    """The peak memory the memory lake recorded at this sha, if it recorded any.

    A row is keyed by the short commit, so a sha with no row is *not measured* -- never
    zero. The number is the largest single process, which memguard's own docstring says
    is not the tree total; the section title repeats that rather than letting the reader
    take it for a peak.
    """
    path = repo_root() / ".cache" / "tdt-visibility" / "memory.jsonl"
    rows: list[dict[str, object]] = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            with contextlib.suppress(ValueError):
                row = json.loads(line)
                if isinstance(row, dict) and str(row.get("commit", "")).startswith(sha[:8]):
                    rows.append(row)
    command = "uv run python scripts/mem_profile.py --report"
    if not rows:
        return (Found(f"nothing measured at {sha[:8]}", command, "not measured is not zero"),)
    heaviest = max(rows, key=lambda row: int(row.get("peak_mb") or 0))  # type: ignore[arg-type]
    return (
        Found(
            f"peak {heaviest.get('peak_mb')} MB: {heaviest.get('file')}",
            command,
            f"{len(rows)} row(s) at {sha[:8]}",
        ),
    )


def quarantine_row(today: dt.date | None = None) -> Found | None:
    """The tests this tree holds in quarantine, as one line: an exemption nobody sees is territory.

    The count is the ledger's size and how much of it has expired, and the expired ones are
    named because they are the ones now failing runs for real -- each name is a fix brief that
    wrote itself. `scripts/quarantine.py` owns what an entry means; this only has to say it.
    """
    try:
        ledger = quarantine.read()
    except quarantine.Refusal as refusal:
        return Found(
            "quarantine ledger cannot be read, so no exemption is accounted for",
            "make flake-quarantine ARGS=--list",
            str(refusal),
        )
    if not ledger.entries:
        return None
    when = today or dt.date.today()
    expired = ledger.expired(when)
    named = ", ".join(f"{one.nodeid} (expired {one.expires})" for one in expired[:3])
    if len(expired) > 3:
        named += f", +{len(expired) - 3} more"
    return Found(ledger.count(when), "make flake-quarantine ARGS=--list", named)


def gather(base: str | None, *, slow: bool, timeout: float, lane: str | None = None) -> Basis:
    """Run the cheap gates, read the lake, and hand `decide` facts that name their sources."""
    head = git("rev-parse", "HEAD")
    chosen = verdict_base.resolve(base, lane)
    ref = chosen.ref  # what the caller asked for, resolved: a claim's sha, a ref, or the fallback
    try:
        base_full = git("rev-parse", ref)
    except BrokenBase as exc:
        raise BrokenBase(f"base {base!r} does not resolve ({exc})") from None
    changed = tuple(check_sizes.changed_files(ref))
    modules = modules_touched(changed)
    # The files a change removed: `changed_files` asks git with `--diff-filter=ACMR`, because a
    # file that is gone has no size. So a change that *only* deletes arrives at every gate as an
    # empty list, and "nothing in scope to check" must be said of it rather than "no evidence"
    # (ADR-0194). The distinction is load-bearing: an empty diff is also an empty list, and it is
    # the signature of a broken transplant, which must stay loud (S2b's first pass produced 18
    # confident verdicts over one).
    diff_ref = base_refusal.diff_ref(repo_root(), ref)
    deletions = tuple(
        path
        for path in git("diff", "--name-only", "--diff-filter=D", diff_ref).splitlines()
        if path
    )
    files = tuple(verify_tally.test_files())
    needed = tests_that_reach(changed, files)
    gap = manifest_gap(changed, files)
    static_command = STATIC_COMMAND.format(base=ref)
    sizes_command = SIZES_COMMAND.format(base=ref)

    static_code, static_text = gate(["scripts/static_delta.py", "--base", ref], timeout)
    stats = read_static(static_text, static_code, command=static_command)
    sizes_code, sizes_text = gate(list(sizes_argv(ref)), timeout)
    sized = read_sizes(sizes_text, sizes_code, command=sizes_command)

    ran: list[Ran] = [
        Ran(
            "verify-static",
            static_command,
            static_code,
            f"{len(stats.introduced)} introduced, {stats.preexisting} pre-existing,"
            f" {stats.fixed} fixed"
            + (f", {stats.leaked} base signature(s) aliased" if stats.leaked else ""),
            explained=stats.explained,
        ),
        Ran(
            "check-sizes",
            sizes_command,
            sizes_code,
            _sizes_detail(sized, len(changed)),
            vacuous=sized.vacuous,
            explained=sized.explained,
        ),
    ]
    missing: list[Missing] = []
    escalated = _escalations(changed, missing)
    debt = list(sized.debt)
    tally, gaps = lake_evidence(
        head,
        base_full,
        files,
        modules,
        changed,
        needed,
        deletions,
        ran,
        missing,
        debt,
        root=repo_root(),
    )
    introduced = _merge(
        stats.introduced,
        sized.introduced,
        tally.introduced,
        static=static_command,
        sizes=sizes_command,
    )
    if (quarantined := quarantine_row()) is not None:
        # First, not last: `render` caps a section at 12 and appends "and N more", so an exemption
        # written at the end of a long debt list is an exemption nobody sees.
        debt.insert(0, quarantined)
    if deletions and not changed:
        debt.insert(
            0,
            Found(
                f"this change only deletes {len(deletions)} file(s): {', '.join(deletions[:3])}",
                f"git diff --name-only --diff-filter=D {base}",
                "the size and static gates read additions and modifications, not deletions,"
                " so nothing here measured them",
            ),
        )
    drift = tree_drift(check_sizes.changed_files("HEAD"))
    if drift:
        debt.append(drift)
    if gap:
        debt.append(
            Found(
                f"{len(gap)} changed test file(s) are outside verify_tally's manifest:"
                f" {', '.join(gap[:3])}",
                "uv run python scripts/verify_tally.py --diff",
                "TREES omits a tree make verify-fast runs, so coverage cannot count them",
            )
        )
    aliased = static_aliasing(stats, changed)
    if aliased:
        debt.append(aliased)
    if stats.leaked:
        debt.append(
            Found(
                f"{stats.leaked} base-tree static signature(s) came back with an escaped path",
                static_command,
                "so `fixed` is inflated and `introduced` can over-blame: static_delta",
            )
        )
    if stats.preexisting:
        debt.append(
            Found(
                f"{stats.preexisting} static signature(s) already red at {base}",
                static_command,
                "tree-wide, not this change's",
            )
        )
    return Basis(
        base=ref,
        base_sha=base_full,
        head_sha=head,
        ran=tuple(ran),
        missing=tuple(missing),
        introduced=tuple(introduced),
        at_base=tally.at_base,
        fixed=tally.fixed,
        unattributed=tally.unattributed,
        outside_scope=sized.outside,
        debt=tuple(debt),
        gaps=gaps,
        escalated=escalated,
        branch=_branch(),
        changed=changed,
        base_why=chosen.why,
        memory=memory_rows(head),
        unmeasured=tally.unmeasured,
        optional=(_sabotage(timeout),) if slow else (),
    )


def _merge(*groups: Sequence[Red], static: str, sizes: str) -> tuple[Red, ...]:
    """Every introduced failure once, each naming the gate that owns it and its fix.

    `static_delta` runs the size check too, so a file can reach this list twice with the
    same words; the first one that carries a detail wins, and the gates are keyed so a
    ruff code and a size breach on one file stay two separate failures.
    """
    owner = {static: "verify-static", sizes: "check-sizes", LAKE_COMMAND: "verify-fast"}
    merged: dict[tuple[str, str], Red] = {}
    for red in (red for group in groups for red in group):
        key = (red.name, red.gate)
        known = merged.get(key)
        if known is None or (not known.detail and red.detail):
            merged[key] = replace(red, fix=_fix_for(owner.get(red.command, "")))
    return tuple(merged.values())


def _fix_for(gate_id: str) -> str:
    """The catalogue's own one-line fix for the gate that produced a red, or nothing."""
    for gate in explain_gates.GATES:
        if gate.id == gate_id:
            return f"{gate_id}: {gate.fix}"
    return ""


def is_test_file(path: str) -> bool:
    """A python file pytest collects: a `test_*.py` under a `tests` directory."""
    return path.endswith(".py") and "/tests/" in path and Path(path).name.startswith("test_")


def modules_touched(changed: Sequence[str]) -> tuple[str, ...]:
    """The changed files clause 1 asks an owner-test question about: modules, never test files."""
    return tuple(path for path in changed if path.endswith(".py") and not is_test_file(path))


def tests_that_reach(changed: Sequence[str], files: Sequence[str]) -> tuple[str, ...]:
    """The test files this change needs measured: the ones that reach it, and its own tests.

    One owner for "which tests name this module": `verify_tally.tests_for`, the same answer
    its `--changed` selection uses. Only python modules contribute a name -- a `Makefile` or
    a doc has no module for a test to mention, and its stem would otherwise match a test file
    by accident. A test file the change edits is required coverage on its own, whether or not
    it names a module: a change to a test is measured by running that test.
    """
    named = modules_touched(changed)
    reached = set(verify_tally.tests_for(named, files)) if named else set()
    reached |= {path for path in changed if is_test_file(path)}
    return tuple(sorted(reached))


def manifest_gap(changed: Sequence[str], files: Sequence[str]) -> tuple[str, ...]:
    """Changed test files that the fast gate runs but this verdict cannot count.

    `verify_tally.TREES` says in a comment to keep it equal to the Makefile's pytest list;
    it names three trees and `make verify-fast` runs four, so `scripts/tests` is missing from
    the manifest every coverage number here is measured against. The manifest is
    `verify_tally`'s to fix; naming the gap is this file's job.
    """
    known = frozenset(files)
    return tuple(sorted(path for path in changed if is_test_file(path) and path not in known))


def tree_drift(uncommitted: Sequence[str]) -> Found | None:
    """The uncommitted edits, when there are any: the lake's runs describe HEAD, not these."""
    if not uncommitted:
        return None
    return Found(
        f"the working tree differs from HEAD in {len(uncommitted)} file(s)",
        "git status --porcelain",
        "the lake's runs at this sha describe the commit, not these edits",
    )


def static_aliasing(stats: StaticRead, changed: Sequence[str]) -> Found | None:
    """The base side of `static_delta` matching nothing, detected by an impossible count.

    A tree with nothing changed cannot have fixed a failure, so a nonzero `fixed` there is
    proof that base and current signatures are spelled differently -- measured on this host
    (`0 introduced, 15 pre-existing, 14 fixed` in a clean worktree). `fixed` and `introduced`
    are then unreliable; the error only ever runs one way, since a base signature that
    matches nothing can add to `introduced` and never remove from it, so this is disclosed
    and not fatal.
    """
    if changed or not (stats.fixed or stats.leaked):
        return None
    return Found(
        f"{stats.fixed} static signature(s) 'fixed' on a tree with nothing changed",
        STATIC_COMMAND.format(base="HEAD"),
        "the base side matched nothing: fixed and introduced are unreliable here",
    )


def _branch() -> str:
    with contextlib.suppress(BrokenBase):
        name = git("rev-parse", "--abbrev-ref", "HEAD")
        if name and name != "HEAD":
            return name
    return ""


def _sizes_detail(read: SizesRead, changed: int) -> str:
    if read.vacuous:
        return "green (vacuous: nothing changed, so nothing was checked)"
    parts = [f"{changed} changed file(s) checked", f"{len(read.introduced)} over budget"]
    if read.outside:
        parts.append(f"{len(read.outside)} outside every scope")
    return ", ".join(parts)


def _escalations(changed: Sequence[str], missing: list[Missing]) -> tuple[Escalated, ...]:
    """The changed paths the declared list says this gate cannot judge.

    `scripts/escalation_paths.json` is a review artefact beside the size budgets: a path on it
    means the evidence question has no answer, and the honest reply is "run verify-fast". A list
    that cannot be read is not "nothing escalates", so it becomes a Missing and the answer is
    UNKNOWN -- a gate that cannot name its own blind spot reads as green.
    """
    document = repo_root() / "scripts" / "escalation_paths.json"
    try:
        return read_escalations(document, changed)
    except EscalationError as reason:
        missing.append(
            Missing("escalation", document.name, f"the declared list cannot be read: {reason}")
        )
        return ()


def _sabotage(timeout: float) -> Ran:
    """`--slow`: does the guard set still bite? Optional evidence, never part of the bar."""
    code, text = gate(["scripts/sabotage.py"], timeout)
    return Ran(
        "sabotage",
        "uv run python scripts/sabotage.py",
        code,
        {
            0: "every guard bit",
            1: "a guard is silent",
            2: "not fully proved",
        }.get(code, f"exited {code}")
        + ": "
        + sabotage_summary(text),
    )


def sabotage_summary(text: str) -> str:
    """sabotage's own closing line: counts of guards that bit, not a row from its table.

    Its exit 2 means "nothing was proved", and on this tree it fires with `15/15 guards bit
    (15 BITE, 1 UNCOVERED)` -- one discovered guard has no mutation. A witness picked by
    "the first line with a bang in it" quoted a guard that bit as if it were a failure; the
    summary line is the number a reader can act on.
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        if line.startswith("sabotage:"):
            return line[:200]
    return lines[-1][:200] if lines else "no output"


class Usage(argparse.ArgumentParser):
    """argparse, but a mistyped flag exits 3: a code of its own, never 2.

    The tool answers in 0/1/2, and `make` collapses any failed recipe to 2, so a usage error
    sharing 2 with "unmeasurable" is the one confusion a caller cannot undo after the fact.
    """

    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        raise SystemExit(USAGE)


def main(argv: Sequence[str]) -> int:
    """Print the block, then exit 0 SAFE / 1 NOT SAFE / 2 UNKNOWN, or 3 for a usage error."""
    parser = Usage(
        prog="scripts/verdict.py",
        description="One block that answers: should I merge this change?",
    )
    parser.add_argument(
        "--base",
        default=None,
        metavar="REF",
        help="the ref this change merges into; default: this lane's claim, else the merge base",
    )
    parser.add_argument(
        "--lane", default=None, help="the lane whose claim is the base, when two share a checkout"
    )
    parser.add_argument(
        "--slow", action="store_true", help="also run the mutation (sabotage) guard set"
    )
    parser.add_argument("--json", action="store_true", help="the same facts for a machine")
    parser.add_argument(
        "--timeout", type=float, default=300.0, help="seconds one gate command may run"
    )
    args = parser.parse_args(list(argv))
    try:
        basis = gather(args.base, slow=args.slow, timeout=args.timeout, lane=args.lane)
    except BrokenBase as exc:
        said = Verdict("UNKNOWN", str(exc))
        print(said.line())
        print("(nothing was measured against that base, so nothing here may read as safe)")
        return exit_code(said.state)
    said = decide(basis)
    sys.stdout.write(as_json(said, basis) if args.json else render(said, basis))
    return exit_code(said.state)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
