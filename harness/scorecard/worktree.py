"""The two rows that answer "did it land, and how long did it take?" — asked of git, live.

Both are computed at render time and stored nowhere: a worktree can be removed a minute after it
is listed, and a branch's distance from `origin/main` moves when anybody pushes. That is why the
page's guard treats them as volatile.

The 139 worktrees this repository has accumulated cost 7 s of `git` children asked one at a time,
which is most of a 5 s page. `_ask_many` asks them eight at a time; nothing here writes, so there
is nothing to serialise.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.report_facts import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    Cell,
)

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from harness.scorecard.facts import (  # noqa: E402  # pyrefly: ignore[missing-import]
    LANE_LOGS,
    WORKFLOW,
    Ran,
    Runner,
    n,
)

_END_STAMP = re.compile(r"^\s*(?:end|ended|finished)\s*[:=]\s*(\S+)\s*$", re.IGNORECASE)
_SHA = re.compile(r"\b([0-9a-f]{7,40})\b")


def _default_run(root: Path) -> Runner:
    def run(argv: Sequence[str]) -> Ran:
        return proc.run(list(argv), cwd=root, timeout=60)

    return run


def lane_logs(root: Path) -> list[Path]:
    """Every lane log on this tree: the handoffs, the returns, and the lanes' own work logs."""
    directory = root / WORKFLOW
    found = sorted((directory / "handoffs").glob("*.md")) + sorted(directory.glob("RETURN-*.md"))
    return found + sorted((root / LANE_LOGS).glob("*.md"))


def _stamp_and_sha(text: str) -> tuple[str, str]:
    """The end stamp and the landing sha a lane log carries, or two empty strings."""
    end, sha = "", ""
    for line in text.splitlines():
        if not end and (match := _END_STAMP.match(line)):
            end = match.group(1)
        if not sha and line.lower().startswith(("landed:", "landed at:")):
            found = _SHA.search(line)
            sha = found.group(1) if found else ""
    return end, sha


def landing_latency(root: Path, run: Runner | None = None) -> Cell:
    """A lane's end stamp to the landing commit's committer time, for the logs carrying both.

    Nothing reconstructs a stamp after the fact, so a log without one is *not* a lane that landed
    instantly: it is a lane whose latency is unknown, and the cell counts it.
    """
    source = "end: + landed: in a lane log; git log -1 --format=%H %ct <sha>"
    logs = lane_logs(root)
    stamped: list[tuple[Path, str, str]] = []
    for path in logs:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        end, sha = _stamp_and_sha(text)
        if end and sha:
            stamped.append((path, end, sha))
    if not stamped:
        why = (
            f"0 of {len(logs)} lane logs stamp their end"
            if logs
            else "no lane logs on this tree to read a stamp from"
        )
        return Cell(text="", source=source, measured=False, why=why)
    ask = run or _default_run(root)
    joined: list[str] = []
    unresolved = 0
    for path, end, sha in stamped:
        said = ask(["git", "log", "-1", "--format=%H %ct", sha])
        fields = (said.stdout if isinstance(said.stdout, str) else "").split()
        if said.code != 0 or len(fields) < 2 or not fields[1].isdigit():
            unresolved += 1
            continue
        joined.append(f"{path.stem} {n(int(fields[1]) - _epoch(end))} s")
    if not joined:
        return Cell(
            text="",
            source=source,
            measured=False,
            why=f"0 of {len(logs)} lane logs resolve to a landing commit",
        )
    said_text = f"{len(joined)} of {len(logs)} lane logs joined: " + ", ".join(joined)
    if unresolved:
        said_text += f" · {unresolved} named a sha git could not resolve"
    return Cell(text=said_text, source=source)


def _epoch(stamp: str) -> float:
    """An ISO-8601 stamp in seconds. A stamp with no offset is UTC: the receipts write UTC."""
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return float("nan")
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)).timestamp()


def _worktrees(text: str) -> list[dict[str, str]]:
    """`git worktree list --porcelain` as one dict per tree: path, and a branch or `detached`."""
    trees: list[dict[str, str]] = []
    for line in text.splitlines():
        if line.startswith("worktree "):
            trees.append({"path": line.split(" ", 1)[1]})
        elif line.startswith("branch ") and trees:
            trees[-1]["branch"] = line.split(" ", 1)[1].removeprefix("refs/heads/")
        elif line.strip() == "detached" and trees:
            trees[-1]["detached"] = "1"
    return trees


def _ask_many(ask: Runner, argvs: list[list[str]], workers: int = 8) -> list[Ran]:
    """The same questions, nearly at once: 245 `git` children serially cost 7 s, 8 at a time 1 s.

    Read-only git in separate worktrees, so there is nothing to serialise — and the row is worth
    measuring only if it is cheap enough that a lane runs the whole page between two commands.
    """
    if len(argvs) <= 1:
        return [ask(argv) for argv in argvs]
    with ThreadPoolExecutor(max_workers=min(workers, len(argvs))) as pool:
        return list(pool.map(ask, argvs))


def unlanded(root: Path, run: Runner | None = None) -> Cell:
    """Worktrees, branches ahead of the integration ref, and dirty trees — computed, never stored.

    No file owns this: it is true only at the moment it is rendered, which is why the guard
    treats it as volatile and why a stored copy would be worse than no row.
    """
    source = "git worktree list, rev-list --count, status --porcelain (live)"
    ask = run or _default_run(root)
    base = ask(["git", "rev-parse", "--verify", "origin/main"])
    if base.code != 0:
        return Cell(
            text="",
            source=source,
            measured=False,
            why="no origin/main in this repository to be ahead of",
        )
    listing = ask(["git", "worktree", "list", "--porcelain"])
    text = listing.stdout if isinstance(listing.stdout, str) else ""
    trees = _worktrees(text) if listing.code == 0 else []
    if not trees:
        return Cell(
            text="",
            source=source,
            measured=False,
            why=f"`git worktree list` refused ({listing.code})",
        )
    branches = [tree["branch"] for tree in trees if tree.get("branch")]
    detached = len(trees) - len(branches)
    questions = [["git", "rev-list", "--count", f"origin/main..{branch}"] for branch in branches]
    questions += [["git", "-C", tree["path"], "status", "--porcelain"] for tree in trees]
    answers = _ask_many(ask, questions)
    counts, statuses = answers[: len(branches)], answers[len(branches) :]
    ahead: list[str] = []
    for branch, count in zip(branches, counts, strict=False):
        said = (count.stdout if isinstance(count.stdout, str) else "").strip()
        if count.code == 0 and said.isdigit() and int(said):
            ahead.append(f"{branch} +{said}")
    dirty = sum(
        1
        for status in statuses
        if (status.stdout if isinstance(status.stdout, str) else "").strip()
    )
    parts = [f"{len(trees)} worktrees"]
    named = ", ".join(ahead[:4]) + (f", +{len(ahead) - 4} more" if len(ahead) > 4 else "")
    if len(ahead) == 1:
        parts.append(f"1 branch ahead of origin/main ({named})")
    elif ahead:
        parts.append(f"{len(ahead)} branches ahead of origin/main ({named})")
    else:
        parts.append("no branch ahead of origin/main")
    if detached:
        parts.append(f"{detached} detached (no branch to be ahead)")
    parts.append(
        "no dirty tree" if not dirty else "1 dirty tree" if dirty == 1 else f"{dirty} dirty trees"
    )
    return Cell(text=" · ".join(parts), source=source)
