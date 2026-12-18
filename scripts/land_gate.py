"""Re-run the integration gate *at* a landing's merge sha, so coverage names an object that lasts.

    uv run python scripts/land_gate.py --sha 965ad0f4d          # base: the landing's first parent
    uv run python scripts/land_gate.py --sha 965ad0f4d --base 1084f1eaa
    uv run python scripts/land_gate.py --sha 965ad0f4d --json   # the row, as one object

Why a sha and not "the tree": `make life` counts a landing as *covered* only when a gate run's sha
contains it, and `git rev-list -n 1 <sha> --not --all` decides whether that sha is reachable at
all. A run recorded on an unreachable object still answers `merge-base --is-ancestor`, so it covers
every landing below it -- and then `git gc` deletes the object and the coverage with it, leaving a
quoted number behind. Worse than `NOT MEASURED`, because someone reports it first. So this tool
runs the gate in a detached worktree **at the merge commit itself**: the row is a run at the
landing, its sha is on a ref by construction, and the answer survives any prune.

What it runs is the integration gate that tree defines -- not a suite substitute:

  1. `scripts/explain.py`                 the catalogue's own census: 0 unclassified
  2. `scripts/check_sizes.py --changed B --base B` no file past its budget, none over its ceiling
  3. `scripts/static_delta.py --base B`   no static failure this tree introduces

Each is recorded by `observe run land-gate`, which is the owner of a run row: the lake gets the
sha, the branch and the tree's own working state without this tool writing a run itself. The stage
is in `life_sources.GATE_STAGES`, so a green one also feeds `make life`'s coverage.

Exit: 0 every gate green, 1 a gate red (named), 2 the sha cannot be gated (unreachable, absent, a
worktree that will not open) -- refusing beats gating the wrong tree and calling it coverage.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]
from life_sources import (  # noqa: E402  # pyrefly: ignore[missing-import]
    REACHABLE,
    reachability,
)
from verdict_sources import sizes_argv  # noqa: E402  # pyrefly: ignore[missing-import]

#: Where a landing's checkout goes. Outside every worktree, so no source scan or `git status`
#: sees it, and named by sha, so a rerun finds the same tree instead of a second copy.
SCRATCH = Path(tempfile.gettempdir()) / "land-gate"
#: A gate over three static checks, not a suite: minutes would mean this is the wrong tool.
GATE_TIMEOUT = 1800.0

STAGE = "land-gate"

GATES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("explain", "scripts/explain.py", ()),
    ("check_sizes", "scripts/check_sizes.py", sizes_argv("{base}")[1:]),
    ("static_delta", "scripts/static_delta.py", ("--base", "{base}")),
)


def git(*args: str) -> str:
    """git's answer, or `''`: every caller here decides on an empty answer, never on a crash.

    A text helper, so it reads `text_out` -- the narrowed stdout of a text run -- instead of
    `str(ran.stdout)`, which would hand back the string `b'...'` the day someone ran this binary.
    """
    return proc_run(["git", "-C", str(ROOT), *args], timeout=120).text_out or ""


def full(sha: str) -> str:
    """The one object a short sha names, or `''` when it names none."""
    return git("rev-parse", "--verify", f"{sha}^{{commit}}").strip()


def checkout(sha: str, where: Path) -> Path:
    """A detached worktree at the sha, reused when the same sha is already there."""
    if (where / ".git").exists():
        head = proc_run(["git", "-C", str(where), "rev-parse", "HEAD"], timeout=120).text_out or ""
        if head.strip() == sha:
            return where
        git("worktree", "remove", "--force", str(where))
    where.parent.mkdir(parents=True, exist_ok=True)
    opened = proc_run(["git", "-C", str(ROOT), "worktree", "add", "--detach", str(where), sha])
    if not opened.ok:
        raise SystemExit(f"land_gate: cannot open a worktree at {sha[:9]}: {opened.stderr}")
    return where


def base_of(sha: str, given: str | None) -> str:
    """`--base`, else the landing's first parent: the integration tip it was merged onto.

    The first parent is the honest floor for "what did this landing change": `git diff sha^1 sha`
    is the landed work and nothing else, so a red is attributable to the landing instead of to
    everything the integration branch had accumulated behind it.
    """
    if given:
        return given
    return git("rev-parse", "--verify", "--quiet", f"{sha}^1").strip() or f"{sha}^"


def gate(tree: Path, base: str) -> tuple[int, dict[str, int]]:
    """Run the three gates inside `tree` under one recorded run; the per-gate codes are ours.

    The exit codes travel in a file outside the tree: `check_sizes --changed` counts untracked
    files, and a report dropped inside the checkout would become an input to the next gate.
    """
    codes = SCRATCH / f"{tree.name}.rc"
    codes.unlink(missing_ok=True)
    steps = [
        f'uv run python {script} {" ".join(flags).format(base=base)}; echo "{name}=$?" >> {codes}'
        for name, script, flags in GATES
    ]
    observed = proc_run(
        [
            "uv",
            "run",
            "python",
            "harness/bin/observe",
            "run",
            STAGE,
            "--",
            "sh",
            "-c",
            "\n".join([*steps, f"! grep -q '=[1-9]' {codes}"]),
        ],
        cwd=tree,
        timeout=GATE_TIMEOUT,
    )
    found: dict[str, int] = {}
    for line in codes.read_text(encoding="utf-8").splitlines() if codes.exists() else []:
        name, _, code = line.partition("=")
        found[name] = int(code) if code.isdigit() else 1
    return observed.code, found


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Run the integration gate at a landing's merge sha."
    )
    parser.add_argument("--sha", required=True, help="the merge commit to gate")
    parser.add_argument("--base", help="what to attribute against (default: the landing's parent)")
    parser.add_argument("--dir", help="where the detached worktree goes (default <tmp>/land-gate)")
    parser.add_argument("--keep", action="store_true", help="leave the worktree on disk to re-read")
    parser.add_argument("--json", action="store_true", help="the row as one object, for a ledger")
    args = parser.parse_args(argv)

    sha = full(args.sha)
    if not sha:
        print(f"land_gate: {args.sha} names no commit here", file=sys.stderr)
        return 2
    fate = reachability(ROOT, [sha]).get(sha)
    if fate != REACHABLE:
        # The gate the whole tool exists for: an unreachable sha covers the landings under it and
        # then disappears. Name which of the two it is -- a wrong sha and a deleted object differ.
        print(
            f"land_gate: refusing {sha[:9]}: {fate}: no ref reaches it, so a run there covers "
            "landings until git gc deletes the object",
            file=sys.stderr,
        )
        return 2

    base = base_of(sha, args.base)
    tree = checkout(sha, Path(args.dir) if args.dir else SCRATCH / sha[:12])
    code, found = gate(tree, base)
    if not args.keep:
        # A sweep of six landings is ~4.5 GB of venv and six entries in `git worktree list`; the
        # row is already in the lake, so the checkout has no remaining reader. `--keep` re-reads it.
        git("worktree", "remove", "--force", str(tree))
        git("worktree", "prune")
    row = {
        "sha": sha,
        "base": base,
        "tree": str(tree),
        "stage": STAGE,
        "gates": {name: found.get(name, 1) for name, _script, _flags in GATES},
        "recorded": found.get("explain") is not None,
        "exit": code,
    }
    if args.json:
        print(json.dumps(row, indent=2, sort_keys=True))
    else:
        gates = " · ".join(f"{name} {found.get(name, 1)}" for name, _script, _flags in GATES)
        kept = "kept" if args.keep else "removed after the run (--keep re-reads it)"
        print(f"land-gate {sha[:9]} reachable · base {base[:9]} · {gates}")
        print(f"  tree {tree} {kept} · lake run recorded: {row['recorded']} (stage {STAGE})")
    return 0 if code == 0 and all(value == 0 for value in row["gates"].values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
