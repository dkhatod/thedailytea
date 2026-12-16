"""The census mechanism: classify one universe of `make` targets, with the table supplied.

`make explain` answers "what turns red, and what do I do about it" for every target a person can
type. That needs three things, and only the first two are generic: a **parser** for make's own
grammar (`makefile_targets`), a **rule** that every target is classified as exactly one of a gate,
an alias or a declared non-gate, and a **table** of which target is which.

This module is the first two. `scripts/explain_targets.py` is the third: it owns this
repository's rows and passes them in, which is also why the census can be pointed at a scratch
Makefile in a test without dragging the real table into the answer. The split is not cosmetic: the
table file sat exactly at its recorded line budget, so the next classified target could not be
added without either raising a ceiling or moving the mechanism out.

**A target is a gate when its exit code is the answer.** It is an oracle -- a declared non-gate --
when the answer is in the table it prints and the exit code only reports that the tool could
measure. That rule, and the marginals that settled it, are documented next to the table.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

ALIAS = "alias"
NON_GATE = "non-gate"

#: Shell programs that run the file named as their argument.
RUNNER = re.compile(r"^(python[\d.]*|uv|pytest|bash|sh)$")

#: Python modules whose `-m <module>` form only inspects the named file.
_READ_ONLY_MODULES = frozenset({"compileall", "json.tool", "py_compile", "tabnanny"})

#: `uv run` flags that make the next path a Python script uv executes, not a tool it looks up.
_UV_RUN_SCRIPT_FLAGS = frozenset({"-s", "--script", "--gui-script"})

#: `uv run` flags that take a value, so the value is skipped rather than taken for the tool.
_UV_RUN_VALUE_FLAGS = frozenset(
    {
        "-C",
        "-P",
        "-f",
        "-i",
        "-p",
        "-w",
        "--allow-insecure-host",
        "--cache-dir",
        "--color",
        "--config-file",
        "--config-setting",
        "--config-settings-package",
        "--constraint",
        "--default-index",
        "--directory",
        "--env-file",
        "--exclude-newer",
        "--exclude-newer-package",
        "--extra",
        "--extra-index-url",
        "--find-links",
        "--fork-strategy",
        "--group",
        "--index",
        "--index-strategy",
        "--index-url",
        "--keyring-provider",
        "--link-mode",
        "--no-binary-package",
        "--no-build-isolation-package",
        "--no-build-package",
        "--no-editable-package",
        "--no-extra",
        "--no-group",
        "--no-sources-package",
        "--only-group",
        "--override",
        "--package",
        "--prerelease",
        "--prerelease-package",
        "--project",
        "--python",
        "--python-platform",
        "--refresh-package",
        "--reinstall-package",
        "--resolution",
        "--upgrade-group",
        "--upgrade-package",
        "--with",
        "--with-editable",
        "--with-requirements",
    }
)


@dataclass(frozen=True)
class Alias:
    """A target that runs other entries: its green is theirs, stated in one line."""

    target: str
    composes: tuple[str, ...]  # entry ids it runs, in order
    proves: str  # one line: nothing of its own, and what it does instead
    cost: str  # one line: roughly how long
    when: str  # one line: when a person types it


@dataclass(frozen=True)
class NonGate:
    """A target that decides nothing: what it does, and the fact that settled it."""

    target: str
    does: str  # one line: what running it actually does
    because: str  # one line: why that is not a verdict on the tree
    cost: str = ""  # one line: roughly how long, when it is slow enough to price


@dataclass(frozen=True)
class Census:
    """The drift, as data: how many targets, how many classified, and what is left over."""

    targets: tuple[str, ...]
    catalogued: tuple[str, ...]  # targets with a Gate entry
    aliases: tuple[str, ...]
    non_gates: tuple[str, ...]
    unclassified: tuple[str, ...]  # the drift: must be empty, printed either way
    duplicated: tuple[str, ...]  # classified twice: an answer with two owners

    def line(self) -> str:
        """The one line `make explain` prints; the last number is the drift."""
        return (
            f"{len(self.targets)} make targets · {len(self.catalogued)} with an entry · "
            f"{len(self.aliases)} alias · {len(self.non_gates)} declared non-gate · "
            f"{len(self.unclassified)} unclassified"
        )


# `make`'s own grammar: a conditional directive, a comment or a blank line may sit between
# recipe lines without ending the recipe. Without this, `verify-static` - a recipe in both
# branches of an ifeq - reads as "no recipe" and a real target disappears from the census.
_DIRECTIVE = re.compile(r"^(?:ifeq|ifneq|ifdef|ifndef|else|endif)\b|^\s*(?:#|$)")
_RULE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$")


def _rules(
    text: str,
) -> tuple[dict[str, list[str]], dict[str, list[str]], set[str]]:
    """The Makefile's grammar, read once: recipes, prerequisites and assignments, per target."""
    recipe: dict[str, list[str]] = {}
    prereqs: dict[str, list[str]] = {}
    assignment: set[str] = set()
    current: str | None = None
    for line in text.splitlines():
        if line.startswith("\t") and current:
            recipe[current].append(line.strip())
            continue
        if current and _DIRECTIVE.match(line):
            continue
        current = None
        match = _RULE.match(line)
        if not match:
            continue
        name, rest = match.group(1), match.group(2)
        current = name
        recipe.setdefault(name, [])
        if rest.startswith("=") or rest.startswith(":="):
            assignment.add(name)
            continue
        prereqs.setdefault(
            name, [w for w in rest.split() if "=" not in w and not w.startswith("$")]
        )
    return recipe, prereqs, assignment


def makefile_targets(text: str) -> tuple[str, ...]:
    """Every target in this Makefile, in file order: something you can type after `make`.

    A target is a rule with a recipe or with prerequisites. `.PHONY` is make's own bookkeeping
    and a `NAME := value` line is a variable the rule regex reads as a colon, so both are out.
    """
    recipe, prereqs, assignment = _rules(text)
    return tuple(
        name
        for name in recipe
        if not name.startswith(".") and name not in assignment and (recipe[name] or prereqs[name])
    )


def recipe_lines(text: str, target: str) -> tuple[str, ...]:
    """The recipe lines of one target: what typing `make <target>` runs, in the Makefile's order.

    One owner of the grammar above, so a reader asking what a gate runs cannot parse a Makefile
    differently from the census that lists it.
    """
    recipe, _prereqs, _assignment = _rules(text)
    return tuple(recipe.get(target, ()))


def shell_command(words: Sequence[str]) -> str | None:
    """The command string of a `sh -c` or `bash -c` head, or None when the words are not one.

    Only the head shell counts: `echo sh -c "..."` is data, and a shell without `-c` runs its
    file argument directly.
    """
    if not words or Path(words[0]).name not in ("bash", "sh"):
        return None
    for index, word in enumerate(words[1:], start=1):
        if word == "--":
            return None
        if word.startswith("--"):
            continue
        if word.startswith("-"):
            if word.startswith("-c") and len(word) > 2:
                return word[2:]
            if "c" in word[1:]:
                return words[index + 1] if index + 1 < len(words) else ""
            continue
        return None
    return None


def _payload_words(payload: str) -> list[str]:
    """The words of a shell `-c` string; unmatched quotes fall back to a plain split."""
    lex = shlex.shlex(payload, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    try:
        return list(lex)
    except ValueError:
        return payload.split()


def _python_reads_only(args: Sequence[str]) -> bool:
    """`-c` runs inline code (read-only for the named file); `-m <module>` runs the module.

    `-m pytest` and `-m unittest` are runners; a module like `py_compile` only reads the file,
    while any other `-m` executes module code and is not read-only.
    """
    index = 0
    while index < len(args):
        word = args[index]
        if word.startswith("--"):
            index += 1
            continue
        if word.startswith("-") and word != "-":
            if "c" in word[1:]:
                return True
            if "m" in word[1:]:
                module = (
                    word[2:]
                    if word.startswith("-m") and len(word) > 2
                    else (args[index + 1] if index + 1 < len(args) else "")
                )
                return module in _READ_ONLY_MODULES
            index += 1
            continue
        break
    return False


def _uv_run_tool(args: Sequence[str]) -> list[str] | None:
    """The tool words `uv run` invokes after its flags, or None when this is not `uv run`.

    `-m`/`--module` is uv's own boolean Python module flag (`uv run -m unittest x.py`), so the
    next word becomes a `python -m <module>` call and is judged by the same read-only rule.
    `-s`/`--script`/`--gui-script` run the next word as a Python script path, and a path-like
    first tool word (`.py`, `scripts/run`) is run by uv directly, so both become the `python
    <script>` form rather than an unknown tool.
    """
    if "run" not in args:
        return None
    rest = list(args)[args.index("run") + 1 :]
    index = 0
    while index < len(rest):
        one = rest[index]
        if one == "--":
            return _uv_run_python(rest[index + 1 :])
        if not one.startswith("-"):
            return _uv_run_python(rest[index:])
        if one in _UV_RUN_SCRIPT_FLAGS:
            return ["python", *rest[index + 1 :]]
        if one in ("-m", "--module"):
            module = rest[index + 1] if index + 1 < len(rest) else ""
            return ["python", "-m", module, *rest[index + 2 :]]
        index += 2 if one in _UV_RUN_VALUE_FLAGS else 1
    return []


def _uv_run_python(tool: list[str]) -> list[str]:
    """`uv run <tool...>`: a path (`x.py`, `scripts/run`) is run, not looked up as a tool."""
    if tool and (Path(tool[0]).name.endswith(".py") or "/" in tool[0]):
        return ["python", *tool]
    return tool


def reads_only(words: Sequence[str]) -> bool:
    """Whether a runner's words up to a file only read it: `bash -n`, `pytest --collect-only`,
    `python -c'x'` and `uv run cat` all name the file without executing it.

    A runner that does execute the file (`bash x.py`, `python x.py`, `uv run python x.py`,
    `uv run x.py`, `uv run -s x.py`, `python -m pytest x.py`, `sh -c "python score.py"`) is not
    read-only; a shell `-c` payload and `uv run <tool>` are judged by what they run, and an
    unknown tool only reads it.
    """
    if not words:
        return False
    head, args = Path(words[0]).name, list(words[1:])
    if head.startswith("python"):
        return _python_reads_only(args)
    if head == "pytest":
        return any(one in ("--collect-only", "--co") for one in args)
    if head in ("bash", "sh"):
        payload = shell_command(words)
        if payload is None:
            return any(
                one.startswith("-") and not one.startswith("--") and "n" in one[1:] for one in args
            )
        inner = _payload_words(payload)
        return reads_only(inner) if inner else True
    if head != "uv":
        return False
    tool = _uv_run_tool(args)
    if tool is None:
        return False
    return not tool or not RUNNER.match(Path(tool[0]).name) or reads_only(tool)


def census(
    targets: Iterable[str],
    catalogued: Iterable[str],
    *,
    aliases: Iterable[Alias],
    non_gates: Iterable[NonGate],
) -> Census:
    """Classify one universe of target names: what has an entry, what was declared, what is left.

    `targets` is the universe to judge (the Makefile, or a scratch one in a test), `catalogued` is
    the gate ids that exist, and the two row lists are the caller's table: this function never
    reads a module-level list, so the caller owns that fact and a test can hand it a target nobody
    declared.
    """
    every = tuple(targets)
    entries = frozenset(catalogued)
    alias_rows = tuple(aliases)
    non_gate_rows = tuple(non_gates)
    alias_names = frozenset(row.target for row in alias_rows)
    non_gate_names = frozenset(row.target for row in non_gate_rows)
    present_aliases = tuple(name for name in every if name in alias_names)
    present_non_gates = tuple(name for name in every if name in non_gate_names)
    present_entries = tuple(name for name in every if name in entries)
    unclassified = tuple(
        name
        for name in every
        if name not in alias_names and name not in non_gate_names and name not in entries
    )
    duplicated = tuple(
        name
        for name in every
        if (name in alias_names) + (name in non_gate_names) + (name in entries) > 1
        or sum(row.target == name for row in non_gate_rows) > 1
        or sum(row.target == name for row in alias_rows) > 1
    )
    return Census(
        targets=every,
        catalogued=present_entries,
        aliases=present_aliases,
        non_gates=present_non_gates,
        unclassified=unclassified,
        duplicated=duplicated,
    )


def named(rows: Iterable[NonGate | Alias], target: str) -> NonGate | Alias | None:
    """The one row for a target, if the table has one."""
    return next((row for row in rows if row.target == target), None)
