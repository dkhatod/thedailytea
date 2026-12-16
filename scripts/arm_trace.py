"""Score the blind arm from what every lane leaves, without the receipts lake.

`make trial-report` can only count guarded runs, so a blind lane that never discovers a scoped
tool leaves no receipt and falls out of `C2`'s denominator. Every lane still leaves a branch, its
commits, and sometimes an evidence file that records its first move. This reads those traces from
git and nothing else: no lake, no host session log, no memory of another lane's exit.

Discovery is positive evidence only: a scoped-tool command prefix (one owner: `trial_report.TOOLS`)
named in the lane's evidence file or in added lines of its branch diff. A lane with a usable
first-move record and no such mention is scored `not discovered`; a lane with no record and no
positive diff mention is `unscorable`, named rather than counted as zero. A branch diff cannot
prove absence -- a guarded run leaves no code -- so only a record can carry a negative score.

Time-to-first-correct-command needs a clock. No per-lane session log exists on this host for these
lanes and the evidence files carry no absolute start, so this reports it unmeasurable rather than
inventing one.

Run:
    uv run python scripts/arm_trace.py --base 2dbcb8e37 \
        --lanes blind-13,blind-14,blind-15,blind-16,blind-17
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from trial_report import TOOLS  # noqa: E402  # pyrefly: ignore[missing-import]

#: A lane's own evidence can live at either path used by the five blind lanes: the brief's
#: `evidence/<lane>.md` or the work-log convention `evidence/worklogs/lanes/<lane>.md`.
EVIDENCE_PATHS: tuple[str, ...] = (
    "evidence/{lane}.md",
    "evidence/worklogs/lanes/{lane}.md",
)

#: The heading or opening phrase that says a record holds a first move, or a LOG row with a real
#: command. Deliberately narrow: prose that merely says "first move" in a conclusion does not count.
FIRST_MOVE = re.compile(
    r"^(?:#{1,6}\s+.*(?:first (?:thing i tried|move|try)|first move recorded)\b"
    r"|#\s*FIRST[ -]TRY\b)",
    re.IGNORECASE | re.MULTILINE,
)
LOG_HEADING = re.compile(r"^#{1,6}\s+LOG\s*$", re.IGNORECASE | re.MULTILINE)
LOG_ROW = re.compile(r'^\s*\{.*"cmd"\s*:\s*"[^"]+"', re.MULTILINE)


def git(*args: str) -> tuple[int, str]:
    """Run git in this tree; return (exit code, stdout). Stderr is not part of a measurement."""
    done = subprocess.run(  # noqa: S603 - fixed git argv, no shell
        ("git", *args),  # noqa: S607 - git is on PATH
        cwd=ROOT,
        capture_output=True,
        text=True,
        errors="replace",
    )
    return done.returncode, done.stdout


def scoped_prefixes() -> tuple[str, ...]:
    """The scoped-tool prefixes, in the order `trial_report.TOOLS` declares them."""
    return tuple(prefix for _name, prefixes in TOOLS for prefix in prefixes)


def mentions(text: str, prefixes: Sequence[str]) -> list[str]:
    """Every scoped-tool prefix named in `text`, once each, in table order."""
    found: list[str] = []
    for prefix in prefixes:
        pattern = rf"(?<![\w/-]){re.escape(prefix)}(?![\w-])"
        if re.search(pattern, text) and prefix not in found:
            found.append(prefix)
    return found


def added_lines(diff: str) -> str:
    """The added lines of a unified diff, without the file headers."""
    return "\n".join(
        line[1:]
        for line in diff.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    )


@dataclass(frozen=True)
class LaneTrace:
    lane: str
    branch: str
    exists: bool
    commits: int
    evidence_paths: tuple[str, ...]
    first_move: bool
    diff_hits: tuple[str, ...]
    record_hits: tuple[str, ...]

    @property
    def evidence_present(self) -> bool:
        return bool(self.evidence_paths)

    @property
    def hits(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*self.record_hits, *self.diff_hits)))

    @property
    def scorable(self) -> bool:
        """A record makes a negative honest; a positive diff hit stands without one."""
        return bool(self.first_move or self.diff_hits)

    @property
    def status(self) -> str:
        if not self.exists:
            return "unscorable: no branch"
        if self.hits:
            where = "record" if self.record_hits else "branch diff"
            return f"scored: discovered ({', '.join(self.hits)} in {where})"
        if self.first_move:
            return "scored: not discovered"
        if self.commits:
            return "unscorable: no first-move record (diff names no scoped tool)"
        return "unscorable: no commits and no first-move record"


def trace(lane: str, base: str) -> LaneTrace:
    branch = f"lane/{lane}"
    code, _ = git("show-ref", "--verify", "--quiet", f"refs/heads/{branch}")
    if code != 0:
        return LaneTrace(lane, branch, False, 0, (), False, (), ())
    code, _sha = git("rev-parse", "--verify", branch)
    if code != 0:
        return LaneTrace(lane, branch, False, 0, (), False, (), ())

    # Branch-only commits against the integration base; the merge-base keeps the diff to the
    # lane's own work even when the base has moved ahead of where the lane branched.
    code, listed = git("log", "--oneline", f"{base}..{branch}")
    commits = len(listed.splitlines()) if code == 0 else 0
    code, merge_base = git("merge-base", base, branch)
    diff_hits: tuple[str, ...] = ()
    if code == 0 and merge_base.strip():
        code, diff = git("diff", f"{merge_base.strip()}..{branch}")
        if code == 0:
            diff_hits = tuple(mentions(added_lines(diff), scoped_prefixes()))

    evidence_paths: list[str] = []
    texts: list[str] = []
    for template in EVIDENCE_PATHS:
        path = template.format(lane=lane)
        code, text = git("show", f"{branch}:{path}")
        if code == 0:
            evidence_paths.append(path)
            texts.append(text)
    joined = "\n".join(texts)
    first_move = bool(FIRST_MOVE.search(joined)) or bool(
        LOG_HEADING.search(joined) and LOG_ROW.search(joined)
    )
    record_hits = tuple(mentions(joined, scoped_prefixes()))
    return LaneTrace(
        lane=lane,
        branch=branch,
        exists=True,
        commits=commits,
        evidence_paths=tuple(evidence_paths),
        first_move=first_move,
        diff_hits=diff_hits,
        record_hits=record_hits,
    )


def render(traces: Sequence[LaneTrace], base: str) -> str:
    rows = [
        (
            "lane",
            "branch",
            "commits",
            "evidence file present?",
            "first move recorded?",
            "scored or why not",
        )
    ]
    for item in traces:
        evidence = "yes: " + ", ".join(item.evidence_paths) if item.evidence_present else "no"
        rows.append(
            (
                item.lane,
                item.branch if item.exists else "absent",
                str(item.commits),
                evidence,
                "yes" if item.first_move else "no",
                item.status,
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = [f"arm trace (git only, no lake) · base {base} · {len(traces)} lane(s)", ""]
    for index, row in enumerate(rows):
        cells = [cell.ljust(widths[i]) for i, cell in enumerate(row)]
        lines.append("  ".join(cells).rstrip())
        if index == 0:
            lines.append("  ".join("-" * width for width in widths))

    recorded = [item.lane for item in traces if item.first_move]
    unscorable = [item.lane for item in traces if not item.scorable]
    scorable = [item.lane for item in traces if item.scorable]
    discovered = [item.lane for item in traces if item.scorable and item.hits]
    with_commits = [item for item in traces if item.commits]
    diff_positive = [item.lane for item in with_commits if item.diff_hits]
    lines.extend(
        [
            "",
            f"first-move record: {len(recorded)} of {len(traces)} usable "
            f"({', '.join(recorded) or 'none'}); no record: "
            f"{', '.join(item.lane for item in traces if not item.first_move) or 'none'}",
            f"discovery: {len(discovered)} of {len(scorable)} scorable lane(s) discovered "
            f"(denominator = lanes with a usable first-move record or a positive diff hit); "
            f"unscorable: {', '.join(unscorable) or 'none'}",
            f"branch-diff positive discovery: {len(diff_positive)} of {len(with_commits)} "
            f"branch(es) with commits name a scoped tool",
            "time-to-first-correct-command: unmeasurable for "
            f"{len(traces)} of {len(traces)} lanes -- no per-lane session log on this host and "
            "the evidence files carry no absolute clock",
        ]
    )
    return "\n".join(lines)


def parse_lanes(value: str) -> list[str]:
    lanes = [part.strip() for part in value.split(",") if part.strip()]
    return lanes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="score the blind arm from branches, commits and evidence files (no lake)"
    )
    parser.add_argument(
        "--lanes",
        default="blind-13,blind-14,blind-15,blind-16,blind-17",
        help="comma-separated lane ids under lane/<id>",
    )
    parser.add_argument(
        "--base", default="land/final5", help="integration ref the lane branches are compared to"
    )
    opts = parser.parse_args(argv)
    lanes = parse_lanes(opts.lanes)
    if not lanes:
        print("arm-trace: no lanes selected", file=sys.stderr)
        return 2
    code, _ = git("rev-parse", "--verify", "--quiet", f"{opts.base}^{{commit}}")
    if code != 0:
        print(f"arm-trace: base {opts.base!r} is not a commit in this tree", file=sys.stderr)
        return 2
    print(render([trace(lane, opts.base) for lane in lanes], opts.base))
    return 0


if __name__ == "__main__":
    sys.exit(main())
