"""What a claim may cover: the files a lane names, however it spells them.

A claim is a promise about **files**, not a tree: a promise about a tree is what makes a registry
territorial, and the point of this ledger is that it makes an edit surgical. Three briefs were
written as `CLAIM=evidence/recovery/` and `CLAIM="…/*.py"`, so refusing the *spelling* made them
unfollowable. This module expands the spelling — once, up front — and the ledger stores the files,
so the promise stays exactly as narrow as the rule ever was.

Split out of `scripts/lanes.py` when that file passed its 700-line budget adding the expansion:
the command layer and the path layer change for different reasons.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import unclaimed  # noqa: E402  # pyrefly: ignore[missing-import] - scripts/ is on sys.path

#: Code paths one claim may hold. Documentation is recorded without consuming a slot.
MAX_PATHS = 5
#: A documentation page cannot collide destructively: two lanes editing one is a merge, not a
#: lost file — and the change that must ship its doc is the same change.
DOC_SUFFIX = ".md"
#: A claim is a promise about files. These make it a promise about a tree instead.
PATTERN_CHARS = "*?["
#: Directories no claim ever covers: a claim is a promise about files a lane will edit.
NOT_SOURCE = frozenset({".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".cache"})


class Refusal(Exception):
    """A path or lane that cannot be claimed, in the words a lane needs to fix it."""


def claimable(raw: str, root: Path) -> str:
    """A claimed path as the ledger stores it — repo-relative — or a Refusal saying why not."""
    text = raw.strip()
    if not text:
        raise Refusal("an empty path is not a file")
    if any(character in text for character in PATTERN_CHARS):
        raise Refusal(f"{text}: a claim covers files, not a pattern; name each file")
    if text.endswith("/"):
        raise Refusal(f"{text} is a directory; a claim covers files, name the file")
    path = Path(text)
    full = (path if path.is_absolute() else root / path).resolve()
    try:
        relative = full.relative_to(root)
    except ValueError:
        raise Refusal(f"{text}: outside this checkout; a claim is about this tree") from None
    if full.is_dir():
        raise Refusal(f"{text} is a directory; a claim covers files, name the file")
    return relative.as_posix()


def source_files(found: list[Path], root: Path) -> list[Path]:
    """The files under `found` a claim may hold: real files, in no build or VCS directory."""
    resolved = root.resolve()
    kept: list[Path] = []
    for one in sorted(found):
        if not one.is_file():
            continue
        try:
            parts = one.resolve().relative_to(resolved).parts
        except ValueError:  # pragma: no cover - outside the checkout, refused later
            continue
        if not NOT_SOURCE.intersection(parts):
            kept.append(one)
    return kept


def expand(raw: str, root: Path) -> tuple[str, list[str]]:
    """A directory or a glob as the files it names, and the text that produced them."""
    text = raw.strip()
    if not text:
        raise Refusal("an empty path is not a file")
    trail = Path(text) if Path(text).is_absolute() else root / text
    tree = text.endswith("/") or any(character in text for character in PATTERN_CHARS)
    if not tree and not trail.is_dir():
        return "", [claimable(text, root)]
    if any(character in text for character in PATTERN_CHARS):
        found = source_files([Path(one) for one in root.glob(text)], root)
        if not found:
            raise Refusal(f"{text} matches no file in this checkout; check the pattern")
    else:
        if not trail.is_dir():
            raise Refusal(f"{text} is a directory; it holds no file, so there is nothing to claim")
        found = source_files(list(trail.rglob("*")), root)
        if not found:
            raise Refusal(f"{text} holds no file a claim could cover")
    return text, [one.resolve().relative_to(root.resolve()).as_posix() for one in found]


def code_paths(paths: list[str]) -> list[str]:
    """The paths that consume one of the five slots — everything a documentation page is not."""
    return [one for one in paths if not one.endswith(DOC_SUFFIX)]


def over_cap(given: list[str]) -> str:
    """The one message that fixes a too-wide claim: what to keep, what is over, and the line.

    The same shape `friction-fixes` prints, because a lane that has hit one ceiling should not
    have to learn a second vocabulary for the second one.
    """
    over = given[MAX_PATHS:]
    return (
        f"a claim covers at most {MAX_PATHS} paths of code, and {len(given)} were given "
        f"({len(over)} over)\n"
        f"        keep these {MAX_PATHS}: {' '.join(given[:MAX_PATHS])}\n"
        f"        over the limit: {' '.join(over)}\n"
        "        drop the extras, or split the job: claim the ones above in this lane and give "
        "the rest a lane of their own — two claims, two owners, no shared file\n"
        f"        (a `{DOC_SUFFIX}` is documentation: recorded with the rest without consuming a slot)"
    )


def free_said(path: str, root: Path, age_of, suffix: str = "") -> int:
    """`free:`, then every unclaimed worktree change the ledger could not see.

    A green `free` used to certify only that the ledger held no claim, which is not the question
    `--check` is asked. The worktree join is printed beneath it, and a clone git cannot list says
    so rather than passing as clean.
    """
    print(f"free: {path}{suffix}")
    found = unclaimed.changes(root, [path])
    if found is None:
        print("  worktrees NOT MEASURED: git could not list worktrees for this checkout")
        return 0
    here = root.resolve()
    for checkout, _name, minutes in found:
        where = "this checkout" if checkout.resolve() == here else str(checkout)
        waited = age_of(minutes) if minutes is not None else "an unknown age"
        print(f"  modified in {where} (unclaimed, {waited})")
    return 0
