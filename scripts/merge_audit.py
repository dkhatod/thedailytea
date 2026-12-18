"""merge-audit — did a merge resolution drop an incoming lane's hunk? (SELF-IMPROVE rot #13)

Rot #13: at land-77 the merge resolution took a conflicted file from one side, and the incoming
lane's *non-conflicting* hunk went with it — `test_receipt_lane.py`'s 30 s holder reverted to
6 s (exposed only by a load-flaky CI run), and `backend-reds-at-land77-1` found the shape twice
more in product code. A conflict resolution is a *second author* of the merged tree and nothing
compared what the branch wrote to what landed. AGENTS.md: a defect seen twice is a missing
foundation, so the foundation is this audit and ADR 0198.

What it does. For every merge commit M in `base..tip` (first-parent, oldest first) with parents
P1 (mainline) and P2 (the incoming lane), it reads `diff(P1, M)` and `diff(P2, M)` — the lines
and files M lacks that *either* parent had — and asks them of every lane's hunks already landed,
and of the lane landing now: a hunk is DROPPED at M when one of its added lines is such a line,
when a line it removed is back in M, when a file it added is gone from M, or when a file it
deleted is still there. Both sides are read because rot #13's own evidence is a *landed* lane's
line: ci-green-after-land76-1 widened a holder to 30 s, and the last land-77 merge resolved the
conflict to the incoming lane's 6 s copy. A loss is attributed to the first merge that caused it,
so a line stays a single finding and never multiplies over later merges.

Why the merge commit and not the tip: a hunk that a *later ordinary commit* rewrote (the lander's
own reconcile commit, a lane's follow-up) was changed by a named author's edit, not lost in a
silent resolution. The audit attributes a loss to the merge that caused it and stays quiet about
the rest. `--lane <ref>` names a lane whose landing left no merge commit (a squash); its merged
tree is then the tip, so a later commit's rewrite of that lane does show — the operator asked for
that lane by name.

**Derived and pin files are exempt** (`DERIVED` below): a merge reconciliation rewrites a state
page, a census, a report, a size budget, a worklog or a generated doc by design, and calling that
a lost hunk would train the lander to ignore this gate. They are counted and printed separately.

**A deliberate conflict choice is recorded, not silently green.** `harness/merge_audit.json`
names `(branch, path, hunk)` and a `why`; an entry without a `why` refuses the whole audit
(exit 2, NOT MEASURED) rather than blessing a drop. An entry that matches nothing is reported and
not a red — a stale reason is worth seeing, not worth stopping the landing for.

**It is a precheck stage, never the receipt.** `land_precheck.stage_merge_audit` runs this as
the first stage of `land-check --precheck`, so a lander meets a dropped hunk in about two
seconds instead of after the 430 s suite. Measured on land-77 (20 lanes, 3b048f13b..8b4a44baa):
1.9 s, 545 hunks, and the `test_receipt_lane.py` hunk named.

```
uv run python scripts/merge_audit.py --base <pre-merge sha> [--tip HEAD] [--lane <ref> …]
make land-check BASE=<pre-merge sha> ARGS=--precheck
```

Exit: 0 every incoming hunk is present or has a recorded why · 1 at least one dropped hunk ·
2 NOT MEASURED (base or tip not a commit, an unreadable override file, or an override without a
why). What this cannot see: a hunk *present but semantically undone* by another hunk (it is
line-based), a lane commit squashed without a merge and never named by `--lane`, a hunk a later
ordinary commit superseded, a file whose path git quotes (matched raw), a binary diff (no hunks),
and whether an override's `why` is a good reason — a review reads that.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

Runner = Callable[..., Ran]
NOT_MEASURED = 2
GIT_TIMEOUT = 120.0
#: Where a lander records a deliberate conflict resolution. Committed with the resolution, so
#: the reason and the choice it explains live in the same history.
OVERRIDES = Path("harness/merge_audit.json")
#: What `scripts/rederive.py` and its writers rewrite, plus the state page, the context map and
#: the worklogs (rot #13's exemption list). `fnmatch`'s `*` crosses `/`, so
#: `evidence/worklogs/*` is the whole subtree. `scripts/view.py` and
#: `docs/projection-layer-design.md` are projection quotes rewritten from the census.
DERIVED: tuple[str, ...] = (
    "STATE.md",
    "docs/adr/README.md",
    "evidence/suite_green.json",
    "frontend/src/lib/api/generated/*",
    "openapi.json",
    "docs/concepts.md",
    "docs/projection-layer-design.md",
    "evidence/context-map.json",
    "evidence/projection/census.json",
    "evidence/worklogs/*",
    "harness/report/*",
    "scripts/concepts.json",
    "scripts/reachable_pins.json",
    "scripts/scripts_inventory.json",
    "scripts/size_budgets.json",
    "scripts/tip_stamps.json",
    "scripts/view.py",
    "scripts/tests/test_check_sizes_write_tree.py",
)
#: One derived *line* inside a file that is not itself derived: `EXPECTED` is the script
#: population pin `scripts/rederive.py` rewrites, so a merge that reconciles it to 200 instead of
#: 199 lost no work, while the rest of that test file is a real change.
DERIVED_LINES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("scripts/tests/test_script_cli_imports.py", re.compile(r"^EXPECTED = \d+$")),
)
HUNK_HEAD = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
#: The most findings one precheck line names before it counts the rest.
LINE_FINDINGS = 4


class Refusal(Exception):
    """The audit could not measure this tree (exit 2, NOT MEASURED)."""


@dataclass(frozen=True)
class Lane:
    """One incoming branch: its label, its tip, and the merge-base it is diffed against."""

    label: str
    incoming: str
    base: str


@dataclass(frozen=True)
class Merge:
    """One merge commit, or (for `--lane`) the merged tree a named lane landed in."""

    sha: str
    mainline: str | None
    lane: Lane


@dataclass(frozen=True)
class Hunk:
    """One `-U0` hunk: 1-based index within its file, its added and removed lines."""

    index: int
    added: tuple[str, ...]
    removed: tuple[str, ...]


@dataclass(frozen=True)
class FileDiff:
    path: str
    status: str  # "added" | "deleted" | "modified"
    hunks: tuple[Hunk, ...]


@dataclass(frozen=True)
class Finding:
    """A hunk a merge did not carry: `dropped` is the lost line, `why` an override's reason."""

    branch: str
    path: str
    hunk: int
    dropped: str
    why: str = ""
    merge: str = ""


@dataclass(frozen=True)
class Report:
    base: str
    tip: str
    lanes: tuple[Lane, ...]
    findings: tuple[Finding, ...]
    overridden: tuple[Finding, ...]
    derived: tuple[Finding, ...]
    hunks: int
    stale: tuple[str, ...]


def _git(run: Runner, root: Path, *argv: str) -> Ran:
    return run(("git", *argv), cwd=root, timeout=GIT_TIMEOUT)


def _commit(run: Runner, root: Path, rev: str, what: str) -> str:
    ran = _git(run, root, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    if ran.code != 0:
        raise Refusal(f"{what} {rev!r} is not a commit in this repository")
    return str(ran.stdout).strip()


def _label_map(run: Runner, root: Path) -> dict[str, str]:
    """sha -> the branch that names it, preferring a `lane/` ref over any other."""
    names: dict[str, str] = {}
    for refs in ("refs/heads", "refs/remotes"):
        ran = _git(run, root, "for-each-ref", "--format=%(objectname) %(refname:short)", refs)
        if ran.code != 0:
            continue
        for line in str(ran.stdout).splitlines():
            sha, _, ref = line.partition(" ")
            ref = ref.removeprefix("origin/")
            if not sha or not ref or ref.endswith("/HEAD"):
                continue
            old = names.get(sha)
            if old is None or (ref.startswith("lane/") and not old.startswith("lane/")):
                names[sha] = ref
    return names


def _merges(
    run: Runner, root: Path, base: str, tip: str, lanes: Sequence[str]
) -> tuple[Merge, ...]:
    """The landings in `base..tip`: first-parent merges oldest first, or the named `--lane`s."""
    if lanes:
        got = []
        for ref in lanes:
            incoming = _commit(run, root, ref, "lane")
            mb = _git(run, root, "merge-base", base, incoming)
            if mb.code != 0:
                raise Refusal(f"lane {ref!r} shares no merge-base with {base[:9]}")
            label = ref.removeprefix("refs/heads/")
            got.append(Merge(tip, None, Lane(label, incoming, str(mb.stdout).strip())))
        return tuple(got)
    log = _git(
        run,
        root,
        "log",
        "--merges",
        "--first-parent",
        "--reverse",
        "--format=%H %P",
        f"{base}..{tip}",
    )
    if log.code != 0:
        raise Refusal(f"git log over {base[:9]}..{tip[:9]} failed: {str(log.stderr).strip()[:160]}")
    names = _label_map(run, root)
    found = []
    for line in str(log.stdout).splitlines():
        sha, _, rest = line.partition(" ")
        parents = rest.split()
        if len(parents) < 2:
            continue
        incoming = parents[1]
        mb = _git(run, root, "merge-base", parents[0], incoming)
        if mb.code != 0:
            continue
        label = names.get(incoming, incoming[:9])
        found.append(Merge(sha, parents[0], Lane(label, incoming, str(mb.stdout).strip())))
    return tuple(found)


def _parse_diff(text: str) -> list[FileDiff]:
    """Parse `git diff -U0` into files and hunks, counting body lines from the hunk header."""
    files: list[FileDiff] = []
    path = ""
    status = "modified"
    hunks: list[Hunk] = []
    added: list[str] = []
    removed: list[str] = []
    left = 0
    right = 0

    def close_hunk() -> None:
        nonlocal added, removed, left, right
        if added or removed:
            hunks.append(Hunk(len(hunks) + 1, tuple(added), tuple(removed)))
        added, removed, left, right = [], [], 0, 0

    def close_file() -> None:
        nonlocal path, status, hunks
        if path:
            close_hunk()
            files.append(FileDiff(path, status, tuple(hunks)))
        path, status, hunks = "", "modified", []

    for line in text.splitlines():
        if left or right:
            if line.startswith("-"):
                removed.append(line[1:])
                left -= 1
            elif line.startswith("+"):
                added.append(line[1:])
                right -= 1
            continue
        if line.startswith("diff --git "):
            close_file()
        elif line.startswith("--- "):
            if line[4:] == "/dev/null":
                status = "added"
            elif line.startswith("--- a/"):
                path = line[6:]
        elif line.startswith("+++ "):
            if line[4:] == "/dev/null":
                status = "deleted"
            elif line.startswith("+++ b/"):
                path = line[6:]
        elif line.startswith("@@"):
            match = HUNK_HEAD.match(line)
            if match:
                close_hunk()
                left = int(match.group(2) if match.group(2) is not None else "1")
                right = int(match.group(4) if match.group(4) is not None else "1")
    close_file()
    return files


def _derived(path: str) -> bool:
    return any(fnmatch.fnmatch(path, pattern) for pattern in DERIVED)


def _derived_hunk(path: str, hunk: Hunk) -> bool:
    """A hunk every changed line of which is a derived-line pin (see `DERIVED_LINES`)."""
    patterns = [pattern for where, pattern in DERIVED_LINES if where == path]
    if not patterns:
        return False
    lines = [one for one in (*hunk.added, *hunk.removed) if one.strip()]
    return bool(lines) and all(any(pattern.match(one) for pattern in patterns) for one in lines)


Touch = tuple[set[str], set[str], dict[str, set[str]], dict[str, set[str]]]


def _union(one: Touch, two: Touch) -> Touch:
    """What the merge result lacks that *either* parent had: the union of their `b`-side diffs."""
    gone = one[0] | two[0]
    back = one[1] | two[1]
    removed = {path: set(lines) for path, lines in one[2].items()}
    added = {path: set(lines) for path, lines in one[3].items()}
    for path, lines in two[2].items():
        removed.setdefault(path, set()).update(lines)
    for path, lines in two[3].items():
        added.setdefault(path, set()).update(lines)
    return gone, back, removed, added


def _outward(
    landing: Merge, lane_files: Sequence[FileDiff], paths: Sequence[str], diff: Any
) -> Touch:
    """What the merge result lacks that either parent had, minus what the lane itself replaced.

    `diff(incoming, merge)` alone would miss rot #13's own evidence — a landed lane's 30 s holder
    dropped when the last merge resolved the conflict to the incoming lane's older 6 s copy — so
    `diff(mainline, merge)` is read too. A line the incoming lane *itself* rewrote in its own
    diff is not a merge loss: that edit is visible in the lane's history, not silent.
    """
    touch = _touch(diff(landing.lane.incoming, landing.sha, paths))
    if landing.mainline is None:
        return touch
    main = _touch(diff(landing.mainline, landing.sha, paths))
    lane_gone, _back, lane_removed, _added = _touch(lane_files)
    gone, back, removed, added = _union(touch, main)
    gone = gone - lane_gone
    for path, lines in lane_removed.items():
        if path in removed:
            removed[path] = removed[path] - lines
    return gone, back, removed, added


def _touch(
    files: Sequence[FileDiff],
) -> tuple[set[str], set[str], dict[str, set[str]], dict[str, set[str]]]:
    """(files gone, files present, lines removed, lines added) in a diff's `b` tree."""
    gone = {fd.path for fd in files if fd.status == "deleted"}
    back = {fd.path for fd in files if fd.status == "added"}
    removed: dict[str, set[str]] = {}
    added: dict[str, set[str]] = {}
    for fd in files:
        for hunk in fd.hunks:
            removed.setdefault(fd.path, set()).update(hunk.removed)
            added.setdefault(fd.path, set()).update(hunk.added)
    return gone, back, removed, added


def _lost_line(
    path: str,
    status: str,
    hunk: Hunk,
    gone: set[str],
    back: set[str],
    removed: set[str],
    added: set[str],
) -> str | None:
    """The line the merge lost from this hunk, or None when the hunk is reflected in the tree."""
    if status == "added":
        if path in gone:
            first = next((one.strip() for one in hunk.added if one.strip()), "")
            return f"+{first}" if first else "the lane's new file is absent from the merged tree"
        lost = next((one for one in hunk.added if one.strip() and one in removed), None)
        return f"+{lost.strip()}" if lost is not None else None
    if status == "deleted":
        return "the lane deleted this file; the merged tree still has it" if path in back else None
    if path in gone:
        return "the file the lane edited is absent from the merged tree"
    lost = next((one for one in hunk.added if one.strip() and one in removed), None)
    if lost is not None:
        return f"+{lost.strip()}"
    restored = next((one for one in hunk.removed if one.strip() and one in added), None)
    if restored is not None:
        return f"-{restored.strip()}"
    return None


def _lost_at_merge(
    merge: Merge,
    lanes: Sequence[tuple[Lane, Sequence[FileDiff]]],
    touch: Touch,
    flagged: set[tuple[str, str, int]],
) -> list[Finding]:
    """What this merge's tree lacks that a lane merged up to it had — the dropped hunks.

    `touch` is `_outward`: the lines and files the merge result lacks from either side. A hunk
    of any lane already landed (or landing) is lost when a line it added is one of those, a line
    it removed is back, a file it added is gone, or a file it deleted is still there.
    """
    gone, back, removed, added = touch
    dropped: list[Finding] = []
    for lane, lane_files in lanes:
        for fd in lane_files:
            for hunk in fd.hunks:
                if _derived(fd.path) or _derived_hunk(fd.path, hunk):
                    continue
                if (lane.label, fd.path, hunk.index) in flagged:
                    continue  # already attributed to the merge that first lost it
                lost = _lost_line(
                    fd.path,
                    fd.status,
                    hunk,
                    gone,
                    back,
                    removed.get(fd.path, set()),
                    added.get(fd.path, set()),
                )
                if lost is not None:
                    flagged.add((lane.label, fd.path, hunk.index))
                    dropped.append(Finding(lane.label, fd.path, hunk.index, lost, "", merge.sha))
    return dropped


def _tally(lane: Lane, lane_files: Sequence[FileDiff]) -> tuple[list[Finding], int]:
    """(derived hunks ignored, non-derived hunks inspected) for one lane's own diff."""
    ignored: list[Finding] = []
    counted = 0
    for fd in lane_files:
        for hunk in fd.hunks:
            if _derived(fd.path) or _derived_hunk(fd.path, hunk):
                ignored.append(Finding(lane.label, fd.path, hunk.index, ""))
            else:
                counted += 1
    return ignored, counted


def _load_overrides(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as bad:
        raise Refusal(f"override file {path} is not readable JSON: {bad}") from bad
    rows = loaded.get("overrides", []) if isinstance(loaded, dict) else None
    if not isinstance(rows, list):
        raise Refusal(f'override file {path} must be {{"overrides": [ … ]}}')
    for at, row in enumerate(rows):
        if not isinstance(row, dict):
            raise Refusal(f"override #{at} in {path} is not an object")
        for field in ("branch", "path", "why"):
            value = row.get(field)
            if not isinstance(value, str) or not value.strip():
                raise Refusal(f"override #{at} in {path} has no {field!r} — a reason is required")
        hunk = row.get("hunk")
        if hunk is not None and (not isinstance(hunk, int) or isinstance(hunk, bool) or hunk < 1):
            raise Refusal(f"override #{at} in {path} has a hunk that is not a 1-based number")
    return rows


def _matches(row: dict[str, object], lane: Lane, finding: Finding) -> bool:
    branch = str(row.get("branch", ""))
    if branch != lane.label and not (len(branch) >= 7 and lane.incoming.startswith(branch)):
        return False
    if row.get("path") != finding.path:
        return False
    named = row.get("hunk")
    return named is None or named == finding.hunk


def report(
    base: str,
    *,
    tip: str = "HEAD",
    root: Path = ROOT,
    run: Runner = proc.run,
    lanes: Sequence[str] = (),
    overrides: Path | None = None,
) -> Report:
    """Audit every landing in `base..tip` for hunks its merge resolution dropped."""
    resolved_base = _commit(run, root, base, "base")
    resolved_tip = _commit(run, root, tip, "tip")
    rows = _load_overrides(overrides if overrides is not None else root / OVERRIDES)
    landings = _merges(run, root, resolved_base, resolved_tip, lanes)
    cache: dict[tuple[str, str, tuple[str, ...]], list[FileDiff]] = {}

    def diff(before: str, after: str, paths: Sequence[str] = ()) -> list[FileDiff]:
        """`git diff -U0 before after`, optionally only on `paths` (what the lanes touched)."""
        key = (before, after, tuple(paths))
        if key not in cache:
            ran = _git(
                run,
                root,
                "-c",
                "core.quotepath=false",
                "diff",
                "-U0",
                "--no-color",
                "--no-ext-diff",
                "--no-renames",
                before,
                after,
                *(["--", *paths] if paths else []),
            )
            if ran.code != 0:
                raise Refusal(
                    f"git diff {before[:9]}..{after[:9]} failed: {str(ran.stderr).strip()[:160]}"
                )
            cache[key] = _parse_diff(str(ran.stdout))
        return cache[key]

    found: list[Finding] = []
    on_disk: list[Finding] = []
    inspected = 0
    flagged: set[tuple[str, str, int]] = set()
    earlier: list[tuple[Lane, list[FileDiff]]] = []
    every = [(one, diff(one.lane.base, one.lane.incoming)) for one in landings]
    # Only the paths a lane touched can hold a lane hunk, and `diff(P2, M)` over the whole tree
    # is 4.3 MB of mainline work on a lane that forked long ago: read the touched paths alone.
    paths = sorted({fd.path for _landing, files in every for fd in files if not _derived(fd.path)})
    for landing, lane_files in every:
        touch = _outward(landing, lane_files, paths, diff) if paths else (set(), set(), {}, {})
        found.extend(
            _lost_at_merge(landing, [*earlier, (landing.lane, lane_files)], touch, flagged)
        )
        ignored, counted = _tally(landing.lane, lane_files)
        on_disk.extend(ignored)
        inspected += counted
        earlier.append((landing.lane, lane_files))
    by_label = {landing.lane.label: landing.lane for landing in landings}
    open_findings: list[Finding] = []
    overridden: list[Finding] = []
    for one in found:
        hit = next((row for row in rows if _matches(row, by_label[one.branch], one)), None)
        if hit is None:
            open_findings.append(one)
        else:
            overridden.append(
                Finding(one.branch, one.path, one.hunk, one.dropped, str(hit["why"]), one.merge)
            )
    stale = tuple(
        f"{row.get('branch')} {row.get('path')}"
        for row in rows
        if not any(_matches(row, by_label[one.branch], one) for one in found)
    )
    return Report(
        resolved_base,
        resolved_tip,
        tuple(landing.lane for landing in landings),
        tuple(open_findings),
        tuple(overridden),
        tuple(on_disk),
        inspected,
        stale,
    )


def lines(got: Report) -> list[str]:
    """Every line the audit prints, in the order a lander reads them."""
    said = [
        f"merge-audit: {len(got.lanes)} lane(s) over {got.base[:9]}..{got.tip[:9]} — "
        f"{got.hunks} hunk(s) inspected in non-derived files"
    ]
    for one in got.findings:
        where = f" (merge {one.merge[:9]})" if one.merge else ""
        said.append(
            f"merge-audit: DROPPED {one.branch} {one.path} hunk {one.hunk} — {one.dropped}{where}"
        )
    for one in got.overridden:
        said.append(
            f"merge-audit: OK      {one.branch} {one.path} hunk {one.hunk} — override: {one.why}"
        )
    if got.derived:
        said.append(
            f"merge-audit: {len(got.derived)} derived hunk(s) ignored "
            "(STATE.md, census, report/*, size budgets, worklogs …)"
        )
    if got.stale:
        said.append(f"merge-audit: {len(got.stale)} override(s) matched nothing: {got.stale}")
    if got.findings:
        said.append(
            f"merge-audit: {len(got.findings)} dropped hunk(s) across {len(got.lanes)} lane(s) — "
            "a resolution, not the lane, lost them: restore the hunk or record a why in "
            f"{OVERRIDES}"
        )
    else:
        said.append(
            f"merge-audit: 0 dropped hunk(s) across {len(got.lanes)} lane(s) — every incoming "
            "hunk is in the merged tree or has a recorded why"
        )
    return said


def stage(base: str, root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """The precheck's one-line stage: (exit, detail) for `land_precheck`."""
    try:
        got = report(base, tip="HEAD", root=root, run=run)
    except Refusal as bad:
        return 1, f"merge audit could not run: {bad}"
    if not got.findings:
        return 0, (
            f"{len(got.lanes)} lane(s), {got.hunks} hunk(s) inspected, 0 dropped "
            f"({len(got.overridden)} override(s), {len(got.derived)} derived ignored)"
        )
    named = "; ".join(
        f"{one.branch} {one.path} hunk {one.hunk}" for one in got.findings[:LINE_FINDINGS]
    )
    more = (
        f" (+{len(got.findings) - LINE_FINDINGS} more)" if len(got.findings) > LINE_FINDINGS else ""
    )
    return 1, (
        f"{len(got.findings)} dropped hunk(s) — {named}{more}; restore them or record a why in "
        f"{OVERRIDES}"
    )


def main(
    argv: Sequence[str] | None = None, root: Path | None = None, run: Runner = proc.run
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", metavar="SHA", help="the pre-merge sha the lanes forked from")
    parser.add_argument(
        "--tip", default="HEAD", metavar="REV", help="the merged tree (default HEAD)"
    )
    parser.add_argument(
        "--lane",
        action="append",
        default=[],
        metavar="REF",
        help="a lane ref to audit when the range has no merge commit naming it (repeatable)",
    )
    parser.add_argument(
        "--overrides", metavar="PATH", help=f"the reasoned overrides (default {OVERRIDES})"
    )
    parser.add_argument("--root", metavar="DIR", help="the repository to audit (default this one)")
    args = parser.parse_args(argv)
    where = Path(args.root) if args.root else root or ROOT
    try:
        got = report(
            args.base,
            tip=args.tip,
            root=where,
            run=run,
            lanes=tuple(args.lane),
            overrides=Path(args.overrides) if args.overrides else None,
        )
    except Refusal as bad:
        print(f"merge-audit: exit 2 — NOT MEASURED: {bad}")
        return NOT_MEASURED
    for one in lines(got):
        print(one)
    return 1 if got.findings else 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
