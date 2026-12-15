"""What this tree carries, and whether `harness/selftest.toml` still matches it. Two questions.

`harness/core/selftest.py` runs and grades instruments; this module decides **which files on this
tree count as commands at all** and whether a manifest row still describes something that exists.
It was a section of `selftest.py` until the widening to `scripts/` — four gates had landed while a
`harness/*/*.py` glob could not see them — took that module past its 700-line budget. Two
responsibilities, now two files, which is the split the budget asks for rather than compression.

**The scope lives in one place — `selftest.py`'s module docstring** — because an unwritten scope is
the blind spot. The rules it implements:

* `harness/<dir>/**.py` is a command when it carries an entry marker (`if __name__ == "__main__"`
  or an `argparse` import). `harness/tests/` runs tests, not gates.
* `scripts/**.py` is a command **only** when a real recipe line in the root `Makefile` runs it. Of
  226 files there, 83 carry an `argparse` import and most are libraries; a row per library would be
  a register nobody reads. `**.` and not `*.`: the first scan was flat, so `make reel-loop` ran
  `scripts/edition_reel/loop.py` while the registry could not see it — the same blind spot, one
  directory down (closed 2026-12-15, `SCRIPT_CALL`).
* Matching is on **recipe** lines, never on file text. A path a comment names is not a command:
  `scripts/validate_catalog.py` is named on a tab-indented recipe *comment* and has never existed,
  and `scripts/who.py` is named in the note that retired it. Both would scan as live.

`validate_registry` is the second question: a row whose `entry` is not a file, or whose `command`
names a make target the Makefile does not define, is a phantom. That is the check `who` needed —
its row named `scripts/who.py` and `make who`, neither of which was on the tree, and nothing
compared the two.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # runtime imports point the other way: selftest.py imports this module
    from harness.core.selftest import Excluded, Row

ROOT = Path(__file__).resolve().parents[2]

#: What makes a file a command: it takes arguments, or it runs itself.
ENTRY_POINT = re.compile(
    r"^(?:if __name__ == ['\"]__main__['\"]|import argparse\b|from argparse import\b)",
    re.MULTILINE,
)
#: A recipe line: tab-led and **not** a commented-out one. Two scripts that never existed are named
#: on tab-indented comment lines, so matching `^\t` alone reports phantoms as live.
RECIPE_LINE = re.compile(r"^\t(?!\s*#)")
#: The two facts read out of the Makefile: what a recipe runs, and which targets exist at all.
#: `/` is in the class on purpose: a flat `[A-Za-z0-9_]` made every nested script invisible, which
#: is how `make reel-loop` ran an unregistered entry point and the scan stayed silent.
SCRIPT_CALL = re.compile(r"scripts/([A-Za-z0-9_/]+)\.py")
TARGET_LINE = re.compile(r"^([A-Za-z0-9_.-]+):", re.MULTILINE)


def _is_test(path: str) -> bool:
    """A path under a `tests/` directory is a test, whatever the recipe that names it runs.

    A recipe legitimately runs tests through pytest (`verify-static` runs
    `uv run pytest scripts/tests/test_tool_inventory.py -q`), and the registry's question is which
    **executable** scripts exist and owe a manifest row. pytest owns its own argument, so its file
    is a step, not an instrument. The rule is the directory and never the word "test":
    `scripts/tests_cmd.py` is a command the Makefile runs with `python`, and stays registered. This
    is the rule `discover_entry_points` already applies to `harness/tests/`, asked of a path whose
    depth is not fixed.
    """
    return "tests" in Path(path).parts


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _is_entry(path: Path) -> bool:
    return bool(ENTRY_POINT.search(_read(path)))


def makefile_targets(root: Path = ROOT) -> frozenset[str]:
    """Every `name:` the Makefile defines. What a `make <name>` row may legitimately name."""
    return frozenset(TARGET_LINE.findall(_read(root / "Makefile")))


def script_commands(root: Path = ROOT) -> tuple[str, ...]:
    """Every `scripts/x.py` a real recipe line runs **as a command**, and that is on this tree."""
    recipes = [line for line in _read(root / "Makefile").splitlines() if RECIPE_LINE.match(line)]
    named = {f"scripts/{name}.py" for name in SCRIPT_CALL.findall("\n".join(recipes))}
    return tuple(
        sorted(path for path in named if not _is_test(path) and (root / path).is_file())
    )


def dead_recipe_scripts(root: Path = ROOT) -> tuple[str, ...]:
    """Every `scripts/x.py` a real recipe line runs that is **not** a file, as `target:line path`.

    The direction `script_commands` cannot see, because it keeps only paths that exist: a recipe
    naming a script deleted out from under it is invisible to the registry cross-check (no file to
    report) and to the dangling-path sweep (it reads source, not the `Makefile`). Measured on the
    tree the day the ten deletions landed: 0 live, so this is a latent hole rather than a red.

    The target is carried, not discarded — `gate:4` is the pair a reader can open, and the line
    number is the one fact the scan knows and a bare path withholds. Recipe comments are already
    refused by `RECIPE_LINE`, so a deletion note naming the retired script stays a citation.
    """
    found: list[str] = []
    target = ""
    for number, line in enumerate(_read(root / "Makefile").splitlines(), 1):
        defined = TARGET_LINE.match(line)
        if defined:
            target = defined.group(1)
        if not RECIPE_LINE.match(line):
            continue
        for name in SCRIPT_CALL.findall(line):
            path = f"scripts/{name}.py"
            if _is_test(path):
                continue
            if not (root / path).is_file():
                found.append(f"{target}:{number} {path}")
    return tuple(found)


def discover_entry_points(root: Path = ROOT) -> tuple[str, ...]:
    """Every command on this tree, by the scope in `selftest.py`'s docstring — nothing wider.

    `harness/tests/` runs tests; `__pycache__` is not source; backend, frontend and plugins are
    other gates' instruments, judged by their own seams. A `scripts/` file no recipe runs has no
    command to register, so it is a step rather than an instrument and is skipped on purpose — the
    one blind spot this scope leaves, named in the docstring.
    """
    found: list[str] = []
    base = root / "harness"
    if base.is_dir():
        for path in sorted(base.glob("*/*.py")) + sorted(base.glob("*/*/*.py")):
            relative = path.relative_to(root)
            if relative.parts[1] == "tests" or "__pycache__" in relative.parts:
                continue
            if _is_entry(path):
                found.append(relative.as_posix())
    found.extend(script_commands(root))
    return tuple(found)


def command_target(command: str) -> tuple[str, str]:
    """What a row's `command` must resolve to: (`make`, target) · (`module`, dotted) · (`path`, f).

    Three shapes and one fallback: `make <target>`, `python -m <dotted>`, or a `<script>.py` path.
    """
    parts = shlex.split(command)
    if not parts:
        return ("command", "")
    if parts[0] == "make" and len(parts) > 1:
        target = next((p for p in parts[1:] if "=" not in p and not p.startswith("-")), "")
        return ("make", target)
    if "-m" in parts[:3]:
        index = parts.index("-m")
        return ("module", parts[index + 1] if index + 1 < len(parts) else "")
    script = next((p for p in parts if p.endswith(".py")), "")
    if script:
        return ("path", script)
    return ("command", parts[0])


def _imports(root: Path, dotted: str) -> bool:
    """Whether `-m dotted` names a module or a package on this tree."""
    if not dotted:
        return False
    stem = dotted.replace(".", "/")
    return (root / f"{stem}.py").is_file() or (root / stem / "__init__.py").is_file()


def validate_registry(
    rows: Sequence[Row],
    registered_entries: Sequence[str],
    excluded: Sequence[Excluded],
    unlanded: Sequence[tuple[str, str]],
    root: Path = ROOT,
) -> tuple[str, ...]:
    """The registry against the tree: every `entry` a file, every `command` a thing that runs.

    Absence is not a config *shape* error (`load_manifest` owns that), so this returns named
    `PHANTOM` reds: the page still runs every other row and the red says which row lies, and where
    it belongs (`[[unlanded]]`, with the reason it is gone).

    Both directions are checked, because a page can lie by claiming presence (`who`) **and** by
    claiming absence: `reds` and `harness-docs` were listed `NOT ON THIS TREE` while `make reds`
    and `scripts/harness_docs.py` were both sitting on it.
    """
    problems: list[str] = []
    targets = makefile_targets(root)
    for row in rows:
        name, entry, command = row.name, row.entry, row.command
        if not (root / entry).is_file():
            problems.append(
                f"instrument '{name}' registers {entry}, which is not a file on this tree"
                f" — move the row to [[unlanded]] with the reason it is gone"
            )
        kind, target = command_target(command)
        if kind == "make" and target not in targets:
            problems.append(
                f"instrument '{name}' runs `make {target}`, and the Makefile has no such target"
                f" — move the row to [[unlanded]] with the reason it is gone"
            )
        elif kind == "module" and not _imports(root, target):
            problems.append(
                f"instrument '{name}' runs `-m {target}`, which does not import from this tree"
            )
        elif kind == "path" and not (root / target).is_file():
            problems.append(f"instrument '{name}' runs {target}, which is not on this tree")
        elif kind == "command" and not target:
            problems.append(f"instrument '{name}' has an empty command")
    discovered = discover_entry_points(root)
    for entry in registered_entries:
        if entry not in discovered:
            problems.append(
                f"{entry} is registered but the scan does not find it — a stale justification"
            )
    names_on_tree = targets | {Path(path).stem for path in discovered}
    for name, _where in unlanded:
        if name in names_on_tree:
            problems.append(
                f"[[unlanded]] '{name}' IS on this tree (`make {name}` or a {name}.py the scan"
                f" found) — the page would print a present gate as NOT ON THIS TREE; give it an"
                f" [[instrument]] row or move it to [[registered]]"
            )
    for exclusion in excluded:
        glob, why = exclusion.glob, exclusion.why
        if not why.strip():
            problems.append(f"[[excluded]] '{glob}' has an empty why")
        elif not any(Path(path).match(glob) for path in discovered):
            problems.append(
                f"[[excluded]] '{glob}' matches no entry point — drop the row or fix the glob;"
                f" an exclusion that matches nothing is a comment"
            )
    return tuple(problems)
