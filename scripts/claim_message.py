"""The words a refused claim uses: what it would accept, and what it will not.

Split out of `lanes.py` when that module passed its 700-line budget, and it is the right seam:
the ledger owns *who holds what*, this owns *what a lane is told when the ledger says no*.

Two refusals cost two of four lanes a second query tonight, so each one now carries the answer:

- **a directory** (`CLAIM=".github/workflows"`) prints the exact `CLAIM="a.py b.py"` line it
  would accept. Not a glob: this tool refuses a glob by the same rule, so offering one would be
  a trap. A directory wider than one claim says how wide it is and offers only the first five.
- **more than `MAX_PATHS` code paths** says how many are over, which paths to drop and keep, and
  that the rest of a wide job belongs to a second lane. It used to count and stop, so the lane
  recounted its own command line.

`MAX_PATHS` is defined here, once: the cap and the sentence that explains it are one decision.
"""

from __future__ import annotations

from pathlib import Path

#: Code paths one claim may hold. Documentation is recorded without consuming a slot.
MAX_PATHS = 5
#: Directories whose contents are never the thing a lane edits, so a refusal that offers the
#: expanded claim does not offer 2 000 `__pycache__` entries.
NOISE = frozenset({"__pycache__", ".git", "node_modules", ".venv", ".mypy_cache", ".ruff_cache"})
#: A documentation page cannot collide destructively: two lanes editing one is a merge, not a
#: lost file — and the change that must ship its doc is the same change.
DOC_SUFFIX = ".md"


class Refusal(Exception):
    """A path this ledger will not record, with the reason a lane can act on."""


def code_paths(paths: list[str]) -> list[str]:
    """The paths that consume one of the five slots — everything a documentation page is not."""
    return [one for one in paths if not one.endswith(DOC_SUFFIX)]


def files_under(directory: Path, root: Path) -> list[str]:
    """The claimable files under a directory, repo-relative, in a stable order.

    Capped at what one claim can hold plus one, because the answer's only use is a message: a
    lane that is told *which* files can paste the line, and a lane told `214 files` knows to
    split. Walking the rest would be the tool doing the reading it is refusing to do.
    """
    found: list[str] = []
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or NOISE & set(path.parts):
            continue
        try:
            found.append(path.relative_to(root).as_posix())
        except ValueError:  # pragma: no cover - a symlink out of the tree
            continue
    return found


def expansion(message: str, directory: Path, root: Path) -> Refusal:
    """A directory refusal that carries the claim it would have accepted.

    A glob is refused by this tool, so naming one (`CLAIM=".github/workflows/**"`) would be a
    trap: the pasted line has to be files. Over the limit the line would itself be refused, so
    the message says how wide the tree is and offers only the first five.
    """
    found = files_under(directory, root)
    if not found:
        return Refusal(f"{message}; it holds no file to claim")
    head = found[:MAX_PATHS]
    quoted = " ".join(head)
    if len(found) <= MAX_PATHS:
        return Refusal(
            f"{message}\n        it holds {len(found)} file(s); this is the claim it "
            "would accept:\n"
            f'          make lanes CLAIM="{quoted}" LANE=<your lane>'
        )
    return Refusal(
        f"{message}\n        it holds {len(found)} file(s), more than the {MAX_PATHS} code paths "
        "one claim may hold; name the ones you will change, or claim these and split the job "
        "into another lane:\n"
        f'          make lanes CLAIM="{quoted}" LANE=<your lane>'
    )


def refuse_over_limit(given: list[str], held: tuple[str, ...] = ()) -> str:
    """The over-limit message: how many, which to drop, and how to split the job.

    `7 code paths were given` made a lane recount its own command line and guess. The paths
    that do not fit are the whole answer, and a second lane is the rest of it.
    """
    code = code_paths(given)
    room = max(MAX_PATHS - len(code_paths(list(held))), 0)
    fits, drops = code[:room], code[room:]
    if held:
        head = (
            f"this lane already claims {len(code_paths(list(held)))} code path(s); adding "
            f"{len(code)} would pass the {MAX_PATHS} paths of code one claim may hold "
            f"({len(drops)} over)"
        )
    else:
        head = (
            f"a claim covers at most {MAX_PATHS} paths of code, and {len(code)} were given "
            f"({len(drops)} over)"
        )
    lines = [head]
    if fits:
        lines.append(f"        keep these {len(fits)}: {' '.join(fits)}")
    lines.append(f"        over the limit: {' '.join(drops)}")
    lines.append(
        "        drop the extras, or split the job: claim the ones above in this lane and give "
        "the rest a lane of their own — two claims, two owners, no shared file"
    )
    lines.append(
        "        (a `.md` is documentation: recorded with the rest without consuming a slot)"
    )
    return "\n".join(lines)
