"""The cheap pre-push wall signal: name a stale stamp, the moved input and the file to commit.

Split out of `scripts/tip_stamps.py` for the 700-line ceiling; it only reads the certificate and
the tree, and `tip_stamps` re-exports `signal` so callers keep one entry point.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def reachable(sha: str, root: Path = ROOT) -> bool:
    """Whether `sha` is a commit reachable from `HEAD` -- an ancestor, not a dangling object."""
    return (
        bool(sha)
        and proc.run(["git", "merge-base", "--is-ancestor", sha, "HEAD"], cwd=root, timeout=60).code
        == 0
    )


def signal(root: Path | None = None) -> int:
    """The cheap pre-push signal: name a stale wall stamp, the moved input and the file to commit.

    Wired first in `make verify-changed`, so a lane meets it before a push instead of in
    `land-check`/CI after one -- and *not* in `verify-static-changed`, whose own gates the sabotage
    wall runs (`make verify-static-changed BASE=HEAD`): a HEAD-stale red there fails their baseline
    before the mutation, and `walls-refresh` could never re-read the wall that breaks.

    It reads the certificate **at `HEAD`**, not the working-tree copy: `rederive.py` refreshes
    `scripts/tip_stamps.json` in the checkout, and a lane that pushes without adding it leaves
    `HEAD`'s certificate stale -- passing `make tip-audit` here and failing `test_tip_audit` and
    the land-check pins on the pushed tip. When the worktree copy is already current, the red says
    to commit it instead of re-reading the wall again. A working-tree edit is not the pushed tip and
    does not red: HEAD is what a push carries, and the sabotage wall mutates a wall input in the
    worktree before running its gate. It never writes: signing is `refresh`'s job, and only a
    wall's own read signs one.

    A shallow checkout (`git rev-parse --is-shallow-repository`) keeps `HEAD`'s tree but not
    every stamped ancestor commit: when the recorded inputs match `HEAD`'s tree and only the
    stamp's `sha` is unresolvable, it is *unverifiable*, not stale. The signal refuses
    `NOT MEASURED` (exit 2) naming those walls and the deepen remedy (`git fetch --unshallow`,
    CI `fetch-depth: 0`) rather than call a true stamp stale or silently pass it; inputs that
    differ from the recorded digest remain a red at any depth.
    """
    import tip_audit
    import tip_stamps  # pyrefly: ignore[missing-import] - a sibling script

    if root is None:
        root = tip_stamps.ROOT
    at_ref = tip_stamps.at_ref
    stamps = tip_stamps.stamps
    current = tip_stamps.current
    clause = tip_stamps.clause

    head = tip_audit.git("rev-parse", "--short=9", "HEAD", root=root) or "?"
    shallow = tip_audit.git("rev-parse", "--is-shallow-repository", root=root) == "true"
    committed = at_ref(root)
    working = stamps()
    redo = "run `uv run python scripts/rederive.py` (`make walls-refresh`), then commit"
    red: list[str] = []
    unverified: list[str] = []
    for wall in tip_audit.WALLS:
        name = wall.name
        paths = tip_audit.wall_paths(wall, root)
        stamp = committed.get(name, {})
        if current(stamp, paths, root):
            continue
        sha = str(stamp.get("sha") or "")
        recorded = str(stamp.get("inputs") or "")
        # `and sha`: a stamp that names no commit is malformed, not unverifiable — `rev-parse`
        # fails for an empty sha too, so without this the shallow excuse coerced it to NOT MEASURED
        # (exit 2) where a full clone reds it (review wall-signal-followups-1, followup 1).
        if (
            shallow
            and sha
            and recorded
            and tip_audit.inputs_digest(paths, root) == recorded
            and not tip_audit.git(
                "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", root=root
            )
        ):
            unverified.append(
                f"{name}: its sha {sha or '(none)'} is not in this shallow checkout, so its "
                f"recorded inputs ({len(paths)} input(s)) cannot be verified at it"
            )
            continue
        where = (
            clause(stamp, sha, paths, root)
            if stamp
            else f"no certificate is recorded at HEAD for its {len(paths)} input(s)"
        )
        remedy = (
            "the working tree already has the refreshed certificate — commit"
            if current(working.get(name, {}), paths, root)
            else redo
        )
        red.append(f"{name}: HEAD's stamp is stale — {where}; {remedy} scripts/tip_stamps.json")
    if red:
        print(f"wall-signal: RED at {head} — {len(red)} wall(s) need a fresh certificate")
        for line in red:
            print(f"wall-signal: {line}")
        for line in unverified:
            print(f"wall-signal: NOT MEASURED — {line}")
        return 1
    if unverified:
        print(
            f"wall-signal: NOT MEASURED at {head} — shallow checkout cannot verify "
            f"{len(unverified)} wall(s)' recorded sha; deepen with `git fetch --unshallow` "
            "(CI: `fetch-depth: 0`)"
        )
        for line in unverified:
            print(f"wall-signal: {line}")
        return 2
    print(
        f"wall-signal: {len(tip_audit.WALLS)} wall(s) current at {head} — "
        "scripts/tip_stamps.json matches every wall's input digest"
    )
    return 0
