"""The guard's child environment: drop the harness's `TDT_` names, keep the app's settings.

The guard has no hand-maintained list of parameters to strip. The rule is derived from the tree:

* every `TDT_` name matched by a non-test Python/shell source under `scripts/`, `harness/` or
  `backend/app/`, plus the root `conftest.py` and `Makefile`, is a name the repository's own code
  may hand a child (a bounded identifier: `OBSERVER_OWNED_TDT_ENV` yields nothing);
* minus the `TDT_` names `backend/app/config*.py`'s `Settings` declares, which are the app's
  configuration and pass through untouched.

Everything in that difference is popped from the child's environment. A name nobody in the tree
mentions (a reader's typo such as a mis-typed setting) is not popped, so `Settings` still refuses
it; a typo whose spelling *is* mentioned somewhere in-tree (`TDT_MODEL_DIR`, one letter off
`TDT_MODELS_DIR`) is popped, so that guarantee covers only names no non-test source mentions.
Adding a new reader is covered without editing a list: this module is also the CLI the shell
fallback launches (`python -c ... main(sys.argv[1:])`), so both launch paths obey the same rule.
"""

from __future__ import annotations

import ast
import os
import re
import sys
from collections.abc import Iterable, MutableMapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_TDT = re.compile(r"(?<![A-Za-z0-9_])TDT_[A-Z0-9_]+")


def _class_fields(
    table: dict[str, Path],
) -> dict[str, tuple[set[str], set[str], set[str]]]:
    """Field names, local base names and `TDT_` aliases for classes in `config*.py`."""
    found: dict[str, tuple[set[str], set[str], set[str]]] = {}
    for path in sorted(table.values()):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            fields: set[str] = set()
            aliases: set[str] = set()
            for stmt in node.body:
                if not isinstance(stmt, ast.AnnAssign) or not isinstance(stmt.target, ast.Name):
                    continue
                annotation = stmt.annotation
                if (
                    isinstance(annotation, ast.Subscript)
                    and isinstance(annotation.value, ast.Name)
                    and annotation.value.id == "ClassVar"
                ):
                    continue
                field_aliases: set[str] = set()
                if isinstance(stmt.value, ast.Call):
                    for keyword in stmt.value.keywords:
                        if keyword.arg != "validation_alias":
                            continue
                        field_aliases.update(
                            child.value.upper()
                            for child in ast.walk(keyword.value)
                            if isinstance(child, ast.Constant)
                            and isinstance(child.value, str)
                            and child.value.startswith("TDT_")
                        )
                if field_aliases:
                    aliases.update(field_aliases)
                else:
                    fields.add(stmt.target.id)
            bases = {base.id for base in node.bases if isinstance(base, ast.Name)}
            found[node.name] = (fields, bases, aliases)
    return found


def declared_tdt_names(root: Path = ROOT) -> set[str]:
    """The `TDT_` names `Settings` declares (its fields, aliases and inherited classes)."""
    files = {path.name: path for path in sorted((root / "backend" / "app").glob("config*.py"))}
    classes = _class_fields(files)

    def collect(name: str, seen: set[str]) -> set[str]:
        if name in seen or name not in classes:
            return set()
        seen.add(name)
        fields, bases, aliases = classes[name]
        out = {f"TDT_{field.upper()}" for field in fields} | set(aliases)
        for base in bases:
            out |= collect(base, seen)
        return out

    return collect("Settings", set())


def source_files(root: Path = ROOT) -> tuple[Path, ...]:
    """Every non-test Python/shell source under `scripts/`, `harness/`, `backend/app/`, and root."""
    found = [root / "conftest.py", root / "Makefile"]
    for base in (root / "scripts", root / "harness", root / "backend" / "app"):
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix not in {".py", ".sh"}:
                continue
            try:
                rel = path.relative_to(root)
            except ValueError:  # pragma: no cover - both roots are under `root`
                continue
            if "tests" in rel.parts or "__pycache__" in rel.parts or path.name.startswith("test_"):
                continue
            found.append(path)
    return tuple(found)


def mentioned_tdt_names(root: Path = ROOT) -> set[str]:
    """Every `TDT_` token in the repository's non-test sources (comments included)."""
    found: set[str] = set()
    for path in source_files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        found.update(_TDT.findall(text))
    return found


def popped_tdt_names(root: Path = ROOT) -> tuple[str, ...]:
    """The `TDT_` names the guard removes from a child: mentioned in-tree minus `Settings`."""
    return tuple(sorted(mentioned_tdt_names(root) - declared_tdt_names(root)))


def scrub_environ(environ: MutableMapping[str, str], names: Iterable[str]) -> None:
    """Remove every key whose upper-case name is in `names` (the app polices the prefix thus)."""
    dropped = {name.upper() for name in names}
    for key in [one for one in environ if one.upper() in dropped]:
        environ.pop(key, None)


def main(argv: Sequence[str]) -> int:
    """CLI for the unqueued launch path: scrub this process's env, then become the command."""
    if not argv:
        print("guard_env: no command", file=sys.stderr)  # noqa: T201 - a CLI refusal
        return 2
    scrub_environ(os.environ, popped_tdt_names())
    try:
        os.execvp(argv[0], list(argv))  # noqa: S606 - argv, never a shell
    except OSError as error:
        print(  # noqa: T201 - a CLI failure
            f"guard_env: cannot run {argv[0]}: {error.strerror}", file=sys.stderr
        )
    return 127
