"""One question — does this token appear under these paths? — and three tools that answer it.

`make selftest` asks it once per instrument to prove the gate is *invoked* by something, and the
answer decides a red. It used to be one hard-coded `rg` (`subprocess.run(["rg", "-F", ...])`), so on
a PATH without ripgrep the gate died with `FileNotFoundError` before it could report anything — a
gate that cannot vouch for itself, which is how three tree reds were misread as product failures.
The other half of the defect is the one §28 of the standard names: a search tool can answer **no
match** for a tree it never read, and `--no-messages` is precisely how that error becomes a zero.

One resolver, three branches, in the order that costs least and lies least:

1. **rg** — only if `shutil.which("rg")` resolves *here*, in this process's PATH, not in the shell
   that typed the command. Exit 1 is a real zero. **Exit 2 is not**: rg could not read what it was
   given, so the chain falls through rather than reporting `0` (the old call checked
   `returncode == 0` and so read that failure as "no hits": a false zero).
2. **git grep** — tracked content plus `--untracked`, so a file this lane wrote five minutes ago is
   searched too, and only inside a work tree it can actually see; anything else falls through.
3. **python** — a bounded walk (`MAX_FILES`, `MAX_BYTES`) that reads bytes, for a sandbox, a tarball
   checkout, or a machine with neither binary. It refuses — it does not report zero — when it
   skipped a file it could not read or hit a bound before covering the input.

Every branch says what it covered (`Answer.measured`). When no branch can cover the input the caller
gets `Unreadable`, whose headline is `NO_TOOL`: print `NOT MEASURED (no search tool: install rg or
use git grep)` and exit 2. **A gate that cannot search must refuse, never print `0`** — and never
traceback, because a crash says nothing about the tree either.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from harness.core import proc  # pyrefly: ignore[missing-import]

#: The headline for a refusal: what to install, not what went wrong internally.
NO_TOOL = "no search tool: install rg or use git grep"

#: Directories no branch needs to walk: history, dependencies, caches, other clones.
SKIP_DIRS = frozenset(
    {".git", "node_modules", "__pycache__", ".venv", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
)

#: The walk's honest budget. Over either bound the answer is `NOT MEASURED`, never `0`.
MAX_FILES = 20_000
MAX_BYTES = 64 * 1024 * 1024

#: One child's budget. A hung search is a finding, and `proc.TIMEOUT` says we ended it.
SEARCH_S = 60.0


class Unreadable(Exception):
    """No branch could cover the input: the answer is `NOT MEASURED`, never `0`.

    `str(exc)` is the headline a gate prints inside its parentheses; `detail` is the line a human
    needs to fix it (which file, which bound), kept apart so the headline stays one sentence.
    """

    def __init__(self, detail: str, headline: str = NO_TOOL) -> None:
        super().__init__(headline)
        self.headline = headline
        self.detail = detail


@dataclass(frozen=True)
class Answer:
    """What one search found, which tool said so, and whether it covered the whole input."""

    path: Path | None
    tool: str
    measured: bool = True

    @property
    def found(self) -> bool:
        return self.path is not None


def preferred(which: Callable[[str], str | None] | None = None) -> str:
    """The branch that will run first, named the way a page prints it (`banner`).

    `which` is read at call time, not bound at import: a caller (or a test) that changes what this
    process can find must change the answer; a default argument would freeze the import-time PATH.
    """
    find = which or shutil.which
    if find("rg"):
        return "rg"
    if find("git"):
        return "git grep"
    return "python"


def banner(tool: str) -> str:
    """The one line a page prints about its search: what answered, and what was missing."""
    return f"search: {tool}" if tool != "python" else "search: python (rg absent)"


# --- branch 1: rg ------------------------------------------------------------------------------


def _rg(needle: str, paths: Sequence[Path], root: Path) -> Answer | None:
    """`rg` if it is on this PATH and can read what we hand it; `None` means "ask the next tool"."""
    exe = shutil.which("rg")
    if exe is None:
        return None
    ran = proc.run(
        [exe, "-F", "-l", "-e", needle, *[str(path) for path in paths]],
        cwd=root,
        timeout=SEARCH_S,
    )
    if ran.code not in (0, 1):
        return None  # could not read what it was given: that is not a zero (§28)
    return Answer(_first(paths, str(ran.stdout), root), "rg")


# --- branch 2: git grep ------------------------------------------------------------------------


def _git_grep(needle: str, paths: Sequence[Path], root: Path) -> Answer | None:
    """Tracked content plus untracked files, only for paths inside the work tree git can see."""
    git = shutil.which("git")
    if git is None:
        return None
    inside = proc.run([git, "rev-parse", "--is-inside-work-tree"], cwd=root, timeout=SEARCH_S)
    if inside.code != 0 or str(inside.stdout).strip() != "true":
        return None
    top = proc.run([git, "rev-parse", "--show-toplevel"], cwd=root, timeout=SEARCH_S)
    if top.code != 0 or not str(top.stdout).strip():
        return None
    tree = Path(str(top.stdout).strip()).resolve()
    try:
        relative = [path.resolve().relative_to(tree).as_posix() for path in paths]
    except ValueError:
        return None  # a path git cannot see: git's zero would be about another tree
    ran = proc.run(
        [git, "grep", "-F", "-l", "--untracked", "-e", needle, "--", *relative],
        cwd=tree,
        timeout=SEARCH_S,
    )
    if ran.code not in (0, 1):
        return None
    return Answer(_first(paths, str(ran.stdout), tree), "git grep")


# --- branch 3: the bounded walk -----------------------------------------------------------------


def _python(needle: str, paths: Sequence[Path], root: Path) -> Answer | None:
    """Read bytes and count what could not be read. A partial search's zero is not a zero."""
    wanted = needle.encode("utf-8", "surrogateescape")
    seen = 0
    total = 0
    for candidate in paths:
        for path in _files(candidate):
            seen += 1
            if seen > MAX_FILES:
                raise Unreadable(
                    f"the walk hit its bound of {MAX_FILES} file(s) before finishing {candidate}, "
                    "so a zero would cover only part of it",
                )
            try:
                data = path.read_bytes()
            except OSError as err:
                raise Unreadable(
                    f"cannot read {path} ({err.strerror or err}), so a zero would be a guess",
                    headline="a zero would be a guess",
                ) from err
            total += len(data)
            if total > MAX_BYTES:
                raise Unreadable(
                    f"the walk hit its bound of {MAX_BYTES} B before finishing {candidate}, so a "
                    "zero would cover only part of it",
                )
            if wanted in data:
                return Answer(candidate, "python")
    return Answer(None, "python")


def _files(target: Path) -> Iterable[Path]:
    """Every regular file under `target`, in a stable order, or `target` itself."""
    if target.is_file():
        yield target
        return
    if not target.is_dir():
        return
    for base, dirs, names in os.walk(target, onerror=_walk_error):
        dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS)
        for name in sorted(names):
            path = Path(base) / name
            if path.is_file():
                yield path


def _walk_error(err: OSError) -> None:
    raise Unreadable(
        f"cannot list {err.filename} ({err.strerror or err}), so a zero would be a guess",
        headline="a zero would be a guess",
    )


# --- the one entry point a gate calls -----------------------------------------------------------


def _first(paths: Sequence[Path], stdout: str, root: Path) -> Path | None:
    """The *earliest* candidate that a tool named, in the caller's order, so the page is stable."""
    named = [line.strip() for line in stdout.splitlines() if line.strip()]
    named = [str((root / line).resolve()) if not os.path.isabs(line) else line for line in named]
    for candidate in paths:
        target = candidate.resolve()
        for line in named:
            if Path(line).resolve() == target or Path(line).resolve().is_relative_to(target):
                return candidate
    return None


#: The order. rg is fastest and knows about `.gitignore`; git knows the tree; the walk always can.
CHAIN: tuple[Callable[[str, Sequence[Path], Path], Answer | None], ...] = (_rg, _git_grep, _python)


def locate(
    needle: str,
    paths: Sequence[Path],
    *,
    root: Path,
    tool: str | None = None,
) -> Answer:
    """Ask every branch in turn. `Unreadable` when none of them can cover `paths` — never a zero.

    `root` is where the tools run (a work tree, or a sandbox that is not one); `tool` is the name
    `preferred()` printed, accepted so a page reports the tool it said it would use and the chain
    cannot silently disagree with its own banner.
    """
    usable = [path for path in paths if path.exists()]
    if not usable:
        # An empty search set is a *complete* search of nothing: every place an invoker could live
        # is absent, so "nobody invokes this" is measured rather than refused. The refusal below is
        # for a tree that exists and could not be read: the case that produces a false zero.
        return Answer(None, tool or preferred())
    order = CHAIN
    if tool == "python":
        order = (_python,)
    for branch in order:
        answer = branch(needle, usable, root)
        if answer is not None:
            return answer
    raise Unreadable(f"none of {', '.join(path.name for path in usable)} could be searched")
