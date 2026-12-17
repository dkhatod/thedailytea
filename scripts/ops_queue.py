"""The landing queue: which `origin/land/queueN` the night is on, and what a merge would cost.

Split out of `ops.py` when six defect fixes met that file's 700-line ceiling -- the queue is a
*measurement* ("is this branch landable on a scratch merge?") and the loop is a *schedule*. They
shared a file because the loop prints the queue's row; they do not share an idea.

Every name from the caller is reached as `ops.<name>` rather than imported: `ops` imports this
module lazily (inside `loop`, never at import time, so there is no cycle), and a deferred attribute
lookup is what keeps `ops`'s single child-process seam `ops.run` patchable by a test.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import ops  # the caller; imported lazily by it, so this module is always loaded after it

# --- step 2: the landing queue ----------------------------------------------------------------
QUEUE_RE = re.compile(r"^origin/land/queue(\d+)$")


def queue_tip() -> tuple[str, str, list[str]]:
    """The newest `origin/land/queueN` that exists, its sha, and every candidate name.

    Reading the highest number rather than a hardcoded one is the difference between a loop that
    survives a landing night and one that silently measures a stale tip: queue6 arriving should be
    a row on the page, not an edit to this file.
    """
    code, out = ops.git("for-each-ref", "--format=%(refname)", "refs/remotes/origin/land/")
    if code != 0:
        return "", "", []
    refs = sorted(
        (int(m.group(1)), r.removeprefix("refs/remotes/"))
        for raw in out.split()
        if (m := QUEUE_RE.match(raw.removeprefix("refs/remotes/")))
        for r in [raw]
    )
    if not refs:
        return "", "", []
    newest = refs[-1][1]
    sha_code, sha = ops.git("rev-parse", "--short=9", newest)
    if sha_code != 0:
        return newest, "", []
    _ahead_code, names = ops.git("branch", "-r", "--no-merged", newest)
    candidates = [n.strip() for n in names.splitlines() if n.strip() and n.strip() != "origin/HEAD"]
    return newest, sha.strip(), candidates


def merge_free(tip: str, branch: str) -> tuple[bool | None, str]:
    """Does `git merge-tree` merge this branch into the tip with no conflict?

    `merge-tree --write-tree` is the scratch merge: it computes the tree in the object store and
    writes nothing to any working tree. That is the one property that lets the loop answer "would
    this land cleanly" without creating the state a person has to clean up at 04:00.
    """
    code, out = ops.git("merge-tree", "--write-tree", "--name-only", tip, branch)
    if code == 0:
        return True, "clean"
    if code == 1:
        files = [r for r in out.splitlines()[1:] if r.strip()][:3]
        return False, "conflict: " + ", ".join(files) if files else "conflict"
    return None, f"merge-tree exit {code} — {out.strip().splitlines()[:1]}"


def worktrees() -> dict[str, Path]:
    """branch name -> worktree path, so the gates run where the branch actually lives."""
    _code, out = ops.git("worktree", "list", "--porcelain")
    found: dict[str, Path] = {}
    path = ""
    for line in out.splitlines():
        if line.startswith("worktree "):
            path = line[9:]
        elif line.startswith("branch refs/heads/") and path:
            found[line[len("branch refs/heads/") :]] = Path(path)
    return found


def branch_gates(branch: str, base: str, where: Path, budget: int) -> tuple[str, str]:
    """The two cheap gates every lane already runs, on the branch's own worktree.

    Not the full suite, deliberately: a per-branch suite would blow the five-minute budget on the
    third branch and the loop would report numbers about other people's commits. `check_sizes` and
    `static_delta` are the two that answer "did *this* branch break something", in seconds, and both
    are named in the nightly standard. Anything they cannot see is printed as NOT MEASURED rather
    than implied green.
    """
    started = time.monotonic()
    for label, argv in (
        (
            "sizes",
            [
                "uv",
                "run",
                "python",
                "scripts/check_sizes.py",
                "--changed",
                base,
                "--base",
                base,
                "--quiet",
            ],
        ),
        ("static", ["uv", "run", "python", "scripts/static_delta.py", "--base", base]),
    ):
        left = budget - int(time.monotonic() - started)
        if left <= 5:
            return ops.UNMEASURED, "budget spent before " + label
        ran = ops.run(argv, cwd=where, timeout=left)
        if ran.missing:
            return ops.UNMEASURED, f"{label}: {ran.missing}"
        if ran.timed_out:
            return ops.UNMEASURED, f"{label}: timeout {left} s"
        if ran.code != 0:
            return ops.RED, f"{label}: {ran.tail(1)}"
    return ops.OK, "sizes + static_delta"


def landing_queue(budget: int) -> ops.Measure:
    """Ordered, reasoned, and measured — never landed."""
    started = time.monotonic()
    tip, sha, candidates = queue_tip()
    if not tip:
        return ops.Measure("land", ops.UNMEASURED, 0.0, "no origin/land/queueN ref", {})
    rows: list[dict[str, object]] = []
    trees = worktrees()
    for name in candidates:
        ahead_code, ahead = ops.git("rev-list", "--count", f"{tip}..{name}")
        count = int(ahead) if ahead_code == 0 and ahead.strip().isdigit() else -1
        free, why = merge_free(tip, name) if count > 0 else (None, "already in the tip")
        local = name.removeprefix("origin/")
        where = trees.get(local)
        gate, gate_why = ops.UNMEASURED, "no worktree for this branch"
        if free and where is not None:
            gate, gate_why = branch_gates(local, tip, where, budget)
        elif free and where is None:
            gate_why = f"no worktree (looked for {local})"
        verdict = (
            "LANDABLE"
            if free and gate == ops.OK
            else "MERGEABLE, gates NOT MEASURED"
            if free and gate == ops.UNMEASURED
            else "ops.RED gates"
            if free and gate == ops.RED
            else "CONFLICT"
            if free is False
            else "SKIP"
        )
        rows.append(
            {
                "branch": name,
                "ahead": count,
                "merge": why,
                "gates": gate,
                "gates_detail": gate_why,
                "verdict": verdict,
            }
        )

    # The order a lander takes them: fewest commits first (the cheapest review to read), then by
    # name so two runs of the loop print the same order. `ahead` arrives as `object` from a JSON
    # row, so it is coerced once here rather than trusted to be an int.
    def commits(row: dict[str, object]) -> int:
        try:
            return int(str(row.get("ahead", 0)))
        except ValueError:
            return 0

    rows.sort(key=lambda r: (9_999 if commits(r) < 0 else commits(r), str(r["branch"])))
    landable = sum(1 for r in rows if r["verdict"] == "LANDABLE")
    return ops.Measure(
        "land",
        ops.OK,
        time.monotonic() - started,
        f"{tip} @ {sha} · {len(rows)} ahead · LANDABLE ({landable})",
        {"tip": tip, "sha": sha, "rows": rows, "landable": landable, "candidates": len(rows)},
    )
