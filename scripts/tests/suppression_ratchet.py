"""The suppression walk behind `test_static_argv_parity.py`: what silences a finding, and why.

Split from the parity test when that file hit the 700-line ceiling and the type-ignore half was
added: the rules are one owner here, and the test that calls them stays a list of assertions.
"""

from __future__ import annotations

import io
import os
import re
import sys
import tokenize
import tomllib
from collections import Counter
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: **What this ratchet now means, in one line: an import ignore the rig forces is free, and a
#: silenced finding is not.** A `# pyrefly: ignore[kind]` comment is classified by its kind, so
#: the number that moved three times in one December evening for a reason no reviewer should read
#: is gone. `ignore[missing-import]` under `scripts/` or `harness/` is the house pattern (those
#: trees run by path, so pyrefly cannot resolve the import, and the ignore names the rig: see
#: harness/tests/test_capacity.py:49); it is counted — the test asserts the count is non-zero, so
#: a walk that silently stops seeing the tree is red — and it is never refused.
#: Everything else must carry a reason in the sibling `pyrefly_suppressions.toml`, exactly as
#: `backend/vulture_whitelist.py` carries one per mechanism — and unlike a ceiling, the table says
#: *which* silence was bought and why, so a reviewer reads an argument instead of a delta.
HOUSE_PATTERN_KIND = "missing-import"
#: The trees where code runs by path rather than by package. A `missing-import` ignore is the rig
#: there; the same ignore in `backend/` or `plugins/` would be a real broken import, so it is not
#: free — which is why this is a directory list and not a blanket kind exemption.
HOUSE_PATTERN_DIRS = ("harness", "scripts", "tools")
#: The floor, per population: how many `# pyrefly: ignore` comments this tree holds under exactly
#: `_SUPPRESSION` below and its `noqa`-prefixed spelling, split by the tree that holds them.
#: Constants, not a recount: the first version of this walk anchored at the `#` and read 11 of 466
#: house sites while passing every refusal, so a spelling that leaves the walk (the ruff pragma then
#: the directive, in one comment, read as a suffix) drops the count here by name instead of green.
#:
#: Measured 15 Dec: `{'scripts/': 440, 'harness/': 70}`. Two floors because the house spelling is
#: two trees: the `noqa: E402` rig lines live in `scripts/`, and a walk that stopped reading them
#: would lose 440 sites while `harness/`'s 70 kept the total looking healthy. Slack 1 %, because the
#: blindness is total (the anchored mistake read 11 of 466) and paying a suppression down is an
#: ordinary honest edit. Measured 16 Dec on `3fd7d1725` with the type-ignore half in: scripts/ 566
#: (537 `# pyrefly:` + 29 `# type:`), harness/ 108 (75 + 33) — the floors below sit 1 % under those
#: (6 and 1 sites of slack), so losing the whole type half (62 sites in these two trees, 63 with
#: evidence/) reads 537/75 and the floors refuse it, while an honest paydown stays green. The
#: floors moved with the rebase's 4 new `missing-import` ignores under `scripts/`.
FLOOR_SUPPRESSIONS = {"scripts/": 560, "harness/": 80, "tools/": 30}
SUPPRESSION_REGISTRY = Path(__file__).with_name("pyrefly_suppressions.toml")

_SUPPRESSION = re.compile(r"(?<![`\w])#\s*pyrefly:\s*ignore")
#: The other spelling a lane can silence a finding with: `# type: ignore[kind]` is honoured by
#: pyrefly exactly like its own directive (probed: one `# type: ignore[arg-type]` on a bad call
#: reports 0 errors), so a lane could swap `# pyrefly: ignore` for it and stay green while the
#: registry never saw the site. Classified by the same rules and in the same walk, scoped to the
#: trees where the registry already governs suppressions (see `_TYPE_IGNORE_DIRS`).
_TYPE_IGNORE = re.compile(r"(?<![`\w])#\s*type:\s*ignore")
#: Which top-level trees the `# type: ignore[...]` half of the walk reads. Measured on this base
#: (`3fd7d1725`): 445 `# type: ignore` comments in the tree, 382 of them in `backend/` across 151
#: files - a row per site there is a table of guesses, not reasons. Every one of the walk's 612
#: `# pyrefly:` suppressions lives under `scripts/` (537) or `harness/` (75), zero in `backend/`;
#: `evidence/` holds the live `# type: ignore[dict-item]` in `evidence/projection/census.py:884`.
#: So the registry's type-ignore half covers those three trees (62 comments in 29 files + 1 in
#: evidence) and the trees outside it are backend/frontend/plugins today, which carry legacy mypy
#: ignores. Those are not unguarded: pyrefly checks `.`, so a new ignore there still silences a
#: finding, and `FROZEN_OUT_OF_SCOPE_TYPE_IGNORES` below holds their exact counts.
_TYPE_IGNORE_DIRS = frozenset({"scripts", "harness", "evidence", "tools"})
#: The trees `_TYPE_IGNORE_DIRS` leaves out, whose `# type: ignore` comments are frozen instead of
#: tabled (380 legacy backend comments in 150 files would be 150 invented reasons). The walk takes
#: the complement rather than this hand-written list: every non-hidden top-level tree holding a
#: `.py`/`.pyi` is a key, a loose root file is the key `.`, so a new top-level tree (`tools/x.py`)
#: or a root `probe.py` is a new key (or a raised `.`) and reds instead of staying invisible.
#: `frontend/scripts/**` is excluded from pyrefly (`PYREFLY_EXCLUDES`), so the frontend 0 there is
#: belt-and-braces. The exact tokenized count is asserted against this constant, so an addition
#: reds without demanding rows, and a removal lowers the number in the same diff that pays it
#: down — a walk that went blind reads 0 and reds too.
FROZEN_OUT_OF_SCOPE_TYPE_IGNORES = {".": 0, "backend": 302, "frontend": 0, "plugins": 0}
#: The directive may follow a ruff `noqa` pragma in the same comment: 300 sites spell it that
#: way, so an anchored match would lose them. A comment that *documents* the pattern, in
#: backticks as this file does, is not a suppression — which is why a `#` sitting after a backtick
#: or a word character does not count.

_SUPPRESSION_KIND = re.compile(r"ignore\[([^\]]+)\]")
_UNREAD_DIRS = frozenset(
    {".git", ".venv", "node_modules", "harness-local", ".cache", "build", "dist", "__pycache__"}
)


class Suppression(NamedTuple):
    """One suppression comment: where it sits, which spelling and which kind it silences."""

    file: str
    kind: str
    line: int
    tool: str = "pyrefly"

    @property
    def house_pattern(self) -> bool:
        """True for the rig's own unresolvable import, which no one chose to hide."""
        return (
            self.tool == "pyrefly"
            and self.kind == HOUSE_PATTERN_KIND
            and self.file.split("/", 1)[0] in HOUSE_PATTERN_DIRS
        )

    @property
    def site(self) -> tuple[str, str, str]:
        """The registry key: file, spelling (`pyrefly` or `type`), bracketed kind."""
        return (self.file, self.tool, self.kind)


def suppressions(root: Path = ROOT) -> list[Suppression]:
    """Every suppression *comment* in the walked trees, classified by spelling and kind.

    `tokenize`, not a text search: this file's own docstring names the patterns, and a docstring is
    not a suppression. Only a `COMMENT` token disables a diagnostic. `# pyrefly: ignore` is read
    everywhere; `# type: ignore` only under `_TYPE_IGNORE_DIRS`, so the 380 legacy backend
    comments do not demand rows. Same index rule as `out_of_scope_type_ignores`: the paths come
    from `_complement_paths`, so an untracked ignored file is out of scope, a forced-added
    ignored file (`git add -f scripts/build/y.py`) is read wherever it sits, and a tracked path
    with no file on disk is skipped instead of raising `FileNotFoundError`. `root` is a
    parameter so the classification can be shown red and green on a two-line fixture instead of
    the whole tree.
    """
    paths, tracked = _complement_paths(root)
    rows: list[Suppression] = []
    for relative in paths:
        parts = relative.split("/")
        if any(part in _UNREAD_DIRS for part in parts[1:]) and (
            tracked is None or relative not in tracked
        ):
            continue
        path = root / relative
        if not path.exists():
            continue
        reads_type = parts[0] in _TYPE_IGNORE_DIRS
        text = path.read_text(encoding="utf-8", errors="replace")
        if "pyrefly:" not in text and not (reads_type and "type:" in text):
            continue
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type != tokenize.COMMENT:
                continue
            kind = _SUPPRESSION_KIND.search(token.string)
            spelled = kind.group(1) if kind else "(bare)"
            if _SUPPRESSION.search(token.string):
                rows.append(Suppression(relative, spelled, token.start[0], "pyrefly"))
            if reads_type and _TYPE_IGNORE.search(token.string):
                rows.append(Suppression(relative, spelled, token.start[0], "type"))
    return rows


def _complement_paths(root: Path) -> tuple[list[str], set[str] | None]:
    """Relative `.py`/`.pyi` paths to read, and the tracked subset when git answered.

    `git ls-files --cached --others --exclude-standard` is tracked files plus untracked ones the
    repository does not ignore. That is the rule for top-level trees named in `_UNREAD_DIRS`:
    `build/`, `dist/`, `.venv/`, `node_modules/`, `__pycache__/`, `.cache/` and `harness-local/`
    (1 374 scratch files on this tree) are gitignored, so they cannot enter a commit and are out
    of scope by the repository's own ignore file rather than a hard-coded list. A path git
    *tracks* escapes that rule wherever it sits: `git add -f backend/build/x.py` puts a file in
    a commit although `build/` is ignored, so `-t` tags each entry (`?` for an untracked
    other, an upper-case letter for a path in the index) and the tracked set is returned beside
    the list. Outside git (the test fixtures) the filesystem is walked and the set is `None`.
    """
    top = proc.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], timeout=30)
    if top.code == 0 and Path(top.stdout.strip()).resolve() == root.resolve():
        listed = proc.run(
            [
                "git",
                "-C",
                str(root),
                "ls-files",
                "-z",
                "-t",
                "--cached",
                "--others",
                "--exclude-standard",
            ],
            timeout=60,
            text=False,
        )
        if listed.code != 0:
            raise RuntimeError(f"git ls-files failed: {listed.stderr.decode(errors='replace')}")
        parsed = [
            (raw[:1] != b"?", os.fsdecode(raw)[2:]) for raw in listed.stdout.split(b"\0") if raw
        ]
        tracked = {name for tracked_entry, name in parsed if tracked_entry}
        return [name for _tracked, name in parsed if name.endswith((".py", ".pyi"))], tracked
    return [
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.suffix in {".py", ".pyi"}
    ], None


def out_of_scope_type_ignores(root: Path = ROOT) -> dict[str, int]:
    """How many `# type: ignore` comments each top-level tree outside `_TYPE_IGNORE_DIRS` holds.

    Same tokenize walk and same regex as `suppressions`, over the complement of
    `_TYPE_IGNORE_DIRS` rather than a hand-written list: every non-hidden top-level directory
    holding a `.py`/`.pyi` gets a key (0 when it carries none), and a loose root file gets the
    key `.`, so a new tree like `tools/` or a root `probe.py` reds the parity test instead of
    staying invisible. A nested `_UNREAD_DIRS` part skips only a path git does not track: a
    forced-added ignored file (`git add -f backend/build/x.py`) is in a commit and is read. A
    top-level tree named there is read unless the VCS ignores it (`_complement_paths`). Hidden
    top-level trees are skipped, and a tracked path with no file on disk (deleted, not yet
    `git rm`'d) is skipped instead of raising `FileNotFoundError` from `read_text`.
    """
    paths, tracked = _complement_paths(root)
    counts: dict[str, int] = {}
    for relative in paths:
        parts = relative.split("/")
        tree = "." if len(parts) == 1 else parts[0]
        if tree != "." and (tree.startswith(".") or tree in _TYPE_IGNORE_DIRS):
            continue
        if any(part in _UNREAD_DIRS for part in parts[1:]) and (
            tracked is None or relative not in tracked
        ):
            continue
        target = root / relative
        if not target.exists():
            continue
        counts.setdefault(tree, 0)
        text = target.read_text(encoding="utf-8", errors="replace")
        if "type:" not in text:
            continue
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT and _TYPE_IGNORE.search(token.string):
                counts[tree] += 1
    return counts


def suppression_registry() -> dict[tuple[str, str, str], tuple[int, str]]:
    """`(file, tool, kind)` → `(count, reason)` from the sibling TOML: the reasons, read as written.

    `tool` is `pyrefly` for a `# pyrefly: ignore[...]` row and `type` for a `# type: ignore[...]`
    one, so the two spellings in one file can never share a row. A reason under 60 characters is
    refused here rather than left to a reviewer: the row exists so the next reader learns *why*
    this one cannot be fixed, and `"legacy"` is not a reason.
    """
    data = tomllib.loads(SUPPRESSION_REGISTRY.read_text(encoding="utf-8"))
    rows: dict[tuple[str, str, str], tuple[int, str]] = {}
    for row in data.get("suppression", []):
        tool = row.get("tool", "pyrefly")
        assert tool in {"pyrefly", "type"}, f"unknown suppression tool {tool!r} in the registry"
        site = (row["file"], tool, row["kind"])
        reason = row["reason"]
        assert len(reason) >= 60, (
            f"pyrefly_suppressions.toml states no reason for #{tool}: ignore[{site[2]}] in "
            f"{site[0]} ({reason!r}): say what makes the finding unreachable at run time, in one "
            "sentence"
        )
        rows[site] = (row["count"], reason)
    return rows


def suppression_refusals(
    rows: list[Suppression], registry: dict[tuple[str, str, str], tuple[int, str]]
) -> list[str]:
    """Every way the suppressions and the stated reasons disagree — empty means they agree.

    Pure, so the two directions can be shown on a fixture: one unseen `ignore[bad-argument-type]`
    in a new file, and one house-pattern import ignore that no one should have to review.
    """
    watched: Counter[tuple[str, str, str]] = Counter()
    for row in rows:
        if not row.house_pattern:
            watched[row.site] += 1
    refusals: list[str] = []
    for site, count in sorted(watched.items()):
        spelled = f"`# {site[1]}: ignore[{site[2]}]`"
        stated = registry.get(site)
        if stated is None:
            refusals.append(
                f"{count} {spelled} in {site[0]}, with no row in "
                "scripts/tests/pyrefly_suppressions.toml: this silences a finding at the site "
                "instead of fixing or naming it. Fix it, or add a row saying why it cannot be "
                "fixed — a reviewer reads that row, which is the point."
            )
        elif stated[0] != count:
            refusals.append(
                f"{site[0]} holds {count} {spelled}, and "
                f"pyrefly_suppressions.toml states {stated[0]}: the table is an exact count, not "
                "headroom — delete rows you fixed, and justify the ones you added."
            )
    for site in sorted(registry.keys() - watched.keys()):
        refusals.append(
            f"pyrefly_suppressions.toml states a reason for #{site[1]}: ignore[{site[2]}] in "
            f"{site[0]}, and no such suppression is left: delete the row, so the table cannot "
            "hold a reason for a finding that is gone."
        )
    return refusals
