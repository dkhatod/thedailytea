"""Where a lane's evidence goes: the clone's evidence dir, never a worktree's copy.

`git coworktree add` carries `harness-local/` (it is in `.worktreeinclude`) and not `.cache`,
so a worktree holds a **copy** of `harness-local/agent-workflow/evidence/`. A lane that writes
there has written into a directory nobody else reads: on 14 Dec one lane's `RESULT.md` and its
work log sat in a worktree copy, invisible to the manager, and were nearly lost with the
worktree (friction #3, measured cost: one manual copy and a near-miss).

    make evidence REL=suite-stratum/RESULT.md          # prints the absolute path
    P=$(make evidence REL=suite-stratum/RESULT.md)     # ... and a shell can capture it
    make evidence REL=suite-stratum/RESULT.md ARGS=--touch   # create the file, parents included
    make lane-start LANE=probe                         # a lane's FIRST command (LAW-QUEUE 68)

**`--lane-start` opens the two files a lane writes into before it knows anything** (LAW-QUEUE 68).
The trial's strict rung read `## LOG` in **0 of 10** work logs, and every timestamp that survived
was `null` — including the scoring lane's own — because a lane opened its evidence *after* the
first probe, so the clock reading had to be remembered. One command, run first, makes the opening
row an observation: the work log gets its `## LOG` header and an opening row carrying
`"t": <ISO now>, "stamp": "observed"`, and the sidecar is opened through `resolve()` — the *same*
writer `make evidence` uses, so the two can never disagree about which root is real. Running it
twice in one lane appends nothing, so a lane that restarts after a reload does not forge a second
start.

**Not `PATH=`.** `make evidence PATH=…` is the obvious spelling and it cannot work: make exports
a command-line variable into the recipe, so `PATH=suite-stratum/RESULT.md` leaves the shell
unable to find `uv`, `git` or `mkdir` (`/bin/sh: uv: command not found`, measured on this tree).
The Makefile refuses that spelling by name rather than failing 40 lines later.

**What it cannot see.** It resolves one root — `<clone>/harness-local/agent-workflow/evidence` —
and refuses a `REL` that climbs out of it (`..`, an absolute path elsewhere). It does not know
which of the clone's worktrees is yours, whether another lane is already writing that file, or
whether the name means anything: `make lanes` prints the same root so the two agree.

Exit contract: **0** a path printed · **2** usage: no `REL` (and no `--lane-start`), a `REL` that
escapes the evidence root, an evidence root that does not exist under the clone, or a lane name
that is not a filename.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # `harness.core.proc` is the repo's one proc primitive
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: The override a caller may set instead of relying on the resolution (a scratch sweep, a test).
ENV = "TDTOBS_EVIDENCE"

#: A lane name is a filename and a directory name: no `/`, no dot-lead, nothing that climbs.
LANE_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,60}$")
LOG_HEADER = "## LOG"


#: **The block, not the words**, and it is **imported, never re-spelled.**
#: `harness/devx/worklog_log.py`
#: owns the heading rule and the lint reads it there, so the writer and the reader cannot drift: a
#: second copy of this regex is how a lane got `(kept)` on a log that only mentioned the block in a
#: sentence (LAW-QUEUE 72, repeated one layer down). The identity is recorded as a test in
#: `scripts/tests/test_evidence_lane_start.py`, so a future re-spelling is a red and not a review.
def _log_rule() -> re.Pattern[str]:
    """The heading pattern from its one owner: `harness/devx/worklog_log.py`."""
    sys.path.insert(0, str(ROOT / "harness" / "devx"))
    from worklog_log import LOG_HEADING as owner  # pyrefly: ignore[missing-import]

    return owner


LOG_HEADING = _log_rule()
#: "Is there a fence at all" — a different question from the lint's per-line row fence, which stays
#: its own (`worklog_log.JSONL_FENCE`).
FENCE = re.compile(r"^\s*```", re.MULTILINE)
#: The trial's three rungs (LAW-QUEUE 68): what the lane's *first* move was, read from the LOG.
RUNGS = (
    ("routed", "the first move was the harness's — a `next  make …` line you quoted and ran"),
    ("re-derived", "the first move was reconstructed from the repo — a command you chose"),
    ("absent", "the LOG records no first move, so the lane cannot be scored at all"),
)


def shared_checkout(root: Path | None = None) -> Path:
    """The checkout that owns the shared `harness-local/`: see the owner, never re-derive it.

    `tdt_test_visibility.home.shared_checkout` resolves a linked worktree to the checkout
    whose lake and evidence dir the lanes share — the same fact the observer needs, recorded
    once in `<git-dir>/tea-shared-checkout`, beside `tea-lanes`. One owner, so `make evidence`
    and a run's `run_root()` can never point at two different checkouts.
    """
    sys.path.insert(0, str(ROOT / "harness" / "bin"))
    from tdt_test_visibility.home import shared_checkout as owner  # pyrefly: ignore[missing-import]

    return owner(root if root is not None else ROOT)


def evidence_root() -> Path:
    """`$TDTOBS_EVIDENCE`, else the clone's `harness-local/agent-workflow/evidence`."""
    override = os.environ.get(ENV)
    if override:
        return Path(override).expanduser().resolve()
    return shared_checkout() / "harness-local" / "agent-workflow" / "evidence"


def resolve(raw: str) -> Path:
    """`raw` under the evidence root, creating the parents, or a `ValueError` saying why not."""
    text = raw.strip()
    if not text:
        raise ValueError("an empty REL is not a path; name the file, e.g. REL=lane/RESULT.md")
    candidate = Path(text)
    root = evidence_root()
    full = (candidate if candidate.is_absolute() else root / candidate).resolve()
    if full != root and root not in full.parents:
        raise ValueError(
            f"{text}: outside {root} — evidence lives under that root, and `..` climbs out of it"
        )
    full.parent.mkdir(parents=True, exist_ok=True)
    return full


def _now() -> str:
    """The clock reading this lane will never have to remember: ISO 8601, second precision."""
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")


def _opening_row(stamp: str) -> str:
    """The lane's first LOG row: `stamp: observed` is the point — `t` is a clock, not a claim."""
    return json.dumps({"t": stamp, "stamp": "observed", "why": "lane start"})


def _tip(root: Path) -> str:
    """The sha the lane is working on, or `unknown` — never a plausible fake."""
    # A fixed argv, never a shell, and `git` taken from `PATH`: the `# noqa: S607` that stood here
    # when this was `subprocess.run`'s call said the same two things.
    done = proc.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, timeout=10)
    # `check=False` before, so every non-zero status was already `unknown`; `proc.run` raises
    # neither a timeout nor a missing `git`, so the code is the whole test here too.
    tip = str(done.stdout).strip()
    return tip if done.ok and tip else "unknown"


def _log_state(text: str) -> str:
    """Which of the three states a work log's LOG block is in, measured the way the lint reads it.

    `"ok"` — a heading alone on its line with a fence beneath, so there is nothing to write;
    `"unfenced"` — the heading exists and the fence does not (the lint's "has no fenced row"), so a
    fence alone is the fix and a second heading would be a second block; `"missing"` — no heading
    at all, which is a file that discusses the block, not one that has it.
    """
    heading = LOG_HEADING.search(text)
    if heading is None:
        return "missing"
    return "ok" if FENCE.search(text[heading.end() :]) else "unfenced"


def _work_log_head(lane: str, stamp: str, tip: str, row: str) -> str:
    """The file a lane opens first: `docs/harness/WORKLOG.md`'s shape, with its LOG at the top.

    The empty sections are not decoration — they are the questions the log exists to answer, and a
    lane that never fills one can see that it did not. The LOG sits above them because it is the
    only part a machine reads and the only part that decays when it is written last.
    """
    return (
        f"# {lane} — work log\n\n"
        f"**Wall clock:** {stamp} → (open)   **Commands:** 1   **Guarded seconds:** unknown\n"
        f"**Tip at start:** {tip}   **Tip at end:** {tip}   **Files touched:** 0\n\n"
        f"{LOG_HEADER}\n\n"
        "```jsonl\n"
        f"{row}\n"
        "```\n\n"
        "## 1. Where I started, and why there\n\n"
        "## 2. The recon that paid, and the recon that did not\n\n"
        "## 3. Decisions, and what decided them\n\n"
        "## 4. Dead ends, with their price\n\n"
        "## 5. What I could not find\n\n"
        "## 6. Where I waited\n\n"
        "## 7. What I would delete, and what I would keep\n\n"
        "## 8. What I would tell the next lane, in three lines\n"
    )


def _opened(path: Path) -> bool:
    """True when the sidecar already carries a start row, so a second run writes nothing."""
    if not path.exists():
        return False
    for line in path.read_text(errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("why") == "lane start":
            return True
    return False


def lane_start(lane: str, root: Path | None = None) -> int:
    """Open the work log and its sidecar, and print what the trial will read from them.

    Idempotent by content, not by existence: a second run finds the `## LOG` header or the start
    row and appends nothing, so a lane that reloads mid-work keeps one start rather than two.
    """
    name = lane.strip()
    if not LANE_NAME.match(name):
        print(
            f"[error] {lane!r}: a lane name is a filename under evidence/worklogs/lanes/ — "
            "lowercase letters, digits, dot, dash, underscore, not starting with a dot",
            file=sys.stderr,
        )
        return 2
    checkout = root if root is not None else ROOT
    work_log = checkout / "evidence" / "worklogs" / "lanes" / f"{name}.md"
    try:
        sidecar = resolve(f"lanes/{name}/progress.jsonl")
    except ValueError as refusal:
        print(f"[error] {refusal}", file=sys.stderr)
        return 2

    stamp = _now()
    row = _opening_row(stamp)

    if _opened(sidecar):
        side_state = "kept"
    else:
        with sidecar.open("a", encoding="utf-8") as handle:
            handle.write(row + "\n")
        side_state = "created"

    existing = work_log.read_text(errors="replace") if work_log.exists() else None
    if existing is not None and (state := _log_state(existing)) == "ok":
        log_state = "kept"
    else:
        work_log.parent.mkdir(parents=True, exist_ok=True)
        if existing is None:
            work_log.write_text(_work_log_head(name, stamp, _tip(checkout), row), encoding="utf-8")
            log_state = "created"
        else:
            # Written by hand, by an older brief, or by a lane that mentioned the block: add the
            # part it is missing and keep its words. A heading without a fence gets the fence only.
            missing = (
                f"{LOG_HEADER}\n\n```jsonl\n{row}\n```\n"
                if state == "missing"
                else f"```jsonl\n{row}\n```\n"
            )
            with work_log.open("a", encoding="utf-8") as handle:
                handle.write(f"\n{missing}")
            log_state = "repaired"

    print(f"work log   {work_log}   ({log_state})")
    print(f"sidecar    {sidecar}   ({side_state})")
    print("stamp      observed — `t` is a clock reading taken now, never a remembered one")
    print("rungs      the trial scores the first move in this LOG, one of three:")
    for rung, meaning in RUNGS:
        print(f"  {rung:<11} {meaning}")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="evidence.py", description="Resolve a lane's evidence path under the clone."
    )
    parser.add_argument("rel", metavar="REL", nargs="?", help="path under the evidence root")
    parser.add_argument(
        "--touch", action="store_true", help="create the file too, so it exists before you fill it"
    )
    parser.add_argument(
        "--print-root", action="store_true", help="print the evidence root instead of a path"
    )
    parser.add_argument(
        "--lane-start",
        metavar="LANE",
        help="a lane's FIRST command: open the work log and its sidecar, print both paths",
    )
    args = parser.parse_args(argv)
    if args.print_root:
        print(evidence_root())
        return 0
    if args.lane_start is not None:
        return lane_start(args.lane_start)
    if args.rel is None:
        print("[error] name a REL, or pass --lane-start LANE=<lane>", file=sys.stderr)
        return 2
    try:
        target = resolve(args.rel)
    except ValueError as refusal:
        print(f"[error] {refusal}", file=sys.stderr)
        return 2
    if args.touch:
        target.touch()
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
