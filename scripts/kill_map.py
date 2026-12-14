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


def path_for(target: Path, module: Path) -> Path:
    """One document per module. A `.json` path is that one file; anything else is a directory.

    The rule keys on the suffix, not on whether the directory exists yet: keyed on existence, the
    first module's document became the file for the second module and silently overwrote it.
    """
    if target.suffix == SUFFIX:
        return target
    return target / (module.stem + SUFFIX)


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
    path = path_for(target, module)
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
