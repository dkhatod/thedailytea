"""Which python files this lane changed, and against what: the set the scoped gate lints.

`git diff HEAD` answers "what have I not committed yet?", which is not the gate's question ("what
did this lane change?"). The two diverge exactly where the protocol bites: a lane commits every
~10 minutes, so on a clean tree the HEAD form selected 0 files, printed `the linters are skipped,
not passed`, and closed with `green`. Four lanes reported that run on 14 Dec; two hand-rolled
`make verify-static FILES=<six>` to get a real answer and one disclosed it had only measured a
dirty tree.

**The base is not re-derived here.** `scripts/verdict_base.py` owns "which commit does this lane
diff against" and answers in three ways, each with the clause that says which one it is: `--base`
from the caller, else the sha this checkout's live claim recorded, else `scripts/base_refusal.py`'s
`start_sha()` — the merge-base with the branch's own upstream (`@{upstream}`), never a hard-coded
`origin/main`. When the branch has no upstream the base is empty and this gate refuses exit 2 with
`pass BASE=<sha>`; it never falls back to a stale ref. `make verdict` and
`scripts/check_sizes.py --changed` read the same three answers, through that owner rather than
growing a fourth opinion.

**The file set is not re-derived either.** `quick_affected.changed_files` is the one owner of
"what changed" that `make verdict` counts coverage against: `git diff` for committed work plus
`git ls-files --others` for the file created five minutes ago that `git diff` cannot see.

Prints the space-separated repo-relative `.py` files on stdout and nothing else, because the
Makefile reads stdout as its file list; everything a human reads goes to stderr. `--print-base`
inverts that: the resolved ref on stdout, for the second gate the same target runs.

Exit: 0 with the list. An empty list is a measurement - this lane changes no python - and stderr
says what was compared, so the target's closing line can name the doc sweeps it did run instead of
calling a vacuous run `green`. 2 = refused: the base cannot be resolved, so nothing was measured.
An empty question is a refusal, not a pass.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def base_for(explicit: str | None) -> tuple[str, str, str]:
    """The ref to diff against, the clause that says why, and which of the three answers it is."""
    import base_refusal  # pyrefly: ignore[missing-import] - a sibling script
    import verdict_base  # pyrefly: ignore[missing-import] - a sibling script

    chosen = verdict_base.resolve(explicit)
    if chosen.source == "merge-base":
        # One owner for the default: base_refusal.start_sha(), not a ref of this script's own.
        start = base_refusal.start_sha()
        if not start:
            return "", base_refusal.no_start(), "merge-base"
        return start, chosen.why, "merge-base"
    return chosen.ref, chosen.why, chosen.source


def changed_python(base: str, root: Path | None = None) -> list[str]:
    """The `.py` files that differ from `base`, committed or not, that are still on disk.

    A removal is left out on purpose: `git diff` lists a deleted path and ruff cannot lint a file
    that is gone, so asking it to would turn a tidy lane into a red. `check_sizes.py --changed`,
    which the target runs right after this, drops the same paths with an ACMR diff instead; both
    answers are the same set, which is the point - the linters and the size gate must not scope
    differently.

    `root` defaults to the module's `ROOT` at call time, not at import: a `tmp_path` can never
    equal a path resolved at import, so a default argument would let a test prove the stub.
    """
    import quick_affected  # pyrefly: ignore[missing-import] - a sibling script

    here = ROOT if root is None else root
    return [
        rel
        for rel in quick_affected.changed_files(here, base, suffixes=(".py",))
        if (here / rel).is_file()
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base",
        metavar="REF",
        help="the ref this lane is against; default: the claim this checkout recorded, else the "
        "upstream merge-base via scripts/base_refusal.py::start_sha(); a branch with no upstream "
        "refuses (scripts/verdict_base.py owns the claim and prints the reason)",
    )
    parser.add_argument(
        "--print-base",
        action="store_true",
        help="print the resolved ref instead of the file list",
    )
    args = parser.parse_args(argv)
    import base_refusal  # pyrefly: ignore[missing-import] - a sibling script
    import verdict_base  # pyrefly: ignore[missing-import] - a sibling script

    ref, why, source = base_for(args.base)
    if not ref:
        print(
            f"static-changed: refused, nothing was measured — NOT MEASURED: {why}", file=sys.stderr
        )
        return 2
    if args.print_base:
        print(ref)
        return 0
    print(f"static-changed: comparing {ref} with the working tree ({why})", file=sys.stderr)
    if source == "merge-base":
        # No claim here, so the set is the whole branch: measured 15 Dec, 709 python files of
        # other lanes' work and 4 pyrefly errors none of them this lane's. Say it, and say what
        # narrows it - a lane cannot tell its own red from the branch's without the base.
        print(
            "static-changed: no claim in this checkout, so that is every commit since main - "
            f"pass {base_refusal.RULE} (BASE=<sha>; `git merge-base HEAD @{{upstream}}` prints "
            "it) to select only its own files",
            file=sys.stderr,
        )
    try:
        files = changed_python(ref)
    except SystemExit as refused:
        # A base this clone cannot diff against is a question with no answer, so the run refuses
        # instead of returning an empty set that reads as "nothing to lint, all good". One line,
        # because the reader is a lane and `make selftest` grades the *last* line it printed: git's
        # multi-line usage hint would be the sentence a red refusal showed instead of this one.
        reason = str(refused.code).splitlines()[0] if refused.code else "no reason given"
        print(f"static-changed: refused, nothing was measured - {reason}", file=sys.stderr)
        return 2
    if not files:
        print(
            f"static-changed: 0 python file(s) differ from {ref} - no linter has anything to check",
            file=sys.stderr,
        )
        return 0
    if refusal := base_refusal.stale_guess(verdict_base.Base(ref, why, source), len(files)):
        # The widening that made this the wrong tree: measured 15 Dec on this feature line, the
        # bare target selected 735 python files of other lanes' work (1 082 commits behind HEAD)
        # and tripped 34 latent pyrefly errors their own nearer bases never reach, so a lane could
        # not tell its own red from the line's. One clause for both gates, in `base_refusal`:
        # `verify-changed` asks the same question one layer up and refuses in the same words.
        print(f"static-changed: refused, nothing was measured - {refusal}", file=sys.stderr)
        return 2
    print(" ".join(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
