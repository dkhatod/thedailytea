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

**The order is the answer, not a detail.** `affected` means *likeliest to fail*, so the sample
`select` hands to pytest is ordered by (a) the node's own most recent failure, (b) the most recent
failure of the file that owns it, (c) alphabetical — each read from `runs.started_at`, the lake's
only clock — and the rule it used comes back on `Read.rule` so the page can print
`ordered: recent-red`. A test that failed yesterday is likelier to catch this regression than one
nobody has seen move, and the alphabetical order this replaced spent the cap on `test_a…`.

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

Usage: `uv run python scripts/quick_affected.py --base <sha> [--json]` (or `import` and call
`select`, which is what `scripts/quick.py` does). With no `--base`, the default is
`base_refusal.start_sha()` (the upstream merge-base); a branch with no upstream refuses exit 2
(`NOT MEASURED`, `pass BASE=<sha>`), never a stale `origin/main` fallback.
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
    #: The selection **before** the cap: the denominator of `partial 40/345`.
    total: int = 0
    #: How `nodeids` is ordered, in one word a row can carry: `recent-red` or `alphabetical`.
    rule: str = ""
    #: Seconds each sample node last took, from the lake's own `total_ms`. Absent is absent.
    seconds: dict[str, float] = field(default_factory=dict)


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
    #: The lake's failure history, empty until it answers: an absent history is what makes the
    #: order `alphabetical` and not `recent-red`, so these are never a partial answer.
    node_red: dict[str, str] = {}
    file_red: dict[str, str] = {}
    if changed is None:
        changed = changed_files(root, base)
    if not changed:
        read.lines.append("affected: skipped (nothing changed against the base)")
        return read

    try:
        sys.path.insert(0, str(root / "harness" / "bin"))
        from tools.test_visibility import lake  # pyrefly: ignore[missing-import]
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
    try:
        node_red, file_red = red_history(conn)
    except Exception:  # a lake older than `runs.started_at`: no history, so no recent-red claim
        node_red, file_red = {}, {}
    # Which file owns a node, from **every** row and not only the reds: a node that never failed
    # still inherits its file's latest red, and that is the second key of the order.
    node_file: dict[str, str] = {}
    for (_run, node), file in owners.items():
        node_file.setdefault(node, file)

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
    # The selection the stage is answerable for, before any cut. Its own line says how much of it
    # ran; this field is the denominator, and the cap line below must not repeat the numbers.
    read.total = len(read.nodeids)
    read.nodeids, read.rule = order_by_likelihood(
        read.nodeids, node_red=node_red, file_red=file_red, node_file=node_file
    )
    if len(read.nodeids) > cap:
        read.lines.append(
            f"affected: `make test-visible` runs the rest of the {read.total} node(s) — "
            f"the cap is {cap} and the sample it took is the head of the order"
        )
        read.nodeids = read.nodeids[:cap]
    try:
        read.seconds = sample_cost(conn, read.nodeids)
    except Exception:  # a lake with no `total_ms` column: no cost is an absence, never a zero
        read.seconds = {}
    return read


def order_by_likelihood(
    nodes: list[str],
    *,
    node_red: dict[str, str],
    file_red: dict[str, str],
    node_file: dict[str, str],
) -> tuple[list[str], str]:
    """Order a sample the way "affected" means it: most likely to fail first.

    (a) a node that failed most recently, (b) the last failure of the file that owns it, (c)
    alphabetical. Three stable sorts, weakest key first, so a weaker key is consulted only where
    every stronger one ties — and under `reverse=True` a node with **no** recorded failure sorts
    last (the empty string), which is the honest place for a test nobody has seen move. A test that
    failed yesterday is likelier to catch this regression than one that has never failed at all.

    The rule comes back with the order because a lane reading `partial 40/345` has to know what the
    40 are. `recent-red` only when a red key **discriminated** -- moved at least one node, so the
    order is no longer `sorted()`; `alphabetical` otherwise, including when a red key applied and
    tied across the whole sample (three nodes sharing one owning file's stamp is the reproducer)
    and when the lake holds no failure at all. Never the stronger word for the weaker sort.
    """
    ordered = sorted(nodes)  # (c) the tie-break, applied first so it survives the two sorts above
    ordered.sort(key=lambda one: file_red.get(node_file.get(one, one), "") or "", reverse=True)
    ordered.sort(key=lambda one: node_red.get(one, "") or "", reverse=True)
    # Discrimination, not presence: a key that ties everywhere decided nothing, and an order that
    # equals `sorted()` is alphabetical whatever stamps are in the lake.
    discriminated = ordered != sorted(nodes)
    return ordered, ("recent-red" if discriminated else "alphabetical")


def red_history(conn) -> tuple[dict[str, str], dict[str, str]]:
    """(a node's own last failure, its owning file's last failure), as ISO stamps.

    `runs.started_at` is the only clock the lake has, so "recent" is a lake fact and never a file
    mtime. A test that has never failed is **absent** from both maps: the ordering reads absence as
    "sort last", which is not the same as inventing a zero for it.
    """
    # The three words are `tools.test_visibility.selector`'s `_FAIL_OUTCOMES`, written out here
    # rather than interpolated: a private name in another package moves, and a built `IN (...)` is
    # the one shape a lint is right to refuse.
    rows = conn.execute(
        "SELECT t.nodeid, t.file, max(r.started_at) FROM test_results t"
        " JOIN runs r ON r.run_id = t.run_id"
        " WHERE lower(coalesce(t.outcome, '')) IN ('failed', 'fail', 'error')"
        " GROUP BY t.nodeid, t.file"
    ).fetchall()
    node_red: dict[str, str] = {}
    file_red: dict[str, str] = {}
    for node, file, when in rows:
        stamp = str(when or "")
        if node and stamp > node_red.get(str(node), ""):
            node_red[str(node)] = stamp
        if file and stamp > file_red.get(str(file), ""):
            file_red[str(file)] = stamp
    return node_red, file_red


def sample_cost(conn, nodes: list[str]) -> dict[str, float]:
    """Seconds each sample node last took, from the lake's own per-test `total_ms`.

    Keyed by the sample's own names, because the two sources name different things: a lake node is
    a nodeid, and the manifest fallback's node is a whole *file*, whose only measured cost is the
    sum of the tests the lake last saw inside it. A node with no row is **absent** and never zero —
    a zero here is the most expensive guess in this file, because it reads as "free" and spends
    the stage's budget on the assumption.
    """
    if not nodes:
        return {}
    rows = conn.execute(
        "SELECT t.nodeid, t.file, t.total_ms, r.started_at FROM test_results t"
        " JOIN runs r ON r.run_id = t.run_id"
        " WHERE t.total_ms IS NOT NULL AND t.total_ms > 0"
    ).fetchall()
    last: dict[str, tuple[str, float]] = {}
    owning: dict[str, str] = {}
    for node, file, ms, started in rows:
        if not node or ms is None:
            continue
        stamp = str(started or "")
        if file:
            owning.setdefault(str(node), str(file))
        if str(node) not in last or stamp > last[str(node)][0]:
            last[str(node)] = (stamp, float(ms))
    per_file: dict[str, float] = {}
    for node, (_stamp, ms) in last.items():
        file = owning.get(node)
        if file:
            per_file[file] = per_file.get(file, 0.0) + ms / 1000.0
    cost: dict[str, float] = {}
    for node in nodes:
        if node in last:
            cost[node] = last[node][1] / 1000.0
        elif node in per_file:
            cost[node] = per_file[node]
    return cost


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
    parser.add_argument(
        "--base",
        default=None,
        help="the sha the lane started from; default: base_refusal.start_sha() (the upstream "
        "merge-base); refuses exit 2 when git cannot name one",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.base:
        base = args.base
    else:
        import base_refusal  # pyrefly: ignore[missing-import] - a sibling script

        base = base_refusal.start_sha()
        if not base:
            print(
                f"quick-affected: exit 2 — NOT MEASURED: {base_refusal.no_start()}", file=sys.stderr
            )
            return 2
    read = select(ROOT, base=base)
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
