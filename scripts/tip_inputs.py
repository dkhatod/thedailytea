"""What a wall reads, derived from the command it runs -- and why the table alone cannot say it.

`tip_audit.py` decides whether a wall's certificate may be carried onto this tree by comparing the
content digest of that wall's input set. This module is the half that says what the set *is*, and it
exists because a hand-written input table is a second opinion about a command that nobody measures:
the table in `WALLS` listed the two modules `parameter-proofs` runs and not
`scripts/size_budgets.json`, which those modules *count*, so the file whose change moves the number
did not move the stamp and a red wall kept a green certificate.

A derivation answers that by reading the command: the recipe `make <target>` really runs, the `-m`
module it names, the data paths it passes, and -- through the import closure of every python file in
that set -- the repo paths those files name and read. One owner, the command; a wall that learns a
new input cannot drift from its own stamp. The certificate file `scripts/tip_stamps.json` is
never an input: every refresh rewrites it, so a wall that watched it could never be certified green
at the commit that recorded it.

**It is united with the declared table, never substituted for it**, and the union is a measurement,
not a preference. Against the four walls of this repository the derivation alone loses five of the
fifteen declared inputs, on the two walls it was not written against:

wall declared derived declared input MISSING from derived sabotage 6 33 none parameter-proofs 4 44
none scenarios 2 117 harness/scenarios/, tools/test_visibility/ parity 7 35
scripts/explain_gates.py, explain_provenance.py, explain_non_gates.py

Two independent mechanisms. `parity`'s three `explain_*` modules are reached through
`harness/bin/harness.py`'s dispatch, not an import edge, so a static graph cannot see them.
`scenarios` is judged by two *directories*, and `_narrow` deletes a directory that is a prefix
of any file in the set -- listing `harness/scenarios/run.py` narrows the corpus to one file and
a new case file stops moving the stamp. `wall_inputs` returns `declared | derived`, so forgetting
an input is impossible *and* losing one is impossible; declared directories survive.
"""

from __future__ import annotations

import ast
import functools
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
_BIN = str(ROOT / "harness" / "bin")
if _BIN not in sys.path:
    sys.path.append(_BIN)

import tip_digest  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from tools.test_visibility import selector_closure  # noqa: E402  # pyrefly: ignore[missing-import]

#: Files named on a command line, a `-m` module, and a data path. Three patterns, because a make
#: recipe names its inputs in exactly those three ways.
_SCRIPT = re.compile(r"[\w./-]+\.py\b")
_MODULE = re.compile(r"(?:-m|--module)\s+([\w.]+)")
_DATA = re.compile(r"[\w./-]+\.(?:json|toml|txt|csv|md|ya?ml)\b")
_VAR = re.compile(r"^([A-Z_][A-Z0-9_]*)\s*[:+?]?=\s*(.*)$")
_NESTED = re.compile(r"\bmake\s+([\w-]+)")
#: Import edges a wall's entry script may be followed through. Six, not the selector's four: a
#: selector stops at a test, and a wall's entry point is a script whose imports run *at call time*,
#: so the proofs it calls sit deeper than a test would.
CLOSURE_DEPTH = 6


@functools.lru_cache(maxsize=8)
def _recipe(target: str, root: Path) -> str:
    """The lines `make <target>` runs, with `$(VARS)` and nested make targets expanded.

    The recipe is the wall's command in its real form: `make scenarios` is
    `python -m harness.scenarios.run`, and reading that is how the audit knows the corpus is an
    input. A target that does not exist returns `""`, which `inputs_for` reports rather than
    pretending a wall with no recipe reads only the Makefile.
    """
    makefile = root / "Makefile"
    if not makefile.is_file():
        return ""
    body: list[str] = []
    inside = False
    for line in makefile.read_text(encoding="utf-8").splitlines():
        if re.match(rf"^{re.escape(target)}\s*:(?!=)", line):
            inside = True
            continue
        if not inside:
            continue
        if line.startswith("\t"):
            body.append(line.strip())
        elif line.strip() and not line.startswith("#"):
            break
    text = "\n".join(body)
    for nested in sorted(set(_NESTED.findall(text)) - {target}):
        text += "\n" + _recipe(nested, root)
    return text


@functools.lru_cache(maxsize=8)
def _vars(root: Path) -> dict[str, str]:
    """The Makefile's simple variables, so `$(KIT_GUARD) uv run ...` names its guard."""
    found: dict[str, str] = {}
    makefile = root / "Makefile"
    if not makefile.is_file():
        return found
    for line in makefile.read_text(encoding="utf-8").splitlines():
        match = _VAR.match(line)
        if match and "$(" not in match.group(2):
            found[match.group(1)] = match.group(2)
    return found


def command_text(command: str, root: Path = ROOT) -> str:
    """What `command` really runs: a make target's recipe (recursively), or the command itself."""
    text = command
    for target in _NESTED.findall(command):
        text += "\n" + _recipe(target, root)
    for name, value in _vars(root).items():
        text = text.replace(f"$({name})", value)
    return text


def _strings_in(node: ast.AST) -> list[str] | None:
    """The string parts of a `ROOT / "dir" / "file"` chain, or `None` when it is not all paths."""
    parts: list[str] = []
    while isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        right = node.right
        if not isinstance(right, ast.Constant) or not isinstance(right.value, str):
            return None
        parts.append(right.value)
        node = node.left
    if not parts:
        return None
    return list(reversed(parts))


def _as_path(value: str, root: Path, *, directory: bool) -> str | None:
    """`value` as a repo-relative input path, or `None` when no such file or directory is here.

    A docstring is a string constant and every module has one, so the shape test comes first: a
    path has no whitespace and no newline, and it is short. Without it this walk "derived" the
    first paragraphs of `scripts/sabotage.py` as an input and the audit died on a 900-byte
    filename -- a reminder that a derivation needs its own refusal, not just its happy path.
    """
    clean = value.strip().strip("/")
    if not clean or ".." in clean.split("/") or len(clean) > 120:
        return None
    if any(one.isspace() for one in clean):
        return None
    target = root / clean
    if target.is_file():
        return clean
    if directory and target.is_dir():
        return f"{clean}/"
    return None


def _literals_of(rel_file: str, root: Path) -> set[str]:
    """Every repo path this python file names: `ROOT / "a" / "b"` chains and literal paths.

    This is the half a static import graph cannot see, and the half the old table got wrong: a
    module that *counts* `scripts/size_budgets.json` reads it by path, so the file is an input of
    the wall whose number it moves. Chains are taken whole -- the walk does not descend into a
    matched chain, or `ROOT / "scripts"` would put the entire directory in every stamp and the
    warning would fire on every commit, which is the same as no warning.
    """
    path = root / rel_file
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return set()
    found: set[str] = set()
    stack: list[ast.AST] = [tree]
    while stack:
        node = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.BinOp) and isinstance(child.op, ast.Div):
                parts = _strings_in(child)
                if parts is not None:
                    joined = _as_path("/".join(parts), root, directory=True)
                    if joined:
                        found.add(joined)
                        continue
            stack.append(child)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            joined = _as_path(node.value, root, directory=False)
            if joined:
                found.add(joined)
    return {one for one in found if tip_digest.keeps_document(one)}


@functools.lru_cache(maxsize=8)
def _graph(root: Path) -> selector_closure.ModuleGraph:
    return selector_closure.ModuleGraph(root)


@functools.lru_cache(maxsize=32)
def inputs_for(
    command: str, root: Path = ROOT, tracked: frozenset[str] | None = None
) -> tuple[str, ...]:
    """The files whose change can make this command's number wrong -- derived, never tabulated.

    Four sources the command names: its scripts, `-m` module, data paths, and repo paths named by
    every python file in its closure. The Makefile is an input because it *is* the command: a
    recipe passing `--strict-coverage` shifts what the wall measures. With `tracked`, untracked
    paths are removed before narrowing so ignored working-tree neighbours cannot alter the set.
    Anchor documents are kept only for the mutation wall whose command runs `scripts/sabotage.py`:
    another wall that reaches the catalogue through a static import chain does not read anchors,
    so an anchor document edit must not stale its certificate.
    """
    text = command_text(command, root)
    graph = _graph(root)
    entries: set[str] = {name for name in _SCRIPT.findall(text) if (root / name).is_file()}
    for module in _MODULE.findall(text):
        for candidate in selector_closure.module_file_candidates(module, graph.layout.path_roots):
            if (root / candidate).is_file():
                entries.add(candidate)
    inputs: set[str] = set()
    if (root / "Makefile").is_file():
        inputs.add("Makefile")
    for name in _DATA.findall(text):
        named = _as_path(name, root, directory=False)
        if named:
            inputs.add(named)
    depth = dict.fromkeys(entries, 0)
    queue = sorted(entries)
    inputs |= entries
    keep_docs = "scripts/sabotage.py" in entries
    certificate = "scripts/tip_stamps.json"
    while queue:
        current = queue.pop()
        literals = _literals_of(current, root)
        inputs |= (
            literals if keep_docs else {one for one in literals if not tip_digest.is_document(one)}
        ) - {certificate}
        if depth[current] >= CLOSURE_DEPTH:
            continue
        for reached in sorted(graph.files_imported_by(current)):
            if reached in depth:
                continue
            depth[reached] = depth[current] + 1
            inputs.add(reached)
            queue.append(reached)
    if tracked is not None:
        inputs = {
            one
            for one in inputs
            if one.rstrip("/") in tracked
            or (one.endswith("/") and any(other.startswith(one) for other in tracked))
        }
    return tuple(sorted(_narrow(inputs)))


def _narrow(paths: set[str]) -> set[str]:
    """Drop the directories that are only a *prefix* of a file already in the set.

    `SCRIPTS = ROOT / "scripts"` is a constant half of `SCRIPTS / "size_budgets.json"`, so a walk
    that reads both names `scripts/` as an input -- and then every commit anywhere in `scripts/`
    makes every wall stale, which is the same as no warning at all. A directory that survives is
    one the wall reads *as a directory*: no narrower path in this set covers it. Dot directories
    go: a wall that reads `.git` or `.cache` is not measuring the tree it stamps.
    """
    kept = {one for one in paths if not one.startswith(".")}
    return {
        one
        for one in kept
        if not one.endswith("/")
        or not any(other.startswith(one) and other != one for other in kept)
    }


def _git(args: tuple[str, ...], root: Path) -> str:
    """One git read through the repository's single process seam, `""` when it fails."""
    done = proc.run(("git", *args), cwd=root)
    return done.stdout if done.code == 0 else ""


@functools.lru_cache(maxsize=8)
def _tracked(root: Path) -> frozenset[str]:
    """Every file `HEAD` carries, so a certificate names something a reader can go and read.

    The derivation judges a path by this working tree (`_as_path` asks `Path.is_file()`), and those
    are not the same set: it collected `harness-local/corpus/`, which is manager-owned working
    protocol and has 0 tracked files. A path `HEAD` does not carry contributes nothing to
    `git ls-tree` and therefore nothing to the digest, so it can only be a count that never moves --
    a stamp claiming to watch something no commit can change.
    """
    return frozenset(_git(("ls-tree", "-r", "--name-only", "HEAD"), root).split("\n")) - {""}


def wall_inputs(command: str, declared: tuple[str, ...], root: Path = ROOT) -> tuple[str, ...]:
    """A wall's input set: what a human declared, united with what its command derives.

    Union and never substitution, because the derivation is right where it was written and blind
    where it was not -- see this module's docstring for the four-wall table that settles it. The
    declared half can only *widen* the watched set, so a table that forgets an input still cannot
    keep a green stamp, which is the whole point, and a table that names a directory keeps that
    directory after `_narrow` has dropped the ones the derivation over-collected.

    The derived half is filtered to paths `HEAD` carries before narrowing: an untracked narrower
    file cannot drop a tracked directory, and anything `git ls-tree` cannot see would be a silent
    constant. The declared half is kept as written -- a claim a reader argues with -- and
    `inputs_digest` reports an empty listing rather than a false one when every path is gone.
    """
    tracked = _tracked(root)
    return tuple(sorted(set(declared) | set(inputs_for(command, root, tracked))))
