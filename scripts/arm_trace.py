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

The template asks a lane for one tracked path (`evidence/<lane>.md`) and one machine-readable line,
`First move: <command>`. That field is read first, prose is not trusted over it, and the older
heading and `## LOG` row patterns stay as fallbacks so lanes recorded before the convention still
score. Both paths used by the blind lanes are read for the same reason. A record with a heading
but no command token is `unscorable: no command in the record`: only a command in the record can
carry the negative score, because prose alone cannot say what the lane actually ran.

Commits and diff are measured from the **merge-base of the branch and `land/final5`**, never from
a caller-supplied `--base` that may sit behind the tip: on 16 Dec `--base 2dbcb8e37` credited
blind-18, which sits on `land/final5` and committed nothing, with six landed commits and three
scoped-tool hits from another lane's merge docs.

Lane inclusion deliberately differs from `trial_report`: C2 counts blind-14 and blind-16 in its
denominator because they have guarded rows with `tool: null`, while this script reads git alone and
calls them unscorable. The two numbers answer different questions and must not be swapped.

Time-to-first-correct-command needs a clock. No per-lane session log exists on this host for these
lanes and the evidence files carry no absolute start, so this reports it unmeasurable rather than
inventing one.

Run:
    uv run python scripts/arm_trace.py --lanes blind-13,blind-14,blind-15,blind-16,blind-17,blind-18
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
if str(ROOT) not in sys.path:  # `harness.core.proc` is the repo's one proc primitive
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from trial_report import TOOLS  # noqa: E402  # pyrefly: ignore[missing-import]

#: A trace reads only `git` in this tree; 30 s means a hung filesystem, not a slow command.
GIT_BUDGET_S = 30

#: A lane's own evidence can live at either path used by the blind lanes: `evidence/<lane>.md`,
#: the one tracked path the template now names, or the work-log convention
#: `evidence/worklogs/lanes/<lane>.md` (blind-13's record). Both are read so historical lanes do
#: not vanish when the convention changes.
EVIDENCE_PATHS: tuple[str, ...] = (
    "evidence/{lane}.md",
    "evidence/worklogs/lanes/{lane}.md",
)

#: The integration tip. Commits and diff are measured from the merge-base with this ref, never
#: from a caller-supplied base that may be behind it: a lane sitting on the tip has 0 commits and
#: an empty diff whichever `--base` was named. `origin/land/final5` is preferred when it exists
#: so a stale local `refs/heads/land/final5` cannot inflate a lane's commit count; the local ref
#: is the fallback, and `--base` is used only if neither ref resolves.
INTEGRATION = "land/final5"
ANCHOR_REFS: tuple[str, ...] = ("origin/land/final5", "land/final5")

#: The machine-readable field the template asks for, on its own line: `First move: <command>`.
#: Parsed before any prose so a score never depends on a heading an agent happened to write.
FIRST_MOVE_FIELD = re.compile(
    r"^[ \t]*(?:```+)?[ \t]*(?:[-*][ \t]+)?(?:\*\*)?First[ \t]+move(?:\*\*)?"
    r"[ \t]*:[ \t]*(?:\*\*)?(.*?)[ \t]*(?:```+)?[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
#: A value that is only the template's own placeholder (`<command>`) is not a recorded move.
PLACEHOLDER = re.compile(r"^<[^<>]+>$")

#: The heading or opening phrase that says a record holds a first move. Deliberately narrow: prose
#: that merely says "first move" in a conclusion does not count, and neither does a heading whose
#: section carries no command token.
FIRST_MOVE = re.compile(
    r"^(?:#{1,6}\s+.*(?:first (?:thing i tried|move|try)|first move recorded)\b"
    r"|#\s*FIRST[ -]TRY\b)",
    re.IGNORECASE | re.MULTILINE,
)
NEXT_HEADING = re.compile(r"^#{1,6}[ \t]+", re.MULTILINE)
LOG_HEADING = re.compile(r"^#{1,6}\s+LOG\s*$", re.IGNORECASE | re.MULTILINE)
LOG_CMD = re.compile(r'"cmd"\s*:\s*"([^"]*)"')
FENCED = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)
CODE_SPAN = re.compile(r"`([^`\n]+)`")
ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=\S*$")
PROMPT = re.compile(r"^[$>]\s+")
EXEC_PATH = re.compile(r"^(?:\.{1,2}/|/)?[A-Za-z0-9_][\w./-]*\.(?:py|sh|bash|zsh)$|^\.{1,2}/\S+$")
FLAG = re.compile(r"(?:^|\s)-{1,2}[A-Za-z0-9]")
SHELL_OP = re.compile(r"\||&&|;|\$\(")

#: Command words that may open a first-move record. Broad on purpose: `read <path>` counts
#: because opening the brief is an honest first action (`ls`/`find` probes too), and an unlisted
#: head counts only when it is an executable path -- punctuation never turns prose into a command.
COMMANDS = frozenset(
    {
        "awk",
        "bash",
        "bun",
        "cargo",
        "cat",
        "cd",
        "chmod",
        "clang",
        "cp",
        "curl",
        "cut",
        "date",
        "diff",
        "docker",
        "du",
        "echo",
        "env",
        "export",
        "file",
        "find",
        "git",
        "go",
        "grep",
        "head",
        "jq",
        "kill",
        "less",
        "ln",
        "ls",
        "make",
        "mkdir",
        "mv",
        "node",
        "read",
        "npm",
        "npx",
        "perl",
        "pnpm",
        "printf",
        "ps",
        "pwd",
        "pyrefly",
        "python",
        "python3",
        "rg",
        "rm",
        "ruff",
        "rustc",
        "sed",
        "sh",
        "sort",
        "sqlite3",
        "stat",
        "tail",
        "tar",
        "tee",
        "timeout",
        "touch",
        "tr",
        "tree",
        "uv",
        "uvx",
        "wc",
        "which",
        "xargs",
        "yarn",
        "zsh",
    }
)


def git(*args: str) -> tuple[int, str]:
    """Run git in this tree; return (exit code, stdout). Stderr is not part of a measurement.

    Through the tree's one runner: no shell, our own budget, and a missing `git` comes back as a
    nonzero code with the reason in `stderr` rather than an exception. Decoded with `replace`
    because a diff is content, not something this script may crash on.
    """
    done = proc.run(("git", *args), cwd=ROOT, timeout=GIT_BUDGET_S, text=False)
    raw = done.stdout if isinstance(done.stdout, bytes) else done.stdout.encode()
    return done.code, raw.decode("utf-8", errors="replace")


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


def looks_like_command(value: str, *, path_ok: bool = True) -> bool:
    """Whether a candidate span opens with a command token, not English prose."""
    lines = [line.strip() for line in value.strip().splitlines() if line.strip()]
    if not lines:
        return False
    line = PROMPT.sub("", lines[0]).strip().strip("`*\"'").strip()
    if not line or PLACEHOLDER.match(line):
        return False
    words = line.split()
    while words and ENV_ASSIGN.match(words[0]):
        words = words[1:]
    if not words:
        return False
    head = words[0].strip("'\"()[]")
    rest = " ".join(words[1:])
    if not head or PLACEHOLDER.match(head):
        return False
    if head in COMMANDS:
        return True
    if not EXEC_PATH.match(head):
        return False
    if path_ok or rest:
        return True
    return bool(FLAG.search(rest) or SHELL_OP.search(line))


def section_at(text: str, match: re.Match[str]) -> str:
    """The matched heading line and everything up to the next heading of any level."""
    following = NEXT_HEADING.search(text, match.end())
    end = following.start() if following else len(text)
    return text[match.start() : end]


def strip_decoration(value: str) -> str:
    """A field or code value without its markdown, backtick or quote wrapping."""
    return value.strip().strip("`*\"'").strip()


def credited_in_section(section: str) -> str:
    """The first command a section credits, or empty: field, fenced line, code, LOG, prompt."""
    if not section:
        return ""
    for match in FIRST_MOVE_FIELD.finditer(section):
        if looks_like_command(match.group(1)):
            return strip_decoration(match.group(1))
    for block in FENCED.finditer(section):
        for line in block.group(1).splitlines():
            if looks_like_command(line):
                return strip_decoration(line)
    for span in CODE_SPAN.finditer(FENCED.sub("", section)):
        if looks_like_command(span.group(1), path_ok=False):
            return strip_decoration(span.group(1))
    for cmd in LOG_CMD.finditer(section):
        if looks_like_command(cmd.group(1)):
            return strip_decoration(cmd.group(1))
    for line in section.splitlines():
        stripped = line.strip()
        if PROMPT.match(stripped) and looks_like_command(stripped):
            return strip_decoration(stripped)
    return ""


def first_move_detail(text: str) -> tuple[str, bool, str]:
    """Source, whether a record exists but names no command, and the credited command text."""
    fields = list(FIRST_MOVE_FIELD.finditer(text))
    for field in fields:
        if looks_like_command(field.group(1)):
            return "field", False, strip_decoration(field.group(1))
    headings = list(FIRST_MOVE.finditer(text))
    for heading in headings:
        credited = credited_in_section(section_at(text, heading))
        if credited:
            return "legacy heading", False, credited
    logs = list(LOG_HEADING.finditer(text))
    for log in logs:
        credited = credited_in_section(section_at(text, log))
        if credited:
            return "legacy LOG row", False, credited
    recognised = bool(fields or headings or logs)
    return "", recognised, ""


def first_move_record(text: str) -> tuple[str, bool]:
    """The usable first-move source, and whether a record exists but names no command."""
    source, no_command, _credited = first_move_detail(text)
    return source, no_command


def first_move_source(text: str) -> str:
    """Where a record says its first move: `field` first, then the older heading or LOG row."""
    source, _no_command = first_move_record(text)
    return source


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
    first_move_source: str = ""
    no_command: bool = False
    first_move_command: str = ""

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
        if self.no_command:
            return "unscorable: no command in the record"
        if self.commits:
            return "unscorable: no first-move record (diff names no scoped tool)"
        return "unscorable: no commits and no first-move record"


def resolve_anchor(base: str) -> tuple[str, bool]:
    """The ref commits/diff are measured from, and whether `base` was used as a fallback."""
    for ref in ANCHOR_REFS:
        code, _ = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        if code == 0:
            return ref, False
    return base, True


def trace(lane: str, base: str, anchor: str | None = None) -> LaneTrace:
    branch = f"lane/{lane}"
    code, _ = git("show-ref", "--verify", "--quiet", f"refs/heads/{branch}")
    if code != 0:
        return LaneTrace(lane, branch, False, 0, (), False, (), ())
    code, _sha = git("rev-parse", "--verify", branch)
    if code != 0:
        return LaneTrace(lane, branch, False, 0, (), False, (), ())

    # Branch-only commits and diff against the merge-base with the integration tip. A caller base
    # behind the tip must not credit the lane with commits already landed; a lane sitting on the
    # tip has an empty range here under any `--base`.
    if anchor is None:
        anchor, _fallback = resolve_anchor(base)
    code, merge_base = git("merge-base", anchor, branch)
    commits = 0
    diff_hits: tuple[str, ...] = ()
    if code == 0 and merge_base.strip():
        tip = merge_base.strip()
        code, counted = git("rev-list", "--count", f"{tip}..{branch}")
        if code == 0 and counted.strip().isdigit():
            commits = int(counted.strip())
        code, diff = git("diff", f"{tip}..{branch}")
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
    source, no_command, credited = first_move_detail(joined)
    record_hits = tuple(mentions(joined, scoped_prefixes()))
    return LaneTrace(
        lane=lane,
        branch=branch,
        exists=True,
        commits=commits,
        evidence_paths=tuple(evidence_paths),
        first_move=bool(source),
        diff_hits=diff_hits,
        record_hits=record_hits,
        first_move_source=source,
        no_command=no_command,
        first_move_command=credited,
    )


def render(
    traces: Sequence[LaneTrace],
    base: str,
    anchor: str = INTEGRATION,
    *,
    fallback: bool = False,
) -> str:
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
        if item.first_move:
            detail = (
                f"{item.first_move_source}: {item.first_move_command}"
                if item.first_move_command
                else item.first_move_source
            )
            record_cell = f"yes ({detail})"
        else:
            record_cell = "no"
        rows.append(
            (
                item.lane,
                item.branch if item.exists else "absent",
                str(item.commits),
                evidence,
                record_cell,
                item.status,
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    if fallback:
        anchor_line = f"anchor: merge-base(branch, {anchor}) (fallback --base; no land/final5 ref)"
    elif base not in (anchor, INTEGRATION):
        anchor_line = f"anchor: merge-base(branch, {anchor}) (--base {base} ignored)"
    else:
        anchor_line = f"anchor: merge-base(branch, {anchor})"
    lines = [
        f"arm trace (git only, no lake) · {len(traces)} lane(s)",
        anchor_line,
        "",
    ]
    for index, row in enumerate(rows):
        cells = [cell.ljust(widths[i]) for i, cell in enumerate(row)]
        lines.append("  ".join(cells).rstrip())
        if index == 0:
            lines.append("  ".join("-" * width for width in widths))

    recorded = [f"{item.lane} ({item.first_move_source})" for item in traces if item.first_move]
    unscorable = [
        f"{item.lane} ({item.status.removeprefix('unscorable: ')})"
        for item in traces
        if not item.scorable
    ]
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
        default="blind-13,blind-14,blind-15,blind-16,blind-17,blind-18",
        help="comma-separated lane ids under lane/<id>",
    )
    parser.add_argument(
        "--base",
        default="land/final5",
        help="fallback anchor when land/final5 is absent; commits use merge-base with land/final5",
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
    anchor, fallback = resolve_anchor(opts.base)
    print(
        render(
            [trace(lane, opts.base, anchor=anchor) for lane in lanes],
            opts.base,
            anchor,
            fallback=fallback,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
