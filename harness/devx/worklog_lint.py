"""§10 is a field only if a machine can read it: one block, a row per tool considered, seven values.

**Why this exists.** The 30-lane study (`evidence/study/STUDY.md` §Q2) found **124 skip rows in 15
of
30 logs** and **14 of 30 recording nothing** — so the field that is supposed to tell a bad tool from
an invisible one was absent from half the corpus and, where present, hand-tallied. Three lanes also
invented values (`not_used`, `not_run`, `not_present`) inside one night, which grew the enum from
four to seven: an invented value is a report that the vocabulary was too small, not sloppiness.

**The rule this checks** (the work-log page's §10): a lane work log carries a `## 10` / `§10` /
`Tools I did not use` block, and every row in it names **one tool** and **one value from the
seven**. Red when the block is missing (it names the file), when a value is outside the enum (it
prints the allowed set), when a row names no tool, and when the block has neither a row nor one
line `none needed: <why>`. There is no mandatory per-tool list: the five-verb template made 216
`not_known`/`not_used` rows a lane had to write to say nothing (retired 18 Dec, lane
`recon-verbs-debloat-1`), so a log names the tools it considered and nobody guessed the rest.

**History is a record, not a defect.** The 37 logs frozen as historical at 2026-12-14T15:53 would
fail
today's rule **32 times** — 18 have no block at all and 14 of the 19 blocks miss a kit verb.
Rewriting
them would make the corpus a lie about the night it measured, so they are excused by **a pinned
list**,
`worklog_baseline.txt` (`--write-baseline` freezes it). Chosen over an mtime cutoff because a list
is
auditable later and an mtime is not: after 40 more logs arrive, "19 of 37 had a block" is still
checkable
from the file, while a `cp`/`rsync` that resets mtimes silently forgives a new log. A listed log
that no
longer exists is exit 2 — a skip list that drifts is how a stale rule hides.

**Enforced means tracked, and that is §71, not a preference.** The gitignored corpus
(`harness-local/agent-workflow/records/worklogs/lanes/`) is a **copy**: every worktree carries its
own
and nothing about it is reviewable, committable or even present in a clean checkout. Enforcing it
made
the answer depend on which copy you ran — measured at the base: the lane worktree reported **19 §10
reds** over 20 corpus logs while a clean checkout has no corpus at all. So the rule divides by what
a
reader can act on: the **tracked** `evidence/worklogs/lanes/*.md` are enforced (a red there is one
author, one commit away from fixed), and the corpus is **counted and report-only**, which is what
the
pinned lists already said about most of it. A lane whose log is only in the invisible copy is not
punished; the fix for it is the fix §71 asks for — commit the log.

**The second rule: a work log without `## LOG` is red, not thin** (LAW-QUEUE 68). The trial's
strict rung read `## LOG` in **0 of 10** work logs, and every timestamp that survived was `null` —
so the pre-registered rung came out empty and the arm scored 0 of 8 where the control scored 4 of
16. Two causes, both ours: recent briefs stopped asking for the block, and a lane could satisfy
"evidence" by touching a file and never notice the rung it starved. So the block is now a red, and
the red's fix is one command: `make lane-start LANE=<lane>`, run **first**, writes the header and
an opening row whose `t` is a clock reading (`"stamp": "observed"`). A row that says `observed`
and carries `"t": null` is the failure this rule exists for — a remembered stamp wearing an
observation's label — and it is red too. `stamp: none` is the honest value for a row nobody
stamped, and it is why a lane that never ran `lane-start` cannot pass by quietly adding rows.

**Two rules, two pinned lists.** The LOG rule is new, so its history is "every log that existed
when it landed" (`worklog_log_baseline.txt`), frozen by the same `--write-baseline` mechanism and
for the same reason: a list is auditable later and an mtime is not. It is a **separate** file from
`worklog_baseline.txt` on purpose — re-freezing that one to swallow the LOG rule's history would
also have swallowed the 19 §10 reds it currently reports, and a rule that hides another rule's
red is worse than no rule.

**`--summary`** is the other half: the per-verb roll-up the beta report reads — `verb → {not_known,
not_needed, blocked, wrong_shape, …}` — computed from the logs rather than hand-copied. The
hand-copied version in `STUDY.md` §Q2 already disagrees with its own dataset for `make find`
(12 vs 14 `not_needed`), which is the argument for this flag.

Tier: **harness** — `PLACEMENT.md` test 1 says a developer with no agents never writes a lane work
log, so this is **not** a `scripts/` file and no product gate imports it. It **is** reachable as one
make target, `make log-lint`, and has one declared non-gate in the census: §71's finding is that
tooling only a private worktree can run is unreviewable *and unmeasured*, so the runner is the point
—
a lane, CI and the trial call the same command, and the census row says out loud that it is not a
gate.

**Reproducibility is the contract** (§71): run from a worktree with no `harness-local/` at all, the
enforced set is the tracked logs and the answer is the same as in the clone. Paths are found from
this
module's position (`repo_root()`), never from the corpus; an absent corpus is a printed state, not
exit 2.

Exit: 0 every enforced log passes; 1 an enforced log is red (named, with the fix); 2 measured
nothing (no logs anywhere) or the §10 baseline drifted.
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys

from worklog_log import LOG_BASELINE, log_body, log_defects, log_rows

#: The seven. Four were the template's, three were invented by lanes and are now legal: `not_used`
#: (the verb existed, I chose another), `not_run` (not applicable to this work), `not_present` (the
#: target is not on my base). Order is the template's, so a red prints them as the standard does.
ENUM = (
    "not_known",
    "not_needed",
    "blocked",
    "wrong_shape",
    "not_used",
    "not_run",
    "not_present",
)
ENUM_LINE = " | ".join(ENUM)

#: The kit verbs this module's summary groups: the standard's HEAD.md four (`make find` retired
#: 18 Dec). A §10 owes them no row — it owes only the tools the lane itself considered.
KIT = {
    "make explain": re.compile(r"\bmake\s+explain\b"),
    "make cost": re.compile(r"\bmake\s+cost\b"),
    "make verdict": re.compile(r"\bmake\s+verdict\b"),
    "make lanes": re.compile(r"\bmake\s+lanes\b"),
}

_TOKENS = re.compile(r"\b(" + "|".join(ENUM) + r")\b")
#: A value-shaped token outside the enum: `not_found` (real: 1 lane), `not_usedd`, `wrong-size`.
_VALUE_SHAPED = re.compile(r"^(not[_ -][a-z_]+|wrong[-_][a-z_]+|n/?a|unknown|none|partly)$")
_HEADING = re.compile(r"^(#{1,6})\s*(.*)$")
_MAKE_VERB = re.compile(r"\bmake\s+([a-z][a-z0-9_-]*)")
_BARE_VERB = re.compile(r"\b(verify-fast|verify-full|static_delta|check_sizes)\b")
_BULLET = re.compile(r"^\s*[-*+] |^\s*\|")
#: One line that stands for the rows: `none needed: <why>`, and the markdown around it is not the
#: reason. A colon, dash or em dash joins the claim to its why; `none needed` alone has no why.
_NONE_NEEDED = re.compile(r"\bnone\s+needed\b\s*[:\u2014\u2013-]\s*\S", re.IGNORECASE)
_MARKUP = re.compile(r"[*`_]")


def _says_none_needed(line: str) -> bool:
    """Whether one line is `none needed: <why>`, with any markdown emphasis taken off."""
    return bool(_NONE_NEEDED.search(_MARKUP.sub("", line)))


#: A marked token: what a row points at. Verbs and values are written in code or bold.
_CODE = re.compile(r"`([^`]+)`")
_BOLD = re.compile(r"\*\*([^*]+)\*\*")
#: English that follows "make" in a sentence (“no make target on any branch”) and is never a target.
_NOT_A_TARGET = {
    "a",
    "an",
    "it",
    "me",
    "my",
    "sure",
    "target",
    "targets",
    "that",
    "the",
    "them",
    "this",
    "us",
    "you",
}

#: The three spellings the work-log page's §10 allows, plus the numbering the corpus actually uses.
#: A heading that merely mentions the word "tools" or sits at number 10 is not the block: 1 log
#: writes `## 10. What I could not establish`, and calling that §10 is the misleading match.
_S10_HEADING = re.compile(
    r"(did\s*n[o']t\s+use|tools\s+i\s+(skipped|did)|§\s*10|^10[.)]?\s*(§\s*10|tools))",
    re.IGNORECASE,
)


class Row:
    """One §10 entry: the verb, the value, and how many extra values the same entry mentions."""

    __slots__ = ("extra", "line", "value", "verb")

    def __init__(self, verb: str | None, value: str, line: int, extra: int = 0) -> None:
        self.verb = verb
        self.value = value
        self.line = line
        self.extra = extra

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Row({self.verb!r}, {self.value!r}, line={self.line})"


class Block:
    """The §10 section of one log: where it is, its rows, and every value-shaped token with no
    enum."""

    __slots__ = ("heading", "line", "none_needed", "rows", "unknown")

    def __init__(self, heading: str, line: int) -> None:
        self.heading = heading
        self.line = line
        self.rows: list[Row] = []
        self.unknown: list[tuple[str, int]] = []
        self.none_needed = False


def _block_lines(text: str) -> tuple[str, int, list[tuple[int, str]]] | None:
    """The heading, its line number, and the numbered lines it spans, or None when there is none."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = _HEADING.match(line)
        if not match:
            continue
        title = match.group(2).strip().strip("*").strip()
        if not _S10_HEADING.search(title):
            continue
        level = len(match.group(1))
        body: list[tuple[int, str]] = []
        for offset, following in enumerate(lines[index + 1 :], start=index + 2):
            deeper = _HEADING.match(following)
            if deeper and len(deeper.group(1)) <= level:
                break
            body.append((offset, following))
        return title, index + 1, body
    return None


def _entries(lines: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    """Group a block into entries: a bullet or table row starts one, an indented line continues it.

    A class token may sit on the entry's second line and its verb on the first (the study's
    "line-pair"), so an entry is the unit — never a single line.
    """
    entries: list[list[tuple[int, str]]] = []
    for number, line in lines:
        if not line.strip():
            continue
        new = _BULLET.match(line) or not line[:1].isspace() or not entries
        if new:
            entries.append([(number, line)])
        else:
            entries[-1].append((number, line))
    return entries


def _marked(line: str) -> list[str]:
    """The code spans and bold spans of a line, in order: where a row puts its verb and its value.

    Two passes, merged by position: a bold span that contains code spans is dropped, because
    `**`timeout` / `gtimeout`**` is two verbs and one non-overlapping scan would read it as one.
    """
    spans = [(found.start(), found.group(1)) for found in _CODE.finditer(line)]
    spans += [
        (found.start(), found.group(1))
        for found in _BOLD.finditer(line)
        if "`" not in found.group(1)
    ]
    return [text.strip().strip("`* ") for _, text in sorted(spans)]


def _verb(text: str) -> str | None:
    """The command this entry names, normalised to `make <target>` where it is a make target.

    A marked span first: the corpus writes verbs as `make cost` or **`make who`**, and the prose
    around them says “no make target on any branch” — an unmarked `make <word>` is a sentence, not
    a verb. The fallback keeps bare tool names (`timeout`, `rg`, `verify-fast`) readable as verbs.
    """
    for span in _marked(text):
        make = _MAKE_VERB.search(span)
        if make and make.group(1) not in _NOT_A_TARGET:
            return "make " + make.group(1)
        if re.fullmatch(r"[\w./-]+", span) and span not in ENUM:
            return span
    flat = text.replace("`", " ").replace("**", " ")
    for make in _MAKE_VERB.finditer(flat):
        if make.group(1) not in _NOT_A_TARGET:
            return "make " + make.group(1)
    bare = _BARE_VERB.search(flat)
    return bare.group(1) if bare else None


def _value_candidates(entry: list[tuple[int, str]], verb: str | None) -> list[tuple[str, int]]:
    """Value-shaped marked tokens in the value slot: after the verb, or at the head of a row.

    Only the first marked token after the verb is a candidate — a row names one class, and the
    paths that follow it are evidence, not values.
    """
    found: list[tuple[str, int]] = []
    for number, line in entry:
        for span in _marked(line):
            if verb and verb in span:
                continue
            if span in ENUM:
                return found
            if _VALUE_SHAPED.match(span):
                found.append((span, number))
    return found


def parse(text: str) -> Block | None:
    """The §10 block of one log, or None when the log has no such heading."""
    located = _block_lines(text)
    if located is None:
        return None
    title, heading_line, body = located
    block = Block(title, heading_line)
    block.none_needed = any(_says_none_needed(line) for _, line in body)
    for entry in _entries(body):
        verb = _verb("\n".join(line for _, line in entry))
        block.unknown.extend(_value_candidates(entry, verb))
        found = [(number, m.group(1)) for number, line in entry for m in _TOKENS.finditer(line)]
        if not found:
            continue
        # The lane's value is the first one it writes: "not_needed for static_delta; would have been
        # not_known for …" is one row, and counting the counterfactual as a second row would put a
        # word in the lane's mouth — and not_known is the number a docs decision is made on.
        number, value = found[0]
        block.rows.append(Row(verb, value, number, len(found) - 1))
    return block


def defects(block: Block | None) -> list[str]:
    """Every way one log fails the rule. Empty means it says which verbs it skipped and why."""
    if block is None:
        return [
            "no §10 block — add `## 10. Tools I did not use, and why` with a row per tool you "
            f"considered (or one line `none needed: <why>`), each row ending in one of: {ENUM_LINE}"
        ]
    problems: list[str] = []
    if block.unknown:
        named = ", ".join(sorted({value for value, _ in block.unknown}))
        problems.append(
            f"§10 line {block.unknown[0][1]}: `{named}` is not a value; allowed: {ENUM_LINE}"
        )
    if not block.rows and not block.none_needed:
        problems.append(
            f"§10 (line {block.line}) has a heading and no row with a value — name the tools you "
            f"considered, or write `none needed: <why>`; values allowed: {ENUM_LINE}"
        )
    for row in block.rows:
        if row.verb is None:
            problems.append(f"§10 line {row.line}: `{row.value}` names no verb")
    return problems


def read_logs(root: pathlib.Path) -> dict[str, str]:
    """The **corpus**: lane work logs under `<agent-workflow>/evidence/worklogs/lanes/`.

    Gitignored and per-worktree: report-only, never enforced (see the module docstring). Absent in a
    clean checkout, which is a state this tool prints rather than a failure.
    """
    lanes = root / "evidence" / "worklogs" / "lanes"
    return {p.stem: p.read_text(errors="replace") for p in sorted(lanes.glob("*.md"))}


def read_lane_logs(repo: pathlib.Path) -> dict[str, str]:
    """The **tracked** lane logs, `<repo>/evidence/worklogs/lanes/` — the enforced set.

    The corpus above is gitignored history and lives in the clone's `harness-local/`; the logs a
    lane writes and commits live in the repo, and WORKLOG.md names that path. **Only these are
    enforced** (§71): a red here has an author and a commit, and the answer does not change with
    which worktree's copy of the corpus you happen to have.
    """
    lanes = repo / "evidence" / "worklogs" / "lanes"
    return {p.stem: p.read_text(errors="replace") for p in sorted(lanes.glob("*.md"))}


def read_baseline(path: pathlib.Path) -> list[str] | None:
    """The pinned historical set, or None when the file is absent.

    Lines are stems or `<stem>.md`; `#` starts a comment. Blank and comment lines are ignored so the
    file can carry the date it was frozen and the count it held.
    """
    if not path.exists():
        return None
    names: list[str] = []
    for line in path.read_text().splitlines():
        entry = line.split("#", 1)[0].strip()
        if entry:
            names.append(entry[:-3] if entry.endswith(".md") else entry)
    return names


def write_baseline(
    path: pathlib.Path, names: list[str], stamp: str, rule: str = "the §10 rule"
) -> None:
    head = (
        f"# Lane work logs that predate {rule} (tools/worklog_lint.py). Report-only: a record of\n"
        "# the night they describe, never rewritten. New logs are NOT added here — that is the\n"
        "# rule.\n"
        f"# frozen {stamp} · {len(names)} logs\n"
    )
    path.write_text(head + "".join(f"{name}\n" for name in sorted(names)))


def summary(logs: dict[str, str]) -> int:
    """The per-verb roll-up: `verb → {value: count}` over every log that has a §10 block."""
    counts: collections.Counter[tuple[str, str]] = collections.Counter()
    extras = orphans = blocks = rowws = 0
    unknown: collections.Counter[str] = collections.Counter()
    for text in logs.values():
        block = parse(text)
        if block is None:
            continue
        blocks += 1
        for value, _ in block.unknown:
            unknown[value] += 1
        for row in block.rows:
            key = row.verb or "(no verb named)"
            counts[(key, row.value)] += 1
            extras += row.extra
            rowws += 1
            orphans += row.verb is None
    if not rowws:
        print("measured nothing: no §10 rows in any log")
        return 2
    verbs = sorted({verb for verb, _ in counts}, key=lambda v: (v not in KIT, v))
    width = max(len(v) for v in verbs) + 2
    header = (
        "verb".ljust(width) + "".join(value[:11].rjust(12) for value in ENUM) + "total".rjust(7)
    )
    print(header)
    print("-" * len(header))
    for verb in verbs:
        cells = "".join(str(counts[(verb, value)] or "").rjust(12) for value in ENUM)
        print(f"{verb.ljust(width)}{cells}{str(sum(counts[(verb, v)] for v in ENUM)).rjust(7)}")
    print("-" * len(header))
    totals = "".join(str(sum(counts[(v, value)] for v in verbs)).rjust(12) for value in ENUM)
    print(f"{'all verbs'.ljust(width)}{totals}{str(rowws).rjust(7)}")
    kit_total = sum(counts[(verb, value)] for verb in KIT for value in ENUM)
    print(
        f"\n{rowws} rows in {blocks} of {len(logs)} logs · kit verbs {kit_total} rows · "
        f"{orphans} naming no verb · {extras} extra value(s) on a line, not counted"
    )
    if unknown:
        print("outside the seven: " + ", ".join(f"{value} x{n}" for value, n in unknown.items()))
    return 0


def repo_root(start: pathlib.Path | None = None) -> pathlib.Path:
    """The checkout this module is in: the nearest parent with a `Makefile` and a `harness/` dir.

    §71's contract is that the answer does not depend on which directory you run from, so the
    tracked
    tree is found from the module's own position and never from the corpus (a clean worktree has no
    corpus). `--repo` overrides it; a scratch fixture that lives nowhere near a checkout falls back
    to the module's grandparent and finds no logs, which is the empty-set state it means.
    """
    here = (start or pathlib.Path(__file__)).resolve().parent
    for parent in (here, *here.parents):
        if (parent / "Makefile").is_file() and (parent / "harness").is_dir():
            return parent
    return here.parent.parent


#: The pinned §10 history, beside this module: tracked, so the list and its diff are reviewable.
BASELINE = pathlib.Path(__file__).parent / "worklog_baseline.txt"


def main(argv: list[str] | None = None, root: pathlib.Path | None = None) -> int:
    """The check. `root` is the corpus (`<agent-workflow>`); the enforced tree is `--repo`'s."""
    checkout = repo_root(root)
    corpus = root if root is not None else checkout / "harness-local" / "agent-workflow"
    parser = argparse.ArgumentParser(
        prog="worklog_lint.py",
        description="Check lane work logs for the §10 tools-skipped block (harness tier).",
    )
    parser.add_argument(
        "--summary", action="store_true", help="per-verb roll-up instead of the check"
    )
    parser.add_argument("--baseline", type=pathlib.Path, help="the pinned historical set to excise")
    parser.add_argument(
        "--write-baseline", action="store_true", help="freeze today's set, then exit"
    )
    parser.add_argument("--stamp", default="", help="the date to write into a frozen baseline")
    parser.add_argument(
        "--write-log-baseline",
        action="store_true",
        help="freeze today's set for the `## LOG` rule, then exit",
    )
    parser.add_argument(
        "--repo", type=pathlib.Path, help="the checkout whose evidence/worklogs/lanes/ to read"
    )
    parser.add_argument("--verbose", action="store_true", help="a line per log, excused or not")
    args = parser.parse_args(argv)
    if args.repo is not None:
        checkout = args.repo

    logs = read_logs(corpus)
    lane_logs = read_lane_logs(checkout)
    every = {**logs, **lane_logs}
    if not every:
        print(
            f"measured nothing: no logs under {corpus / 'evidence' / 'worklogs' / 'lanes'} "
            f"and none under {checkout / 'evidence' / 'worklogs' / 'lanes'}"
        )
        return 2
    baseline_path = args.baseline or BASELINE

    if args.write_log_baseline:
        print(f"# {len(every)} logs ({len(logs)} in the corpus, {len(lane_logs)} tracked)")
        print("LOG_BASELINE: tuple[str, ...] = (")
        for name in sorted(every):
            print(f'    "{name}",')
        print(")")
        return 0

    if args.write_baseline:
        write_baseline(baseline_path, list(logs), args.stamp or "unstamped")
        print(f"froze {len(logs)} historical logs into {baseline_path}")
        return 0

    if args.summary:
        return summary(logs)

    historical = read_baseline(baseline_path)
    if historical is None:
        print(
            f"measured nothing about history: {baseline_path} is absent — "
            f"run `--write-baseline --stamp YYYY-MM-DD` once, on a corpus you accept as historical"
        )
        return 2
    # A drifted skip list is checkable only against the trees this checkout has: a pinned name is
    # live if **either** tree has it (the §10 list above, and its dated tracked block, name both
    # kinds), and with no `harness-local/` at all (§71) every corpus name is unknowable here rather
    # than gone — so the guard runs where it can be measured and never invents a red where it
    # cannot.
    vanished = sorted(set(historical) - set(every))
    if logs and vanished:
        print(
            f"the baseline names {len(vanished)} log(s) that are gone ({', '.join(vanished[:5])}): "
            "a skip list that drifts hides a stale rule"
        )
        return 2

    blocks = [(name, parse(text)) for name, text in every.items()]
    with_block = sum(1 for _, block in blocks if block is not None)
    unknown = [
        (name, value, line) for name, block in blocks if block for value, line in block.unknown
    ]
    print(f"§10: {with_block} of {len(every)} have a block · {len(unknown)} use an unknown value")
    if unknown:
        tally = collections.Counter(value for _, value, _ in unknown)
        where = ", ".join(f"{name}:{line}" for name, _, line in unknown)
        named = ", ".join(f"{value} x{count}" for value, count in tally.items())
        print(
            f"unknown values (excused or not, because the vocabulary is the finding): "
            f"{named} at {where}"
        )

    protected = set(historical)
    #: The enforced set: **tracked** and not pinned. Nothing in a gitignored copy is enforced,
    #: so the
    #: answer is the same in the clone and in a worktree that never received one (§71).
    enforced = [
        (name, block) for name, block in blocks if name in lane_logs and name not in protected
    ]
    reds = 0
    red_names: list[str] = []
    for name, block in blocks:
        problems = defects(block)
        excused = name not in lane_logs or name in protected
        if problems and not excused:
            reds += 1
            red_names.append(f"{name}.md")
            for problem in problems:
                print(f"{name}.md: {problem}")
        elif problems and args.verbose:
            rows = len(block.rows) if block else 0
            print(
                f"{name}.md: {rows} row(s) · report-only (predates the rule or untracked) · "
                f"{len(problems)} defect(s)"
            )

    covered = sum(
        1
        for _, block in blocks
        if block and not [v for v in KIT if v not in {r.verb for r in block.rows}]
    )
    print(
        f"kit-verb coverage: {covered} of {with_block} blocks name all {len(KIT)} · "
        f"history: {len(protected)} logs in {baseline_path.name} are report-only · "
        f"corpus: {len(logs)} log(s) report-only (gitignored, per-worktree) · "
        f"enforced: {len(enforced)} tracked log(s), {reds} red"
        # The red count is a number; a reader who wants to fix one needs the file. Every other
        # line of this census names its log, so the summary line that names none was the one
        # place a reviewer had to re-run with `--verbose` to learn what "1 red" was.
        + (f" ({', '.join(sorted(red_names))})" if red_names else "")
        + (f" · {len(vanished)} pinned name(s) not in this checkout" if vanished else "")
    )

    log_historical = list(LOG_BASELINE)
    if not log_historical:
        print(
            "measured nothing about history: LOG_BASELINE is empty — run `--write-log-baseline` "
            "once, on the logs you accept as historical, and paste the block"
        )
        return 2
    if logs and (log_gone := sorted(set(log_historical) - set(every))):
        print(
            f"the LOG baseline names {len(log_gone)} log(s) that are gone "
            f"({', '.join(log_gone[:5])}): a skip list that drifts hides a stale rule"
        )
        return 2

    log_protected = set(log_historical)
    log_enforced = [name for name in lane_logs if name not in log_protected]
    log_reds = 0
    log_red_names: list[str] = []
    opened = 0
    observed = 0
    opening_only = 0
    for name, text in every.items():
        located = log_body(text)
        if located is not None:
            opened += 1
            head = [row for row in log_rows(located[0]) if isinstance(row, dict)]
            # "Only the opening row" means the one row *is* `lane start`; a block whose single row
            # is a command is missing its opening row instead, and the rule reds it for that.
            if len(head) == 1 and head[0].get("why") == "lane start":
                opening_only += 1
        body, _ = located if located is not None else ("", 0)
        if any(
            isinstance(row, dict) and row.get("stamp") == "observed" and row.get("t")
            for row in log_rows(body)
        ):
            observed += 1
        problems = log_defects(text)
        if problems and name in log_enforced:
            log_reds += 1
            log_red_names.append(f"{name}.md")
            for problem in problems:
                print(f"{name}.md: {problem}")
        elif problems and args.verbose:
            print(
                f"{name}.md: LOG report-only (predates the rule or untracked) · "
                f"{len(problems)} defect(s)"
            )
    print(
        f"LOG: {opened} of {len(every)} logs have the block · {observed} carry a clock reading · "
        f"{opening_only} of {opened} blocks carry only the opening row · "
        f"history: {len(log_protected)} report-only · corpus: {len(logs)} report-only · "
        f"enforced: {len(log_enforced)} tracked log(s), {log_reds} red"
        + (f" ({', '.join(sorted(log_red_names))})" if log_red_names else "")
    )
    return 1 if reds or log_reds else 0


if __name__ == "__main__":
    sys.exit(main())
