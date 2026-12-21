"""The kill-map file: one format, written by the probe and read by the value report.

A kill map answers a question the probe's score cannot: **which test** killed each mutant, and
whether it was the *only* one. It exists because `-x` makes every kill look unique — pytest stops
at the first failure — so a score built on `-x` measures alphabetical order, not detection.

The file is the contract between two tools (`scripts/mutation_probe.py` writes it,
`scripts/value_signals.py` reads it) and between two runs (it is the cache that makes a second
report seconds). It lives in its own module so the shape has exactly one owner: a reader that
guessed the shape, or a writer that added a field nobody reads, would both be silent bugs.

**`all_killers` is the honesty flag.** `true` means the run collected every failing test per
mutant, so "one killer" means "only this test noticed". A document with `false` cannot be used to
claim uniqueness, and `value_signals` refuses it by name rather than reading it.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # the probe imports this module; this module must not import the probe
    import argparse

    from mutation_probe import Report  # pyrefly: ignore[missing-import] - a sibling script

TOOL = "mutation_probe"
SUFFIX = ".json"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """The one flag that makes a kill map: `--keep-kills PATH`."""
    parser.add_argument(
        "--keep-kills",
        default="",
        metavar="PATH",
        help="record which tests killed each mutant (JSON; PATH may be a directory); runs without"
        " -x so 'only this test noticed' is measured, not assumed",
    )


def path_for(target: Path, module: Path, *, root: Path) -> Path:
    """One document per module, under the module's own path. A `.json` path is that one file;
    anything else is a directory.

    Keyed by the module's **path**, not its stem: three `plan.py` files in three packages were one
    `plan.json`, each module overwriting the last, so a percentage beside `plan.py` belonged to
    whichever module finished last and could not be reproduced. Mirrored under `target`, a
    collision is impossible rather than rarer: two modules are two paths.

    The rule keys on the suffix, not on whether the directory exists yet: keyed on existence, the
    first module's document became the file for the second module and silently overwrote it.
    """
    if target.suffix == SUFFIX:
        return target
    return (target / _where(module, root)).with_suffix(SUFFIX)


def _where(module: Path, root: Path) -> Path:
    """The module's path from `root`, or from the filesystem root when it sits outside the tree.

    `--keep-kills` takes whatever path a caller gives it, so the fallback is a real case: an
    absolute path is still unique, which is the only property this key needs.
    """
    resolved = module.resolve()
    try:
        return resolved.relative_to(Path(root).resolve())
    except ValueError:
        return Path(*resolved.parts[1:])


def _keyed(directory: Path, path: Path, module: str) -> bool:
    """True when this file's name is the module's own path — the key this format uses now."""
    return path.relative_to(directory) == Path(module).with_suffix(SUFFIX)


def is_legacy(directory: Path, path: Path, document: Any) -> bool:
    """True when the file is named by the module's stem: a map from before the path key.

    It is not wrong, only nameless — the document still says which module it measured, so it can
    be read. What it cannot do is sit *beside* a path-keyed map of the same module, because the
    two would be two rows and two copies of one number that disagree.
    """
    module = document.get("module") if isinstance(document, dict) else None
    return isinstance(module, str) and bool(module) and not _keyed(directory, path, module)


def maps(directory: Path) -> list[Path]:
    """Every kill map under `directory`, one per module, the path-keyed name winning.

    One owner of "which files in this directory are maps", because a reader that missed the
    nested layout would report a module as having no kill map while its map sat on disk. A
    stem-keyed file is read only when no path-keyed map covers the same module: the day after
    this rule changed, a cache holds both, and counting both halves each module's share.

    Whether a file is well *formed* is not decided here — an unparsable file is passed through so
    the caller can refuse it by name rather than have it vanish (`is_kill_map` is that check).
    """
    if not directory.is_dir():
        return []
    named: dict[str, Path] = {}
    unreadable: list[Path] = []
    for path in sorted(directory.rglob("*" + SUFFIX)):
        document = _read(path)
        module = document.get("module") if isinstance(document, dict) else None
        if not isinstance(module, str) or not module:
            unreadable.append(path)
            continue
        if module not in named or _keyed(directory, path, module):
            named[module] = path
    return sorted([*named.values(), *unreadable])


def _read(path: Path) -> Any:
    """The file's JSON, or `None` — a map this reader cannot parse is the caller's refusal."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def refuse_many(modules: list[Path], target: str) -> str:
    """Why this combination cannot be written, or "" when it can."""
    if target and len(modules) > 1 and Path(target).suffix == SUFFIX:
        return (
            "refused: --keep-kills PATH is one document per module; give a directory"
            " (one JSON per module) or one module path"
        )
    return ""


def is_kill_map(document: Any) -> bool:
    """The shape, by content rather than by file name: a corpus or a cache can sit beside it."""
    return (
        isinstance(document, dict)
        and isinstance(document.get("mutants"), list)
        and "module" in document
        and document.get("tool", TOOL) == TOOL
    )


def document(
    report: Report, module: Path, *, source: str, root: Path, head: str, file_sha256: str
) -> dict[str, Any]:
    """The whole map: per mutant, every test that noticed, and the flag that makes it usable."""
    return {
        "tool": TOOL,
        "module": module.resolve().relative_to(root.resolve()).as_posix(),
        "sha": head,
        "file_sha256": file_sha256,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": source,
        "all_killers": True,
        "mutants": [
            {
                "ident": one.mutation.ident,
                "line": one.mutation.line,
                "kind": one.mutation.kind,
                "note": one.mutation.note,
                "verdict": one.verdict,
                "detail": one.detail,
                "seconds": round(one.seconds, 2),
                "files": list(one.files),
                "killers": list(one.killers),
            }
            for one in report.outcomes
        ],
        "judged": report.judged,
        "killed": report.killed,
        "survived": report.survived,
        "invalid": report.invalid,
        "skipped": report.skipped,
        "seconds": round(report.total_seconds, 2),
    }


def write(
    report: Report,
    module: Path,
    *,
    source: str,
    root: Path,
    head: str,
    file_sha256: str,
    target: Path,
    out: Any = sys.stdout,
) -> Path:
    """Write the document, then say in one line what a reader may conclude from it."""
    path = path_for(target, module, root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    found = document(report, module, source=source, root=root, head=head, file_sha256=file_sha256)
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    unique = sum(1 for one in report.outcomes if len(one.killers) == 1)
    print(
        f"\nkill map: {path} — {len(found['mutants'])} mutants, "
        f"{unique} killed by exactly one test ({report.total_seconds:.0f}s of mutation)",
        file=out,
    )
    return path
