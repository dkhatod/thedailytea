"""A tracked doc that lost a heading lost a section, and nothing else notices.

On 14 Dec 2026 a lane committed `harness/README.md` from a worktree written against an older copy.
Two sections went with it — `## What will this selection cost? (cost)` and
`## How many shipped defects would this suite have caught? (defect replay)`, 46 lines,
and the exit contracts inside them. Nothing was red: a Markdown file has no schema, and
the only reason anyone found out is that a second copy existed to diff against. A section
is data a reader navigates by, so deleting one is a decision, and a decision leaves a
trace (`--allow`) or a red line here.

**A heading's identity is its words, anywhere in the same file, at any level.** The key is the text
after the hashes, whitespace-collapsed and case-folded:

* `## Cost` -> `### Cost`, moved below another section: **passes**. Position drifts constantly in
  this repository (a lane inserts a paragraph above), and a relevel keeps the section.
* `## Cost` -> `## What a run spends`: **fails**. A reword is a section replaced — the old words
  died — so it cannot dodge the check; it has to be recorded with `--allow`.
* `## Cost` deleted: **fails**, and names the line.

Words are the one part of a heading that changes only when a human edits it, which is
exactly the act that should be a decision. A body line that repeats a heading's words is
not a survivor: the unit is a heading line, not a string.

A whole document deleted is **named and counted, not fatal** (`deleted docs/x.md: 12
heading(s) went with the file`). This branch deleted 17 docs as a decision in `f304f78b`;
making that fatal would need 262 allow-lines and the gate would be switched off within the
week. Exit 1 is reserved for a section lost from a document that survives — the incident's
shape.

**A recorded decision is a tracked file, not a flag.** `--allow` dies with the invocation that
typed it: on 16 Dec a lane corrected ADR-0095's heading (the resolver it named had moved, so the
section was retitled), ran with `--allow`, went green, and left every other caller red — the
gate runs the script bare from `Makefile`'s scoped static line, from the 0-changed branch of
`verify-static-changed`, from `make quick` and from CI. So the decisions live in
`scripts/doc_heading_allows.toml`, read on every run, tracked in git: a fresh clone and CI honour
the same rows and nobody has to remember a flag. A row carries its `why`, the run prints each
row it honoured, and a row that matches nothing is *named* and does not fail — a correction can
land before or after the doc edit that needs it, and a red there would make the merge order a
gate. `--allow` stays for the one-off measurement.

    uv run python scripts/check_doc_headings.py [--base origin/main] [--all] [--allow FILE:HEADING]

| exit | means |
| ---- | ----- |
| 0 | every doc in scope still has every heading it had at the base (the last line says how many) |
| 1 | a heading was removed with no replacement in that file (each one named, with its `--allow`) |
| 2 | **nothing was compared**: the base does not resolve, or the tree has no tracked `*.md` |

A change that touches no doc is exit 0 with `0 of N tracked doc(s) compared` — measuring
nothing needs a base or a corpus, not an empty diff. `--all` measures the whole corpus anyway.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

#: The repository this script lives in, so `harness.core.proc` imports as a package whatever
#: directory the sweep is measured in: `main` reads `Path.cwd()`, which may be a scratch clone.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: `^#{1,3} ` — ATX headings of level 1-3 only, as the sections a reader navigates by. A closing
#: sequence (`## Cost ##`) is stripped from the key, not from the line the finding quotes.
HEADING = re.compile(r"^(#{1,3}) +(.*\S)[ \t]*$", re.MULTILINE)
CLOSING = re.compile(r"\s*#+\s*$")

#: A whole-file deletion is named one per line up to here, then counted. This branch deleted 17
#: docs as one decision (`f304f78b`); 17 lines on every run is noise a lane learns to scroll past.
LISTED_DELETIONS = 5


class Unmeasurable(Exception):
    """Nothing could be compared: no base, or no tracked doc. Exit 2, never a pass."""


@dataclass(frozen=True)
class Loss:
    """One heading the base had that the head no longer has anywhere in the same file."""

    doc: str
    heading: str


@dataclass(frozen=True)
class Scope:
    """What one run measured, so a green can say what it was bought with."""

    base: str
    base_sha: str
    tracked: int
    compared: int
    added: tuple[str, ...] = ()
    #: (path, headings that went with the file) — one line each, never fatal (see above).
    deleted: tuple[tuple[str, int], ...] = ()
    allowed: tuple[str, ...] = ()
    #: Recorded rows this run did not need: named, never fatal (the merge-order case).
    unmatched: tuple[str, ...] = ()


@dataclass(frozen=True)
class Allow:
    """One recorded heading correction: the doc, the dead heading's words, and why it died."""

    doc: str
    heading: str
    why: str


#: The tracked file the decisions live in, relative to the measured root. Tracked rather than
#: passed, because the flag is exactly what did not survive 16 Dec (see the module docstring).
ALLOWS_FILE = Path("scripts") / "doc_heading_allows.toml"


def allow_rows(root: Path) -> tuple[Allow, ...]:
    """The tracked allow file's rows, or none when this tree has recorded no correction.

    A malformed file is `Unmeasurable`, never an empty list: a sweep that silently ignored a
    broken record would be a gate switched off by a typo, and the exit would read as a pass.
    """
    path = root / ALLOWS_FILE
    if not path.is_file():
        return ()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as why:
        raise Unmeasurable(f"{ALLOWS_FILE} is not TOML: {why}") from why
    rows = data.get("allow", [])
    if not isinstance(rows, list):
        raise Unmeasurable(f"`[[allow]]` rows must be a list of tables in {ALLOWS_FILE}")
    found: list[Allow] = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise Unmeasurable(f"row {index} in {ALLOWS_FILE} is not a table")
        missing = [key for key in ("doc", "heading", "why") if not str(row.get(key, "")).strip()]
        if missing:
            raise Unmeasurable(
                f"row {index} in {ALLOWS_FILE} has no {', '.join(missing)}: a recorded removal is "
                "a decision, and a decision says why"
            )
        found.append(
            Allow(
                doc=str(row["doc"]).strip(),
                heading=str(row["heading"]).strip(),
                why=" ".join(str(row["why"]).split()),
            )
        )
    return tuple(found)


def _key(heading: str) -> str:
    """The heading's identity: its words, at any level, with any closing hashes."""
    return " ".join(CLOSING.sub("", heading.lstrip("#").strip()).split()).casefold()


def headings(text: str) -> list[str]:
    """Every level 1-3 heading line, in file order, as written."""
    return [match.group(0).strip() for match in HEADING.finditer(text)]


def compare(base_text: str, head_text: str) -> list[str]:
    """The base headings whose words are nowhere in the head text, in base order."""
    survivors = {_key(heading) for heading in headings(head_text)}
    return [heading for heading in headings(base_text) if _key(heading) not in survivors]


def _git(root: Path, *args: str, text: bool = True) -> proc.Ran:
    """One git question about `root`; `text=False` for the NUL-framed and batch answers."""
    return proc.run(["git", *args], cwd=root, text=text)


def resolve(root: Path, base: str) -> str | None:
    """The commit `base` names in this tree, or None. Never guesses a default base."""
    done = _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    found = done.stdout.strip()
    return found if done.code == 0 and found else None


def tracked_docs(root: Path) -> list[str]:
    """Every `*.md` git tracks here. An untracked doc has no base side, so nothing to lose."""
    done = _git(root, "ls-files", "-z", "--", "*.md")
    return [one for one in done.stdout.split("\0") if one]


def base_docs(root: Path, sha: str) -> dict[str, str]:
    """Every `*.md` in `sha`'s tree, read with one `ls-tree` and one `cat-file --batch`.

    One process each, so `--all` over 348 docs costs two git processes rather than 348.
    """
    listing = _git(root, "ls-tree", "-r", "-z", "--full-tree", sha, text=False)
    blobs: dict[str, str] = {}
    for entry in listing.stdout.split(b"\0"):
        if not entry:
            continue
        meta, _, path = entry.partition(b"\t")
        fields = meta.decode().split()
        if len(fields) == 3 and fields[1] == "blob" and path.decode().endswith(".md"):
            blobs[path.decode()] = fields[2]
    if not blobs:
        return {}
    wanted = sorted(set(blobs.values()))
    read = proc.run(
        ["git", "cat-file", "--batch"],
        cwd=root,
        input=("\n".join(wanted) + "\n").encode(),
        text=False,
    )
    texts: dict[str, str] = {}
    at = 0
    for blob in wanted:
        end = read.stdout.index(b"\n", at)
        size = int(read.stdout[at:end].split()[2])
        texts[blob] = read.stdout[end + 1 : end + 1 + size].decode("utf-8", "replace")
        at = end + 1 + size + 1
    return {path: texts[blob] for path, blob in blobs.items()}


def _changed(root: Path, sha: str) -> tuple[list[tuple[str, str]], list[str], list[str]]:
    """The docs a change touches: (base path, head path) pairs, plus added and deleted paths.

    Renames are followed (`git diff -M`), so `git mv docs/a.md docs/b.md` compares the doc with
    itself instead of reporting every heading in it as removed.
    """
    done = _git(root, "diff", "--name-status", "-z", "-M", sha, text=False)
    parts = done.stdout.split(b"\0")
    pairs: list[tuple[str, str]] = []
    added: list[str] = []
    deleted: list[str] = []
    at = 0
    while at < len(parts) - 1 and parts[at]:
        status = parts[at].decode()
        if status[0] in "RC":  # two paths follow: (old, new)
            old, new = parts[at + 1].decode(), parts[at + 2].decode()
            at += 3
            if not new.endswith(".md"):
                continue
            if status[0] == "R":
                pairs.append((old, new))
            else:
                added.append(new)
            continue
        path = parts[at + 1].decode()
        at += 2
        if not path.endswith(".md"):
            continue
        if status[0] == "D":
            deleted.append(path)
        elif status[0] == "A":
            added.append(path)
        else:
            pairs.append((path, path))
    return pairs, added, deleted


def _head_text(root: Path, path: str) -> str | None:
    """The doc as the working tree has it, or None if the file is not there."""
    target = root / path
    return target.read_text(encoding="utf-8", errors="replace") if target.is_file() else None


def _allow_keys(entries: Sequence[str]) -> dict[str, set[str]]:
    """`FILE:HEADING` -> {file: {heading keys}}. A heading is compared by words, not by level."""
    allowed: dict[str, set[str]] = {}
    for entry in entries:
        path, _, heading = entry.partition(":")
        if not path or not heading:
            raise Unmeasurable(f"--allow needs <file>:<heading>, not {entry!r}")
        allowed.setdefault(path, set()).add(_key(heading))
    return allowed


def scan(
    root: Path, base: str = "origin/main", *, everything: bool = False, allow: Sequence[str] = ()
) -> tuple[Scope, list[Loss]]:
    """Compare the heading sets of the docs in scope. Raises `Unmeasurable` when there are none."""
    sha = resolve(root, base)
    if sha is None:
        raise Unmeasurable(f"base {base!r} is not a commit in this tree (fetch it, or --base)")
    before = base_docs(root, sha)
    tracked = tracked_docs(root)
    if not before and not tracked:
        raise Unmeasurable(f"no tracked *.md in {root}")
    rows = allow_rows(root)
    allowed = _allow_keys([f"{row.doc}:{row.heading}" for row in rows] + list(allow))
    #: (doc, heading key) -> why, for the rows this run honours: the reason is the report.
    reason = {(row.doc, _key(row.heading)): row.why for row in rows}
    honoured: set[tuple[str, str]] = set()

    if everything:
        at_head = {
            path for path in set(before) | set(tracked) if _head_text(root, path) is not None
        }
        pairs = [(path, path) for path in sorted(at_head & set(before))]
        added = tuple(sorted(at_head - set(before)))
        deleted = tuple(sorted(set(before) - at_head))
    else:
        pairs, added_paths, deleted_paths = _changed(root, sha)
        added = tuple(sorted(added_paths))
        deleted = tuple(sorted(deleted_paths))

    losses: list[Loss] = []
    recorded: list[str] = []
    pointers: list[tuple[str, int]] = []
    compared = 0
    for base_path, head_path in pairs:
        base_text = before.get(base_path)
        head_text = _head_text(root, head_path)
        if base_text is None or head_text is None:
            continue
        compared += 1
        stripped = head_text.strip()
        if len(stripped) < 300 and stripped.startswith(("Moved to ", "Archived: ", "Removed;")):
            if gone := len(headings(base_text)):
                pointers.append((head_path, gone))
            continue
        keep = allowed.get(head_path, set()) | allowed.get(base_path, set())
        for heading in compare(base_text, head_text):
            key = _key(heading)
            if key in keep:
                for path in (head_path, base_path):
                    honoured.add((path, key))
                why = reason.get((head_path, key)) or reason.get((base_path, key))
                recorded.append(f"{head_path}: {heading}" + (f" — {why}" if why else ""))
            else:
                losses.append(Loss(head_path, heading))

    scope = Scope(
        base=base,
        base_sha=sha,
        tracked=len(tracked),
        compared=compared,
        added=added,
        deleted=tuple((path, len(headings(before[path]))) for path in deleted if path in before)
        + tuple(pointers),
        allowed=tuple(recorded),
        unmatched=tuple(
            f"{row.doc}: {row.heading}"
            for row in rows
            if (row.doc, _key(row.heading)) not in honoured
        ),
    )
    return scope, losses


def _allow_hint(loss: Loss) -> str:
    """The exact flag that records this loss, copyable."""
    return f"--allow '{loss.doc}:{loss.heading.lstrip('#').strip()}'"


def format(scope: Scope, losses: list[Loss]) -> list[str]:
    """The report, summary last: what was measured, what died, and how to record a decision."""
    listed = scope.deleted[:LISTED_DELETIONS]
    lines = [
        f"deleted {path}: {count} heading(s) went with the file (a whole-file decision)"
        for path, count in listed
    ]
    if rest := scope.deleted[len(listed) :]:
        gone = sum(count for _, count in rest)
        lines.append(f"deleted {len(rest)} more doc(s) whole: {gone} heading(s) went with them")
    lines += [f"recorded {one}" for one in scope.allowed]
    if scope.unmatched:
        lines.append(
            f"doc-headings: {len(scope.unmatched)} recorded correction(s) did not apply to this "
            f"tree ({'; '.join(scope.unmatched)}) — the heading is back, or this base predates "
            "the edit that needs it. Named, not fatal: `scripts/doc_heading_allows.toml`"
        )
    for loss in losses:
        lines.append(f'{loss.doc}: heading removed with no replacement: "{loss.heading}"')
        lines.append(f"  to record the decision: {_allow_hint(loss)}")
    measured = (
        f"{scope.compared} of {scope.tracked} tracked doc(s) compared against "
        f"{scope.base} ({scope.base_sha[:8]})"
    )
    if losses:
        lines.append(
            f"doc-headings: {len(losses)} heading(s) removed with no replacement — {measured}"
        )
    else:
        recorded = f"; {len(scope.allowed)} decision(s) recorded" if scope.allowed else ""
        lines.append(f"doc-headings: no heading removed — {measured}{recorded}")
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A doc cannot lose a heading without a decision.")
    parser.add_argument(
        "--base", default="origin/main", metavar="REF", help="the ref to compare with"
    )
    parser.add_argument(
        "--all",
        dest="everything",
        action="store_true",
        help="compare every tracked doc, not only the ones this change touches",
    )
    parser.add_argument(
        "--allow",
        action="append",
        default=[],
        metavar="FILE:HEADING",
        help="record a removed heading as a decision (repeatable)",
    )
    args = parser.parse_args(argv)
    try:
        scope, losses = scan(Path.cwd(), args.base, everything=args.everything, allow=args.allow)
    except Unmeasurable as why:
        print(f"doc-headings: nothing to compare — {why}")
        print("doc-headings: exit 2, which is not a pass")
        return 2
    for line in format(scope, losses):
        print(line)
    return 1 if losses else 0


if __name__ == "__main__":
    sys.exit(main())
