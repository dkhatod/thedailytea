"""Which tests a changed file can reach, from the lake's measured edge — never from a filename.

**The edge is content, not a name.** `test_coverage` says a run *executed* a source file while a
node ran, and `test_results.file` says which test file owns that node. Neither says the run saw
*this* content. That is `run_blobs`'s job (ADR-0192), with one correction this module has to make
or the edge is always empty:

    `run_blobs` records a path **only when the worktree differed from HEAD at run start**. So a
    covered file that was clean at run time has **no row at all**, and a dirty one has a row whose
    blob is by construction not HEAD's. `scripts/upkeep.py:lake_contact` calls a path `fresh` only
    when the row exists *and* its blob equals HEAD's — which those two facts make impossible, so
    every covered module there reads `unknown` or `stale`.

The honest reading is the complement: no row means the run measured the commit, so the content it
saw is `git ls-tree <that run's sha> -- <path>`. A row means it measured the worktree, so the
content it saw is the row's blob.

**A run can vouch for a changed file in exactly two ways, and both are blob comparisons.** It
measured *the bytes this change starts from* (the merge base's blob — the run predates the edit and
executed the version being edited) or it measured *the bytes the file has now* (the run already
executed this exact content). Anything else saw content that is in neither side of the diff and is
`stale`. Comparing only against the current bytes would make the edge permanently empty — every
file a lane edits differs from every run that predates the edit — which is the defect this whole
paragraph exists to keep out. Either way the answer to "can this run vouch for my file" is a
blob comparison against `git hash-object <the file as it is now>`, which is the only input that
moves when a lane edits a file.

**Three absences, three different words.** A file with no coverage row has `unknown (<file> — no
run executed it)`: it is not a file with no tests, it is a file nobody measured. A file whose runs
saw older content is `stale`, and its node is *not* selected — running it would prove something
about a version of the file that no longer exists. A run with no `git_snapshots` sha cannot say
what it measured, so it proves nothing and is named `unknown`. None of the three is a zero.

**The manifest fallback is not a second opinion.** When no changed file carries an edge, the
selector answers with the fast gate's own list — `verify_tally.test_files()` x
`verdict.tests_that_reach()` — which is the same selector `make verdict` counts coverage against.
It prints `from the manifest (N), not from the lake (0 covered)`, because a fallback that reads
like a measurement is the defect this whole page exists to name.

Usage: `uv run python scripts/quick_affected.py --base 1084f1eaa [--json]` (or `import` and call
`select`, which is what `scripts/quick.py` does).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = str(Path(__file__).resolve().parent)
for _extra in (SCRIPTS, str(ROOT / "harness"), str(ROOT)):
    if _extra not in sys.path:
        sys.path.insert(0, _extra)

from core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: A changed file's own tests, when the lake cannot answer: `test_x.py`'s stem is `x`.
TEST_SUFFIX = ".py"


@dataclass
class Read:
    """What the changed files resolve to, and every line that justifies it."""

    lines: list[str] = field(default_factory=list)
    nodeids: list[str] = field(default_factory=list)
    source: str = "lake"
    covered: int = 0
    unknown: list[str] = field(default_factory=list)


def _git(*args: str, root: Path = ROOT) -> tuple[int, str]:
    done = proc.run(["git", *args], cwd=root)
    return done.code, str(done.stdout)


def changed_files(root: Path, base: str, *, suffixes: tuple[str, ...] = (".py",)) -> list[str]:
    """The files this lane touched against `base`: committed on the branch, or not yet.

    The diff half is `verify_tally.changed_paths`, the one owner of "what changed" that
    `make verdict` counts coverage against. The second half is `git ls-files --others`, because
    `git diff` cannot see an untracked file and a lane's newest work is usually exactly that —
    `make verify-static-changed` unions the same two calls for the same reason. Fixing this by
    widening `changed_paths` instead would make every coverage number in `make verdict` count
    files the gate does not run.
    """
    import verify_tally  # pyrefly: ignore[missing-import] - scripts/ is on sys.path

    tracked = verify_tally.changed_paths(base, suffixes=suffixes, root=root)
    # `-- .py` is a file named `.py`, not a glob; the pathspec has to carry the star.
    code, out = _git(
        "ls-files", "--others", "--exclude-standard", "--", *(f"*{s}" for s in suffixes), root=root
    )
    untracked = [line for line in out.splitlines() if line.strip()] if code == 0 else []
    return sorted(dict.fromkeys([*tracked, *untracked]))


def merge_base(root: Path, base: str) -> str | None:
    """The tree this change is applied to: the sha both sides are diffed against."""
    code, out = _git("merge-base", "HEAD", base, root=root)
    return out.strip() or None if code == 0 else None


def current_blob(root: Path, path: str) -> str | None:
    """The blob of the file *as the working tree has it now*; None when it is gone."""
    if not (root / path).is_file():
        return None
    code, out = _git("hash-object", "--", path, root=root)
    return out.strip() or None if code == 0 else None


def blobs_at(root: Path, sha: str, paths: list[str]) -> dict[str, str]:
    """`path -> blob` for `paths` in `sha`'s tree, in one git call (and a miss for the rest)."""
    if not paths:
        return {}
    code, out = _git("ls-tree", "-r", sha, "--", *paths, root=root)
    if code != 0:
        return {}
    found: dict[str, str] = {}
    for line in out.splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and parts[1] == "blob":
            found[path] = parts[2]
    return found


def unmeasured(path: str) -> str:
    """The one sentence a file the lake never executed is allowed to get."""
    return f"affected: unknown ({path} — no run executed it)"


def test_file_present(root: Path, node: str) -> bool:
    """Whether the file a lake node names is still in the tree.

    A deleted test keeps its rows: `scripts/tests/test_who.py` was deleted on the way to
    `land/final3`, and the lake still carries `test_coverage`/`test_results` rows for it, so the
    join hands the node to `pytest` and pytest answers `ERROR: file or directory not found`.
    That is a red on the *page* for a defect in the *lake*, and a lane reads it as its own. The
    node is dropped by name instead — the same rule as an unmeasured file, which is `unknown`
    and never a zero.
    """
    return (root / node.split("::", 1)[0]).exists()


def select(root: Path, *, base: str, changed: list[str] | None = None, cap: int = 40) -> Read:
    """The tests the lake says these changed files can reach, or a named absence for each."""
    read = Read()
    if changed is None:
        changed = changed_files(root, base)
    if not changed:
        read.lines.append("affected: skipped (nothing changed against the base)")
        return read

    try:
        sys.path.insert(0, str(root / "harness" / "bin"))
        from tdt_test_visibility import lake  # pyrefly: ignore[missing-import]
    except Exception as exc:  # no importable lake package: unknown, with the reason
        read.lines.append(
            f"affected: unknown (the lake module did not import: {type(exc).__name__})"
        )
        return _fallback(root, read, changed, covered=0)

    try:
        conn = lake.connect(read_only=True)
        rows = conn.execute(
            "SELECT c.run_id, c.nodeid, c.source_file, c.runner FROM test_coverage c"
        ).fetchall()
        blob_rows = conn.execute("SELECT run_id, path, blob FROM run_blobs").fetchall()
        shas = {
            str(r[0]): str(r[1])
            for r in conn.execute("SELECT run_id, sha FROM git_snapshots").fetchall()
        }
        owners = {
            (str(run), str(node)): str(file)
            for run, node, file in conn.execute(
                "SELECT run_id, nodeid, file FROM test_results"
            ).fetchall()
            if file
        }
    except Exception as exc:  # no duckdb, no lake file: unknown, with the reason
        read.lines.append(f"affected: unknown (the lake did not open: {type(exc).__name__})")
        return _fallback(root, read, changed, covered=0)

    recorded = {(str(run), str(path)): blob for run, path, blob in blob_rows}
    by_source: dict[str, list[tuple[str, str, str]]] = {}
    for run, node, source, runner in rows:
        by_source.setdefault(str(source), []).append((str(run), str(node), str(runner or "pytest")))

    want = [path for path in changed if path in by_source]
    ancestor_sha = merge_base(root, base) or "HEAD"
    ancestors = blobs_at(root, ancestor_sha, sorted(set(want)))
    # One `git ls-tree` per run sha, over the paths that run may speak about.
    per_sha: dict[str, list[str]] = {}
    for path in want:
        for run, _node, _runner in by_source[path]:
            sha = shas.get(run)
            if sha and (run, path) not in recorded:
                per_sha.setdefault(sha, []).append(path)
    at_sha = {sha: blobs_at(root, sha, sorted(set(paths))) for sha, paths in per_sha.items()}

    read.covered = len(want)
    for path in changed:
        hits = by_source.get(path)
        if not hits:
            read.unknown.append(path)
            read.lines.append(unmeasured(path))
            continue
        now = current_blob(root, path)
        if now is None:
            read.unknown.append(path)
            read.lines.append(f"affected: unknown ({path} — the file is gone from the tree)")
            continue
        start = ancestors.get(path)
        fresh: list[tuple[str, str, str]] = []
        stale: list[str] = []
        unprovable: list[str] = []
        factors: set[str] = set()
        for run, node, runner in hits:
            seen = recorded.get((run, path))
            if seen is None:
                sha = shas.get(run)
                seen = at_sha.get(sha or "", {}).get(path)
                if sha is None or seen is None:
                    unprovable.append(run)
                    continue
            if seen == now:
                fresh.append((run, node, runner))
                factors.add("this content")
            elif start is not None and seen == start:
                fresh.append((run, node, runner))
                factors.add("the bytes this change starts from")
            else:
                stale.append(run)
        if fresh:
            nodes = sorted({node for _run, node, _runner in fresh})
            named = {owners.get((run, node)) or "" for run, node, _r in fresh}
            files = sorted(one for one in named if one)
            read.lines.append(
                f"affected: {path} — {len(nodes)} node(s) from the lake, measured "
                f"{', '.join(sorted(factors))}"
                f" ({len(stale)} run(s) saw other content, skipped)"
                f"; owners: {', '.join(files[:3]) or 'unnamed'}"
            )
            for _run, node, runner in fresh:
                if runner == "vitest":
                    read.lines.append(
                        f"  {node}: vitest — not run by quick (the frontend gate owns it)"
                    )
                    continue
                read.nodeids.append(node)
            read.source = "lake"
        elif stale:
            read.unknown.append(path)
            read.lines.append(
                f"affected: stale ({path} — {len(stale)} run(s) covered an older blob of it; "
                "re-run the gate that owns it rather than these nodes)"
            )
        else:
            read.unknown.append(path)
            read.lines.append(
                f"affected: unknown ({path} — a run executed it, but no git snapshot says which "
                f"content it saw: {', '.join(sorted(set(unprovable))[:2])})"
            )
        if unprovable and fresh:
            read.lines.append(
                f"  {len(unprovable)} run(s) had no snapshot sha and were not used as evidence"
            )

    # Only an *absence* falls back. A `stale` file is an answer: the lake knows of a run and the
    # content does not match, so the manifest's seven other tests are not evidence about it and
    # running them would make the fallback read like a measurement of the thing it skipped.
    if not read.nodeids and read.covered == 0:
        read = _fallback(root, read, changed, covered=read.covered)
    # One filter for **both** sources, and after the fallback so it covers the manifest too.
    read = _drop_gone(root, read)
    read.nodeids = sorted(read.nodeids)
    if len(read.nodeids) > cap:
        read.lines.append(
            f"affected: capped ({cap} of {len(read.nodeids)} node(s); "
            "`make test-visible` runs the rest)"
        )
        read.nodeids = read.nodeids[:cap]
    return read


def _drop_gone(root: Path, read: Read) -> Read:
    """Drop, by name, any selected node whose test file the tree no longer has.

    Both sources can name one: the lake keeps `test_coverage`/`test_results` rows for a deleted
    test (`scripts/tests/test_who.py` was deleted on the way to `land/final3`), and the manifest
    is `verify_tally`'s reading of test files, which can lag the tree the same way. Handing the
    path to `pytest` turns a defect in the *data* into a red a lane must attribute -- measured at
    the merged head `9304307f9`: `affected - ERROR: file or directory not found: …test_who.py`.
    """
    kept: list[str] = []
    gone: list[str] = []
    for node in dict.fromkeys(read.nodeids):
        (kept if test_file_present(root, node) else gone).append(node)
    read.nodeids = kept
    if gone:
        names = sorted({node.split("::", 1)[0] for node in gone})
        read.lines.append(
            f"affected: dropped {len(gone)} node(s) whose test file is gone from the tree "
            f"({', '.join(names[:3])}{', …' if len(names) > 3 else ''}) — the lake and the "
            "manifest both keep rows for a deleted file; re-running the suite that owned them "
            "retires them, and until then pytest is not handed the path"
        )
    return read


def _fallback(root: Path, read: Read, changed: list[str], *, covered: int) -> Read:
    """No edge anywhere: the fast gate's own manifest, labelled as the fallback it is."""
    import verdict  # pyrefly: ignore[missing-import] - scripts/ is on sys.path now
    import verify_tally  # pyrefly: ignore[missing-import]

    files = verify_tally.test_files(root=root)
    reached = verdict.tests_that_reach(changed, files)
    read.source = "manifest"
    read.lines.append(
        f"affected: from the manifest ({len(reached)} of {len(files)}), "
        f"not from the lake ({covered} covered) — no changed file carries a coverage edge"
    )
    if reached:
        read.nodeids = list(reached)
    return read


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="1084f1eaa")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    read = select(ROOT, base=args.base)
    if args.json:
        print(
            json.dumps(
                {"source": read.source, "lines": read.lines, "nodeids": read.nodeids}, indent=2
            )
        )
    else:
        print("\n".join(read.lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
