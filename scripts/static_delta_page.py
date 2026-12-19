"""What `static_delta` prints: the per-check rows, and the two numbers a scoped run cannot.

Split out of `scripts/static_delta.py`, which sat exactly on its size budget (362 lines) and so
could not gain the whole-tree summary without a second responsibility moving somewhere. Measuring
(which tool said what, in which tree) and saying (which of it is yours) are two jobs: this module
owns the saying, and it holds no parser and runs no checker, so it can be read and tested without a
toolchain.

The second number is the point. A scoped linter's zero is a claim about the files it was handed:
`Cannot find module 'parameter_inputs'` sat in `scripts/parameter_inputs_pages.py:45` for four hours
and
through a land (16 Dec) because every lane that ran a linter ran it on its own change set, and a
green printed beside `3 files` read the same as a green printed beside none. So the whole-tree run
prints **`new`** — the branch's own debt, fatal — and **`pre-existing`** — the debt we looked at and
did not cause, stated and never fatal. Neither is inferred from the other.
"""

from __future__ import annotations

#: Checks whose base-side answer is computed *inside* the probe against the base ref. A base
#: checkout asked `--changed <its own ref>` answers `vacuous: nothing changed` and exits 0, and
#: printing that beside the working tree's read as "the base is clean" — the exact confusion
#: `check_sizes --changed HEAD` is famous for. So they are not run there, and the note says so.
ONE_SIDED = frozenset({"sizes"})
MAX_LISTED = 25


def exit_note(tool: str, code: int | None, *, base: bool = False) -> str:
    """The tool's own verdict beside the count: a bare `0` can hide a silent parser."""
    return f"{'base ' if base else ''}{tool} " + ("not run" if code is None else f"exit {code}")


def note_for(
    name: str, tool: str, code: int | None, base_side: tuple[set[str], int | None] | None, ref: str
) -> str:
    """The parentheses after a check's counts: what ran, where, and how its base was measured.

    A one-sided check never says `base <tool> exit 0`, because at the base nothing has changed
    against itself: that `0` is the vacuous green, not a clean tree.
    """
    if name in ONE_SIDED:
        return f"{exit_note(tool, code)}, delta vs {ref} measured in the probe"
    base_code = None if base_side is None else base_side[1]
    return f"{exit_note(tool, code)}, {exit_note(tool, base_code, base=True)}"


def render(
    name: str, introduced: set[str], preexisting: set[str], fixed: set[str], note: str
) -> list[str]:
    lines = [
        f"{name}: {len(introduced)} introduced, {len(preexisting)} pre-existing,"
        f" {len(fixed)} fixed ({note})"
    ]
    for label, items in (("INTRODUCED", introduced), ("fixed", fixed)):
        if not items:
            continue
        lines.append(f"  {label}:")
        lines.extend(f"    {item}" for item in sorted(items)[:MAX_LISTED])
        if len(items) > MAX_LISTED:
            lines.append(f"    … {len(items) - MAX_LISTED} more")
    return lines


def summary(introduced: int, preexisting: int) -> list[str]:
    """The whole tree's two numbers, which a scoped run cannot print and must not imply.

    `new` is fatal; `pre-existing` is *stated* — it is what the reviewer of `parameter_inputs` had
    to
    derive by hand from a full tree diff. Printing only `new` would leave a green readable as
    "clean tree" when it means "clean in the files I named".
    """
    return [
        f"new: {introduced} (fatal when it is not zero)",
        f"pre-existing: {preexisting} (stated, never fatal: these are at the base too)",
    ]
