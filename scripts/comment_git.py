"""The git and prose-comparison side of the comment gate's changed form.

`added_lines` reads `git diff -M` and the untracked list; `base_text` shows one path at BASE,
read at a rename's source, so the gate can tell a re-pointed comment from new prose; `pathless`
masks path and module references so the same comment compares equal across a rename. `body`,
`comment_prose` and `comment_blocks` strip delimiters and group consecutive lines so every
comment form compares alike.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import base_refusal  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

PATH_REF = re.compile(r"\b\w[\w.-]*(?:/[\w.-]*)+|\b\w+(?:\.\w+)+\b")


class DiffRefused(Exception):
    """A git call refused; the gate turns it into the same exit-2 refusal, in the same words."""


def pathless(text: str) -> str:
    """A comment's prose with path and module references masked, so re-pointed lines match."""
    return " ".join(PATH_REF.sub(" ", text).split())


def body(raw: str) -> str:
    """A comment token with its delimiters stripped, so one marker regex reads every form."""
    for opener, closer in (("/*", "*/"), ("<!--", "-->")):
        if raw.startswith(opener):
            return raw[len(opener) :].removesuffix(closer).strip()
    if raw.startswith("#"):
        return raw[1:].strip()
    if raw.startswith("//"):
        return raw[2:].strip()
    return raw.strip()


def comment_prose(raw: str) -> str:
    """A comment line without delimiters, so `#:`, `#`, `//` and `/* */` blocks compare alike."""
    return body(raw.strip()).lstrip(": ").strip()


def comment_blocks(lines: list[tuple[int, str]]) -> list[str]:
    """Consecutive comment lines as one block, so a rewrapped block compares as its prose."""
    blocks: list[list[str]] = []
    last: int | None = None
    for line, raw in sorted(lines):
        if blocks and last is not None and line == last + 1:
            blocks[-1].append(comment_prose(raw))
        else:
            blocks.append([comment_prose(raw)])
        last = line
    return [" ".join(block) for block in blocks]


def added_lines(
    root: Path, base: str, suffixes: tuple[str, ...]
) -> tuple[dict[str, set[int]], dict[str, str]]:
    """Line numbers this change added per path, untracked files whole, and renames by new path.

    `git diff -M` finds renames, so a pure move adds no line: a new comment line in a moved
    file is still an added line, and a brand-new file arrives as one whole hunk.
    """
    base = base_refusal.diff_ref(root, base)
    diff = proc.run(
        ["git", "-C", str(root), "diff", "--unified=0", "--no-color", "-M", base],
        cwd=root,
    )
    if diff.code != 0:
        raise DiffRefused(
            f"comments: cannot diff against {base!r}: {diff.stderr.strip() or 'git refused'}"
        )
    added: dict[str, set[int]] = {}
    renames: dict[str, str] = {}
    current: str | None = None
    renamed_from: str | None = None
    for line in diff.stdout.splitlines():
        if line.startswith("rename from "):
            renamed_from = line[len("rename from ") :]
        elif line.startswith("rename to ") and renamed_from is not None:
            renames[line[len("rename to ") :]] = renamed_from
            renamed_from = None
        elif line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("@@") and current is not None:
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if match:
                start = int(match.group(1))
                span = int(match.group(2) or 1)
                added.setdefault(current, set()).update(range(start, start + span))
    untracked = proc.run(
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard"], cwd=root
    )
    if untracked.code != 0:
        raise DiffRefused(f"comments: cannot list untracked files: {untracked.stderr.strip()}")
    for rel in untracked.stdout.splitlines():
        if rel.endswith(suffixes):
            path = root / rel
            try:
                added[rel] = set(range(1, len(path.read_text(encoding="utf-8").splitlines()) + 1))
            except OSError as exc:
                raise DiffRefused(f"comments: cannot read {rel}: {exc}") from exc
    return added, renames


def base_text(root: Path, base: str, source: str) -> str | None:
    """A path's text at the merge-base of `base` and HEAD, or None when it was not there."""
    base = base_refusal.diff_ref(root, base)
    shown = proc.run(["git", "-C", str(root), "show", f"{base}:{source}"], cwd=root)
    return shown.stdout if shown.code == 0 and shown.stdout else None
