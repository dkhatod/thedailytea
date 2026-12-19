"""One job, one table: every proof for one commit, in a tree at that commit.

Measured 14 Dec 2026: one commit's proofs cost a lane **five** background jobs (`j258`, `j262`,
`j265`, `j268` plus two reds captured in-tree), and the lane then assembled its verdict by hand
from five finish messages. Each said "passed"; none said whether *the commit* was right.

    make verify-commit SHA=<sha>            # the base is VC_BASE, default origin/main

    verify-commit 7b870682f  base 1d11c91a3  tree /tmp/verify-commit-…  (2.0 s + 1.0 s to make)
      static_delta --base 1d11c91a3                PASS    5.9 s  0 introduced, 0 pre-existing
      pytest 4 touched file(s)                     PASS    5.5 s  62 passed
      ruff / format / pyrefly (3 changed file(s))  PASS    0.2 s  3 changed file(s) clean
      check_sizes --changed 1d11c91a3              PASS    0.4 s  0 over budget, 0 over ceiling
      census (make explain)                        PASS    0.2 s  0 unclassified
      docs guards                                  PASS    1.0 s  2 guards clean
      VERDICT: GREEN (6/6)
      full output: .cache/verify-commit/7b870682f

**In a detached tree at the sha** (`git coworktree add --detach`, then `uv sync`): the shared
checkout's numbers include every other lane's uncommitted work, so `check_sizes` and
`static_delta` there measure a tree nobody committed. `worktree_provision` opens it: the wrapper
when installed, else plain `git worktree add` plus a copy of `.worktreeinclude`'s entries, so
`harness-local/corpus` travels and corpus-gated tests run rather than `SKIPPED` (a skip reads as
green - the false-green class `scripts/defect_replay.py` paid for). Measured: 2.3 s to make, 1.1 s
to sync, on APFS-shared blocks; the header prints both seconds so the cost is budgeted, not hidden.

**The selection is derived, never listed**: `verify_tally` owns the join from a changed module to
the test files that reach it, and this table asks it (`select`). A hand-written selection is the
thing that goes stale.

**A reader, not a gate** (`make explain ARGS=verify-commit`): exit **0** whenever the table is
produced, whatever its verdict; exit **2** when the tool could not measure (an unknown sha, a base
this repository does not have, a tree that could not be made) and **3** for a usage error. A red
row quotes the first failing line verbatim, and the whole of that proof's output is kept in
`.cache/verify-commit/<sha>/` beside it.

Each proof is one row, and each row carries its exit code and its cost. That is the whole design:
the finish message *is* the evidence, so there is no second pass to reconcile.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# `scripts/` is not a package on pyrefly's search path and the harness is, so the repo root goes on
# the path for `harness.core.proc` — the same two lines `verify_tally` opens with.
sys.path.insert(0, str(ROOT))

import verify_tally  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
import worktree_provision  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from verdict_sources import sizes_argv  # noqa: E402  # pyrefly: ignore[missing-import]
from verify_stages import stage_env  # noqa: E402  # pyrefly: ignore[missing-import]

# ^ `scripts/` is not on pyrefly's search path (pyproject lists harness/bin and edition_reel), so a
# sibling import is unresolved to the type checker while working fine at run time — the same shape
# as `verify_tally`'s `harness.core.proc` import above.

#: A usage error: the table was never asked for.
USAGE = 3
#: The tool could not measure, so every number below would be a guess.
TOOL_FAILURE = 2
#: Seconds one proof may run. A row that never finished is red, and the table still prints.
TIMEOUT_S = 600.0
#: Syncing the tree is not a proof; it gets its own, larger budget (making it is the helper's).
SYNC_TIMEOUT_S = 600.0

#: How each tool spells "here is the failure". A red quotes this line verbatim, so the pattern is
#: per proof: the alternative is a summary, which is the thing this table exists to replace.
RED_LINE = {
    "static_delta": r"^\s{4}\S",
    "pytest": r"^\S+\.py:\d+: .+|^(?:FAILED|ERROR) \S",
    "ruff check": r"^\S+:\d+:\d+: [A-Z]+[0-9]+",
    "ruff format": r"would be reformatted|Would reformat",
    "pyrefly": r"^(?:ERROR|WARNING) .*\[[a-z-]+\]$",
    "check_sizes": r"^size: \S+: \d+ lines",
    "census": r"\d+ make targets .*? \d+ unclassified",
    "docs": r"\S: \S",
    "frontend": r"^error TS\d+|^Error: ",
}


@dataclass(frozen=True)
class Ctx:
    """What every proof is given: the tree at the sha, the base, and what changed in it."""

    tree: Path
    base: str
    python: tuple[str, ...] = ()
    tests: tuple[str, ...] = ()
    frontend: tuple[str, ...] = ()

    @property
    def linted(self) -> tuple[str, ...]:
        """The changed python files that still exist: a deletion has no bytes to lint.

        Measured 14 Dec 2026: the raw changed list carried `backend/app/composition/pin.py`,
        which the commit had deleted, and `ruff check` answered `E902 No such file or directory`
        — a red for the selector's mistake. The test files that named it stay selected, because
        that owner test is exactly the one that must fail when nobody updated it.
        """
        return tuple(one for one in self.python if (self.tree / one).exists())


@dataclass(frozen=True)
class Answer:
    """What one proof answered: its exit code, the row's one fact, and everything it printed."""

    code: int
    detail: str
    text: str = ""
    red: str = ""


@dataclass(frozen=True)
class Row:
    """One line of the table, after measuring."""

    label: str
    status: str  # PASS or RED
    seconds: float
    detail: str
    red: str = ""
    slug: str = ""
    text: str = ""


@dataclass(frozen=True)
class Prepared:
    """A tree at the sha: where it is, and the two waits that cost."""

    path: Path
    made: float
    synced: float


@dataclass(frozen=True)
class Proof:
    """One row of the table: its name, how it answers, what a red looks like, its material."""

    label: Callable[[Ctx], str]
    measure: Callable[[Ctx, Callable[..., proc.Ran], float], Answer]
    pattern: str = ""
    material: Callable[[Ctx], bool] = lambda ctx: True


class ToolFailure(Exception):
    """The tool could not measure. Never a verdict about the tree."""


def _uv(*args: str) -> list[str]:
    """The tree's environment, already synced: `--no-sync` stops a row re-resolving it."""
    return ["uv", "run", "--no-sync", *args]


def red_line(text: str, pattern: str) -> str:
    """The first *line* of a red proof's output that names the failure, verbatim.

    Nothing matched still quotes the last non-empty line: a red with no quote would be the
    summary this table exists to avoid, and an empty quote would read as "nothing to see"
    (`re.search` returns the matched prefix, so the line is taken around it — quoting
    `FAILED b` for a pattern that matched `FAILED b` is the bug this comment replaces).
    """
    match = re.search(pattern, text, re.MULTILINE) if pattern else None
    if match:
        start = text.rfind("\n", 0, match.start()) + 1
        end = text.find("\n", match.start())
        return text[start : end if end != -1 else len(text)].strip()
    said = [line.strip() for line in text.splitlines() if line.strip()]
    return said[-1] if said else ""


def proof_env() -> dict[str, str]:
    """Our environment without what *our* make exported, which no proof should inherit.

    A command-line variable (`make verify-commit ARGS='--timeout 60'`) is exported into every
    recipe make starts, so the tree's own `make explain` would receive `ARGS=--timeout 60`, run
    `scripts/explain.py --timeout 60`, and exit 2 on argparse — measured 14 Dec 2026 on the real
    PR-sized diff, where the census row read `no census line in the output` for a tree whose
    census was 0. `MAKEFLAGS`/`MFLAGS` come from `verify_stages.stage_env`, their one owner.
    """
    env = stage_env()
    for key in ("ARGS", "SHA", "VC_BASE"):
        env.pop(key, None)
    return env


def portable(red: str, tree: Path) -> str:
    """The quote names the file the way the tree does, not through the disposable tree's path.

    `--tb=line` under xdist prints the resolved path, with the disposable tree's own prefix
    (`/private/var/…/<run>/tree/`) in front of the file the tree does carry, and the tree is
    deleted when the run ends, so the quote would name a directory a reader cannot open. Both
    spellings are stripped because on macOS `/var/…` and `/private/var/…` are one tree.
    """
    for spelling in sorted({str(tree), os.path.realpath(str(tree))}, key=len, reverse=True):
        prefix = f"{spelling}/"
        if red.startswith(prefix):
            return red[len(prefix) :]
    return red


def _introduced(text: str) -> tuple[int, int]:
    """The delta's two counts, summed over its four checks: `(introduced, pre-existing)`."""
    return (
        sum(int(one) for one in re.findall(r"(\d+) introduced,", text)),
        sum(int(one) for one in re.findall(r"(\d+) pre-existing", text)),
    )


def _static_delta(ctx: Ctx, run: Callable[..., proc.Ran], timeout: float) -> Answer:
    """`scripts/static_delta.py --base` directly: the `make` form double-prefixes the ref.

    `make verify-static-delta BASE=origin/main` becomes `origin/origin/main` and exits 2 (recon,
    14 Dec 2026), so the script is called and the trap is never armed.
    """
    script = ctx.tree / "scripts" / "static_delta.py"
    ran = run(_uv("python", str(script), "--base", ctx.base), cwd=ctx.tree, timeout=timeout)
    introduced, preexisting = _introduced(ran.output)
    return Answer(ran.code, f"{introduced} introduced, {preexisting} pre-existing", ran.output)


def _pytest(ctx: Ctx, run: Callable[..., proc.Ran], timeout: float) -> Answer:
    """One pytest over the derived selection, `-x`: the first red is the one the table quotes."""
    if not ctx.tests:
        return Answer(0, "no test file reaches the changed modules")
    ran = run(
        [
            *_uv("pytest", *ctx.tests),
            "-x",
            "-q",
            # The full failing line. Without it `-q`'s short summary truncates the reason to fit a
            # terminal line (`- Ass...`, measured 14 Dec 2026), which is a summary, not evidence.
            "--tb=line",
            "-m",
            "not slow",
            "-n",
            "auto",
            "--dist",
            "loadfile",
            "-p",
            "no:randomly",
        ],
        cwd=ctx.tree,
        timeout=timeout,
    )
    counts = {
        word: int(number)
        for number, word in re.findall(r"(\d+) (passed|failed|error|errors|skipped)", ran.output)
    }
    said = ", ".join(
        f"{counts[one]} {one}" for one in ("passed", "failed", "error", "errors") if one in counts
    )
    return Answer(ran.code, said or "not one test reported", ran.output)


#: The three linters, in the order `SCOPED_STATIC` runs them, each with its own red shape.
LINTERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ruff check", ("ruff", "check")),
    ("ruff format", ("ruff", "format", "--check")),
    ("pyrefly", ("pyrefly", "check")),
)


def _lint(ctx: Ctx, run: Callable[..., proc.Ran], timeout: float) -> Answer:
    """ruff, format and pyrefly over the changed files — the tree-wide form is known-red."""
    files = ctx.linted
    if not files:
        return Answer(0, "no python changed — the linters are skipped, not passed")
    said: list[str] = []
    for name, argv in LINTERS:
        ran = run(_uv(*argv, *files), cwd=ctx.tree, timeout=timeout)
        said.append(ran.output)
        if ran.code:
            text = "".join(said)
            return Answer(
                ran.code,
                f"{name} red over {len(files)} changed file(s)",
                text,
                red_line(text, RED_LINE[name]),
            )
    return Answer(0, f"{len(files)} changed file(s) clean", "".join(said))


def _check_sizes(ctx: Ctx, run: Callable[..., proc.Ran], timeout: float) -> Answer:
    """The lane's size answer for the files this commit touched, measured against its base."""
    ran = run(_uv("python", *sizes_argv(ctx.base)), cwd=ctx.tree, timeout=timeout)
    summary = re.search(
        r"(\d+) changed file\(s\) checked, (\d+) over budget, (\d+) over ceiling", ran.output
    )
    if summary is None:
        vacuous = "vacuous" in ran.output
        detail = "nothing changed, so nothing was checked" if vacuous else "no summary line"
        return Answer(ran.code, detail, ran.output)
    debt = re.search(r"(\d+) file\(s\) over the hard ceiling at their recorded budget", ran.output)
    detail = f"{summary[2]} over budget, {summary[3]} over ceiling"
    return Answer(ran.code, detail + (f" ({debt[1]} named debt)" if debt else ""), ran.output)


def _census(ctx: Ctx, run: Callable[..., proc.Ran], timeout: float) -> Answer:
    """`make explain`'s census line, **parsed**: it is line 2 of 4, so a `tail` drops it.

    Twice on 14 Dec 2026 a `tail` of this output silently lost the answer. The last number is the
    drift — a target nobody classified — so a nonzero one is red even when make exits 0.
    """
    ran = run(
        [shutil.which("make") or "make", "--no-print-directory", "explain"],
        cwd=ctx.tree,
        timeout=timeout,
        env=proof_env(),
    )
    found = re.search(r"(\d+) make targets .*? (\d+) unclassified", ran.output)
    if found is None:
        return Answer(ran.code, "no census line in the output", ran.output)
    drift = int(found[2])
    return Answer(ran.code or (1 if drift else 0), f"{drift} unclassified", ran.output)


def _docs(ctx: Ctx, run: Callable[..., proc.Ran], timeout: float) -> Answer:
    """The two doc sweeps `SCOPED_STATIC` carries: a lost heading, and a page past its date."""
    said: list[str] = []
    for name in ("check_doc_headings.py", "check_doc_freshness.py"):
        argv = _uv("python", str(ctx.tree / "scripts" / name))
        if name == "check_doc_headings.py":
            argv += ["--base", ctx.base]
        ran = run(argv, cwd=ctx.tree, timeout=timeout)
        said.append(ran.output)
        if ran.code:
            text = "".join(said)
            return Answer(ran.code, f"{name} red", text, red_line(text, RED_LINE["docs"]))
    return Answer(0, "2 guards clean", "".join(said))


def _frontend(ctx: Ctx, run: Callable[..., proc.Ran], timeout: float) -> Answer:
    """`npm run check` in the tree — the row that stops a frontend-only commit reading green."""
    ran = run(
        [shutil.which("npm") or "npm", "run", "check"],
        cwd=ctx.tree / "frontend",
        timeout=timeout,
    )
    detail = f"{len(ctx.frontend)} changed file(s) type-checked"
    return Answer(ran.code, detail if ran.code == 0 else "svelte-check red", ran.output)


#: The table, in the order a reader wants it: attribution, the suite, the linters, the sizes, the
#: catalogue, the docs, and the frontend row — which appears only when frontend files changed, so
#: a frontend-only commit cannot print six green rows while `npm run check` never ran.
PROOFS: tuple[Proof, ...] = (
    Proof(
        lambda ctx: f"static_delta --base {ctx.base}",
        _static_delta,
        RED_LINE["static_delta"],
    ),
    Proof(lambda ctx: f"pytest {len(ctx.tests)} touched file(s)", _pytest, RED_LINE["pytest"]),
    Proof(lambda ctx: f"ruff / format / pyrefly ({len(ctx.linted)} changed file(s))", _lint),
    Proof(
        lambda ctx: f"check_sizes --changed {ctx.base} --base {ctx.base}",
        _check_sizes,
        RED_LINE["check_sizes"],
    ),
    Proof(lambda ctx: "census (make explain)", _census, RED_LINE["census"]),
    Proof(lambda ctx: "docs guards", _docs),
    Proof(
        lambda ctx: f"frontend check ({len(ctx.frontend)} changed file(s))",
        _frontend,
        RED_LINE["frontend"],
        material=lambda ctx: bool(ctx.frontend),
    ),
)


def resolve(ref: str, *, root: Path, run: Callable[..., proc.Ran] = proc.run) -> str:
    """The commit `ref` names, or a `ToolFailure` that prints the ref and cannot be mistaken."""
    ran = run(["git", "rev-parse", "--verify", f"{ref}^{{commit}}"], cwd=root, timeout=60)
    if ran.code:
        said = ran.output.strip().splitlines()
        raise ToolFailure(f"cannot resolve {ref!r}: {said[-1] if said else 'no such ref'}")
    if not isinstance(ran.stdout, str):
        raise ToolFailure(f"cannot resolve {ref!r}: git answered in bytes, not text")
    return ran.stdout.strip()


def select(tree: Path, base: str) -> Ctx:
    """What changed in `tree` against `base`, and the tests that reach it — `verify_tally`'s join.

    Three questions to one owner: the changed python files (the join's input), the test files that
    reach them (`tests_for`, so a hand-written list cannot rot), and the changed frontend files
    (the same git call with another suffix).
    """
    changed = verify_tally.changed_paths(base, root=tree)
    return Ctx(
        tree=tree,
        base=base,
        python=tuple(changed),
        tests=tuple(verify_tally.tests_for(changed, verify_tally.test_files(root=tree), root=tree)),
        frontend=tuple(verify_tally.changed_paths(base, root=tree, suffixes=(".svelte", ".ts"))),
    )


def prepare_tree(
    sha: str, *, run: Callable[..., proc.Ran] = proc.run, root: Path = ROOT
) -> Prepared:
    """A detached tree at `sha` in `/tmp`, synced, plus what making it cost.

    `git coworktree add` (the house wrapper, APFS block sharing) rather than `git worktree add`:
    its `.worktreeinclude` carries `.env` and `harness-local/corpus`, and a tree without the
    corpus turns corpus-gated tests into `SKIPPED` — plain `git worktree` is the fallback where
    the wrapper is absent (a runner's git), and its SKIPPED rows name what the include cost.
    """
    holder = Path(tempfile.mkdtemp(prefix=f"verify-commit-{sha[:8]}-"))
    path = holder / "tree"
    started = time.monotonic()
    ran = worktree_provision.add_tree(path, sha, root=root, run=run)
    if ran.code:
        said = ran.output.strip().splitlines()
        raise ToolFailure(
            f"no detached tree at {sha[:9]}: {said[-1] if said else f'exit {ran.code}'}"
        )
    made = time.monotonic() - started
    started = time.monotonic()
    if (path / "pyproject.toml").exists():
        synced = run(["uv", "sync", "-q"], cwd=path, timeout=SYNC_TIMEOUT_S)
        if synced.code:
            raise ToolFailure(f"uv sync failed in {path}: {synced.output.strip()[:200]}")
    return Prepared(path=path, made=made, synced=time.monotonic() - started)


def drop_tree(prepared: Prepared, *, root: Path = ROOT) -> None:
    """Remove the tree this run made — and nothing else.

    A linked worktree is the only kind of directory that has a `.git` *file*, so a path without
    one is somebody else's directory and is left alone. The proof tree is disposable; a caller's
    is not.
    """
    path = prepared.path
    if not (path / ".git").is_file():
        return
    proc.run(["git", "worktree", "remove", "--force", str(path)], cwd=root, timeout=120)
    shutil.rmtree(path.parent, ignore_errors=True)
    proc.run(["git", "worktree", "prune"], cwd=root, timeout=120)


def measure(
    proof: Proof, ctx: Ctx, *, run: Callable[..., proc.Ran], timeout: float, index: int
) -> Row:
    """Run one proof, time it, and turn its answer into a row. A timeout is red, never a pass."""
    label = proof.label(ctx)
    started = time.monotonic()
    answer = proof.measure(ctx, run, timeout)
    seconds = time.monotonic() - started
    slug = f"{index:02d}-{re.sub('[^a-z0-9]+', '-', label.lower()).strip('-')[:40]}"
    if answer.code == proc.TIMEOUT:
        return Row(label, "RED", seconds, f"TIMED OUT after {timeout:.0f} s", slug=slug)
    if answer.code == 0:
        return Row(label, "PASS", seconds, answer.detail, slug=slug, text=answer.text)
    red = portable(answer.red or red_line(answer.text, proof.pattern), ctx.tree)
    return Row(label, "RED", seconds, answer.detail, red, slug, answer.text)


def render(sha: str, base: str, prepared: Prepared, rows: Sequence[Row]) -> str:
    """The table, as one block of text: the only artefact a reader needs."""
    width = max([len(row.label) for row in rows] + [36])
    lines = [
        f"verify-commit {sha[:9]}  base {base}  tree {prepared.path}"
        f"  (made {prepared.made:.1f} s, synced {prepared.synced:.1f} s)"
    ]
    for row in rows:
        lines.append(
            f"  {row.label.ljust(width)}  {row.status}  {row.seconds:5.1f} s  {row.detail}"
        )
        if row.red:
            lines.append(f"    {row.red}")
    reds = [row for row in rows if row.status == "RED"]
    if reds:
        lines.append(f"  VERDICT: RED ({len(reds)}/{len(rows)}): {reds[0].red or reds[0].detail}")
    else:
        lines.append(f"  VERDICT: GREEN ({len(rows)}/{len(rows)})")
    return "\n".join(lines)


def verdicts(ctx: Ctx) -> list[Proof]:
    """The proofs that have material in this tree: the frontend row is absent without it."""
    return [proof for proof in PROOFS if proof.material(ctx)]


def _args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True, description=__doc__.splitlines()[0])
    parser.add_argument("--sha", default="", metavar="SHA", help="the commit to prove")
    parser.add_argument(
        "--base",
        default="origin/main",
        metavar="REF",
        help="the integration ref to attribute against (default: origin/main)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=TIMEOUT_S,
        metavar="SECONDS",
        help=f"how long one proof may run before its row says TIMED OUT (default {TIMEOUT_S:.0f})",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    *,
    run: Callable[..., proc.Ran] = proc.run,
    prepare: Callable[..., Prepared] = prepare_tree,
    select_ctx: Callable[[Path, str], Ctx] = select,
    logs: Path | None = None,
    root: Path = ROOT,
) -> int:
    """Print the table for one commit. 0 when it was produced; 2 when it could not be; 3 usage."""
    args = _args(argv)
    if not args.sha.strip():
        print(
            "verify-commit: SHA=<sha> is required, e.g. `make verify-commit SHA=HEAD`",
            file=sys.stderr,
        )
        return USAGE
    try:
        sha = resolve(args.sha, root=root, run=run)
        resolve(args.base, root=root, run=run)
        prepared = prepare(sha, run=run, root=root)
    except ToolFailure as why:
        print(f"verify-commit: TOOL FAILURE — {why}", file=sys.stderr)
        return TOOL_FAILURE
    directory = logs or ROOT / ".cache" / "verify-commit" / sha[:9]
    try:
        ctx = select_ctx(prepared.path, args.base)
        rows = [
            measure(proof, ctx, run=run, timeout=args.timeout, index=index)
            for index, proof in enumerate(verdicts(ctx), start=1)
        ]
        directory.mkdir(parents=True, exist_ok=True)
        for row in rows:
            (directory / f"{row.slug}.log").write_text(
                f"{row.label}\n{row.status} {row.detail}\n\n{row.text}", encoding="utf-8"
            )
        print(render(sha, args.base, prepared, rows))
        if not ctx.python and not ctx.frontend:
            print(
                f"  VACUOUS: {sha[:9]} has no change against {args.base}, so every row measured an"
                " empty set — this says the tree is clean, not that the commit is proved"
            )
        print(f"  full output: {directory}")
    finally:
        drop_tree(prepared, root=root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
