#!/usr/bin/env python
"""Text search with one working invocation: it names the binary it used, or it refuses.

The defect, measured three times in one night: bare `rg` returned **127** in the shell lanes run
in, while `command -v rg` succeeded. Empty stdout and 127 read exactly like "no matches" — one
lane nearly wrote "no file mentions rank", another got 33 of 40 hits from `node_modules` because
its grep was not git-aware, and `make search-selftest` (which would have printed `exit 127 … not
an empty answer`) was never typed, because nothing told it the command existed at the moment it
needed it. So the rule lives at the point of use, not only in a checker a lane must remember:

    make search TERM=rank                    # the one command; `ARGS=` passes tool flags
    uv run python scripts/repo_search.py rank

Three things happen before a lane sees an answer, and each one is a defect this file removes.

**Resolution is by running, not by looking.** `command -v rg` resolving is not `rg` working, so
each candidate is probed with `--version` and skipped when the probe fails. The order is `rg` on
`PATH`, the absolute `~/.pi/agent/bin/rg`, `git grep`, `grep -rn`; the first that runs is
printed with what it hides. When none runs the command **refuses with exit 2 and says "the search
did not run"** — never an empty result that could be a no-op.

**A miss needs a control.** Before reporting that a pattern is absent, the same binary searches the
same tree for a phrase known to be present (`check_search_truth.PRESENT_PHRASE` in
`PRESENT_FILE` — one owner for that pair, so `make search-selftest` and this command cannot
disagree about what "known present" means). No control, no miss: exit 2, because a blind search is
the only thing that can imitate an absence.

**What it skips, it says.** `harness-local/` is gitignored and 30 GB of evidence sits under it, so
every default search hides trees; a hidden tree nobody mentions is the `harness-local/` incident
over again (a root `rg` could not see the standard that governs the repo). The honour line names
the ignore files in play and what they hide, `ARGS=--no-ignore` is the way out, and the `grep -rn`
fallback states that it honours no ignore file at all — over-inclusion, never a silent omission.

Exit 0 the search ran and answered (hits, or a miss the control proved) · 2 the search did not run,
which is never "no matches".
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # `harness.core.proc` and `scripts.found_nothing` are the one owners
sys.path.insert(0, str(ROOT / "scripts"))  # sibling scripts import bare, as `concepts.py` does

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

from scripts.check_search_truth import (  # noqa: E402  # one owner for the pair
    PRESENT_FILE,
    PRESENT_PHRASE,
)
from scripts.found_nothing import (  # noqa: E402  # one owner for the empty-result sentence
    found_nothing,
)

EXIT_ANSWERED = 0
EXIT_NOT_RUN = 2

#: The absolute fallback, because a lane's `PATH` is not always a shell's. Named as data so the
#: probe tests whether it *runs*, not whether the file exists. Resolved from the running user's own
#: home at import, never written down: the path is the same fact on every machine, and a committed
#: home directory is a personal identifier `make verify-docs` refuses.
ABS_RG = str(Path.home() / ".pi" / "agent" / "bin" / "rg")

#: What the `grep -rn` last resort excludes by name. It honours no ignore file, so this list is the
#: whole of its hygiene and it names itself in the honour line; a heavier list would be a second
#: ignore engine, which is the thing `rg` already is.
GREP_EXCLUDES = ("node_modules", ".venv", ".git", "__pycache__", ".cache")

#: The ignore files a ripgrep-class tool reads, in precedence order, and the trees they hide here.
IGNORE_FILES = (".rgignore", ".ignore", ".gitignore")
HIDDEN_TREES = (
    "harness-local/ (its cache, corpus, evidence, runs, scratch and review)",
    "*.jsonl",
    "node_modules/",
    ".venv/",
)


@dataclass(frozen=True)
class Tool:
    """A candidate search binary: how to prove it runs, how to ask it, and what it hides."""

    name: str
    spec: str  # the executable or two-word command, as a person would type it
    honour: str  # one sentence: what this tool refuses to walk

    def probe(self) -> list[str]:
        """The argv that proves the tool *runs*; `command -v` proves only that it exists."""
        return [*self.spec.split(), "--version"]

    def argv(self, term: str, flags: list[str]) -> list[str]:
        """The search itself. `--` first, so a term starting with `-` is a term and not a flag.

        The style follows the **basename**, because the absolute `~/.pi/agent/bin/rg` is the same
        ripgrep as the one on `PATH` and a test's stub `rg` is the same tool that fails.
        """
        words = self.spec.split()
        word = words[-1].rsplit("/", 1)[-1]
        if word == "rg":
            return [*words, "-n", *flags, "--", term, "."]
        if word == "git":
            return [*words, "grep", "-n", "-I", "--no-color", *flags, "--", term]
        excludes = [f"--exclude-dir={name}" for name in GREP_EXCLUDES]
        return [*words, "-rn", "-I", *excludes, *flags, "--", term, "."]


def rg_honour(prefix: str) -> str:
    """One sentence per ripgrep-class binary, rendering the same hidden set from `HIDDEN_TREES`."""
    files = "/".join(IGNORE_FILES)
    hidden = ", ".join(HIDDEN_TREES)
    return f"reads {files}; hides {hidden} · ARGS=--no-ignore walks them ({prefix})"


def default_tools() -> list[Tool]:
    """The resolution order: `rg` on `PATH`, the absolute `rg`, `git grep`, `grep -rn`.

    The first two are the same tool because they fail differently: `PATH` resolves to a wrapper
    that can exit 127 while the absolute binary beside the agent is fine.
    """
    return [
        Tool("rg (PATH)", "rg", rg_honour("PATH")),
        Tool(f"rg ({ABS_RG})", ABS_RG, rg_honour("absolute")),
        Tool(
            "git grep",
            "git",
            "git grep reads .gitignore but only the files git tracks - untracked work is invisible",
        ),
        Tool(
            "grep -rn",
            "grep",
            f"honours NO ignore file: excludes only {', '.join(GREP_EXCLUDES)}, so it "
            "walks harness-local/ and every untracked tree as well",
        ),
    ]


def tools() -> list[Tool]:
    """The candidate list, `TDTOBS_SEARCH_TOOLS` overriding it so a test can prove the fallback.

    One sentence, one outcome: colon-separated specs replace the order, so `rg:grep` drops
    `git grep` and a temp directory of stubs proves both the fallthrough and the all-missing
    refusal without touching this host's binaries. The style follows the spec's last word, so a
    `rg` that exits 127 behaves like `rg` and not like a stub nobody can recognise.
    """
    override = os.environ.get("TDTOBS_SEARCH_TOOLS", "").strip()
    if not override:
        return default_tools()
    specs = [spec.strip() for spec in override.split(":") if spec.strip()]
    return [
        Tool(
            label(spec),
            spec,
            rg_honour(spec) if spec.rsplit("/", 1)[-1] == "rg" else "its own ignore behaviour",
        )
        for spec in specs
    ]


def label(spec: str) -> str:
    """`rg (/abs/rg)` for a path, the bare word for a name: one shape on the honour line."""
    return f"{spec.rsplit('/', 1)[-1]} ({spec})" if "/" in spec else spec


@dataclass(frozen=True)
class Ran:
    """One search, or the reason nothing ran. `refused` is never folded into an answer."""

    tool: Tool | None
    code: int
    lines: list[str]
    stderr: str

    @property
    def refused(self) -> bool:
        """Exit codes above 1 mean the tool failed; `rg` and `grep` agree that 1 is a miss."""
        return self.tool is None or self.code not in (0, 1)


def resolve(candidates: list[Tool], root: Path) -> tuple[Tool | None, list[str]]:
    """The first candidate whose `--version` runs, and the ones that did not.

    A skipped candidate is returned rather than logged, because "which one did not work" is the
    fact the lane needed and got from nobody: the old instruction was an absolute path in a brief.
    """
    skipped: list[str] = []
    for tool in candidates:
        ran = proc.run(tool.probe(), cwd=root, timeout=30)
        if ran.code == 0:
            return tool, skipped
        skipped.append(f"{tool.name}: exit {ran.code} on `{' '.join(tool.probe())}`")
    return None, skipped


def run(tool: Tool, term: str, flags: list[str], root: Path) -> Ran:
    """Ask the resolved tool once and keep the code, the lines and the stderr apart."""
    ran = proc.run(tool.argv(term, flags), cwd=root, timeout=180)
    return Ran(
        tool, ran.code, [line for line in ran.stdout.splitlines() if line], ran.stderr.strip()
    )


def control_found(tool: Tool, root: Path) -> tuple[bool, str]:
    """Did the *same* binary, in the *same* tree, name the file that holds the known phrase?

    The phrase and its file are `check_search_truth`'s, so `make search-selftest` and this command
    cannot disagree about what a search that works looks like. A witness file that has moved is
    reported as a witness problem, not as a blind search, because the two need different fixes.
    """
    if not (root / PRESENT_FILE).is_file():
        return False, f"the control's witness {PRESENT_FILE} is not in this tree: pick a new pair"
    hit = run(tool, PRESENT_PHRASE, [], root)
    if hit.refused:
        return False, (
            f"the control search did not run (exit {hit.code}): "
            f"{hit.stderr or 'no stderr'} - not an empty answer"
        )
    named = [line for line in hit.lines if line.split(":", 1)[0].lstrip("./") == PRESENT_FILE]
    if not named:
        return False, (
            f"{PRESENT_PHRASE!r} is in {PRESENT_FILE} and this search named it in "
            f"{len(hit.lines)} other line(s): the search is blind to {PRESENT_FILE}"
        )
    return True, f"{PRESENT_PHRASE!r} found in {PRESENT_FILE}"


def search(term: str, *, flags: list[str] | None = None, root: Path | None = None) -> int:
    """Resolve, search, and answer -- or refuse. The whole command is this function."""
    root = root or Path.cwd()  # the tree the command is run in, so a test tree behaves like a repo
    flags = list(flags or [])
    tool, skipped = resolve(tools(), root)
    if tool is None:
        print("repo-search: the search did not run.", file=sys.stderr)
        for line in skipped:
            print(f"repo-search:   {line}", file=sys.stderr)
        print(
            f"repo-search: no candidate ran, so an empty answer here would be a no-op. Fix one of "
            f"them (`{ABS_RG}` is the usual fix) and ask again.",
            file=sys.stderr,
        )
        return EXIT_NOT_RUN
    for line in skipped:
        print(f"repo-search: skipped {line}", file=sys.stderr)
    print(f"repo-search: using {tool.name} - {tool.honour}", file=sys.stderr)

    found = run(tool, term, flags, root)
    if found.refused:
        print(
            f"repo-search: the search did not run (exit {found.code} via {tool.name}): "
            f"{found.stderr or 'no stderr'} - not an empty answer",
            file=sys.stderr,
        )
        return EXIT_NOT_RUN
    if found.lines:
        for line in found.lines:
            print(line)
        print(f"repo-search: {len(found.lines)} hit line(s) for {term!r}", file=sys.stderr)
        return EXIT_ANSWERED

    held, detail = control_found(tool, root)
    if not held:
        print(f"repo-search: the search did not run: {detail}", file=sys.stderr)
        print(
            f"repo-search: {term!r} is not reported absent, because a blind search is the only "
            f"thing that imitates an absence. `make search-selftest` names which half is blind.",
            file=sys.stderr,
        )
        return EXIT_NOT_RUN
    print(found_nothing(f"{term!r} via {tool.name}, control {detail}", sha=sha(root)))
    return EXIT_ANSWERED


def sha(root: Path) -> str:
    """The tree the answer was taken at, short, because it rides inside the sentence."""
    return proc.run(["git", "rev-parse", "--short", "HEAD"], cwd=root).stdout.strip() or "no sha"


def main(argv: list[str] | None = None) -> int:
    """`TERM` is the pattern; anything after it is the tool's own flags (`--no-ignore`, `-F`)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("term", help="the pattern to search for")
    parser.add_argument(
        "flags",
        nargs="*",
        help="flags passed to the resolved tool, e.g. --no-ignore or -i",
    )
    args = parser.parse_args(argv)
    if not args.term.strip():
        print("repo-search: TERM is empty - an empty pattern matches everything, not nothing")
        return EXIT_NOT_RUN
    return search(args.term, flags=args.flags)


if __name__ == "__main__":
    sys.exit(main())
