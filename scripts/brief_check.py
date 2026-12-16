#!/usr/bin/env python
"""`make brief-check BRIEF=<path>`: a premise row's command is a claim, so run it.

Six of nine briefs in one night carried a false premise and four of those **hid work**: a fix
re-derived after it had landed 12 h earlier, "25/26 guards bit" hiding two unmeasurable gates,
`(ok, red read)` standing in for three STALE certificates, a dedupe key `(ts,cmd,sha,lane)` that
collapses six real runs. The brief `evidence/reviews/process.md` sec 1 asked for was the order --
*"Refusal: ABSENT per named target or path. Invoker: the lane, as its second command."* -- so the
order is this file: every verifiable premise row is answered by the tree **before** the lane reads
four files, and an unanswerable row is a refusal rather than a paragraph nobody rechecks.

**The form.** Not a second format: the plain table the manager already writes --

    | premise | command |
    |---|---|
    the lake is read from one place | `harness/bin/tdt_test_visibility/home.py::shared_checkout`
    `sabotage` reports `25/26` guards bit | `uv run python scripts/sabotage.py`

-- where a row is **verifiable** when its command cell is exactly one backticked span (`\\|` is
markdown's escaped pipe; the reader unescapes it) and that span is one of four shapes:

| shape  | command cell | assertion | success | refusal |
|--------|--------------|-----------|---------|---------|
| target | `make explain` | `explain` is a rule in the Makefile | `RESOLVES` | `ABSENT` |
| path   | `scripts/facts.py` | the path exists | `RESOLVES` | `ABSENT` |
| symbol | `scripts/impact.py::select` | the path **defines** the name | `RESOLVES` | `ABSENT` |
| count  | a command, plus a backticked number in the premise | prints it | `OK` | `DRIFTED` |

**`RESOLVES`, not `OK`, for the three name shapes.** A status word that reads as success is how
this repository paid for the premise twice: a lane greps `^OK`, `| grep OK` or checks `$rc`, and a
qualifier (`OK(name)`) is still an `OK` to all three. So a distinct token, and the summary counts it
apart -- `1 resolve on a name, 0 green on a printed number` -- which means the sweep line answers
"how many briefs actually compared a number" without anyone reading a sentence.

The symbol row parses Python with `ast`, so a mention in a comment or a string is not a
definition. The count row compares after dropping whitespace and thousands separators, so
`16 660` matches `16660`, and a command that fails is `ABSENT` with its code rather than
`DRIFTED`: a command that did not run proved nothing either way.

Anything else -- a prose cell, two backticked spans, `same command`, a bare `pytest` -- is not
checked and is counted once in the summary. The mark is therefore the backtick pair plus the
number: nothing new to learn, and a manager who writes `None` instead of a command says so by
accident rather than by rule.

A green names the *shape* it proved **and the summary counts the two strengths separately** --
`1 green on a name resolving, 0 on a printed number` -- because they are not the same claim: a
`target` row proves a name resolves; it never proves what the command prints. The premise of
2026-12-14, "the wall page prints the red honestly, `(ok, red read)`", is a `count` row or a test
and **never a `target` row**: `make tip-audit` existed and printed `45/45 · 0 red` while the page
carried four `(STALE,` lines, so a `target` row read `OK` over a premise that had drifted. A
behavioural premise has no cheap row; write the count you mean or accept a red from a test.

**Exit:** 0 every verifiable row is `OK`; 1 any row is `ABSENT` or `DRIFTED`, named with its
command and exit code; 2 nothing was verifiable -- no `| premise | command |` table at all, or a
table whose rows are all prose. The last one matters as much as the first: a brief with no
premises is the defect this tool exists for, and a green over an empty set is how the register
reached five rows and no gate. `BRIEF=` empty sweeps the active set and reports the count.

**What it cannot express** (state it, do not let a green imply it): a *negative* premise -- "this
does not exist yet", the `already_exists` class where a lane re-derives a fix that landed 12 h
earlier -- because every shape below proves a name **resolves**, so the lane must invert it in the
premise (`the fix is at <path>`, checked as a path row) rather than assert the absence; a count
whose number is *inside* a sentence the command never prints, or one that is true and *incomplete*
(`25/26` guard bit, and two gates that cannot be measured at all -- the number matches, the
premise still misleads); an ordering or an absence-in-search (`grep` finds nothing, which an empty
result and a broken search print alike); a premise about behaviour ("the wall page prints the red
honestly, `(ok, red read)`" over three STALE certificates), which a `target` row does not touch and
only a test can answer; a number that happens to appear as a substring (`25/26` is matched inside
`125/260`); and anything the command cannot be run for without a network, a browser or a lane's
uncommitted work -- a timeout is `ABSENT` on purpose, because an unmeasured gate must never read
`OK`. Four of the six false premises of 2026-12-14 are in this list, and saying so is the point:
the shapes cover the *mechanical* class (44 of 55 instances in `evidence/facts.jsonl`'s study), not
the semantic one.

`scripts/facts.py` is the other half and a different job: it generates `evidence/facts.jsonl`
from seeds over the whole tree, and `briefs/lint.py` calls its `--lint` to warn when a brief
quotes a path a fact owns. This file checks **one brief's own rows**, and it runs the row's own
command. Same word (premise), one home each.

**Read the tool's own line, not `make`'s `$?`.** `make` reports 2 for *any* failed recipe, so 1
(refused) and 2 (nothing verifiable) are the same number at the `make` surface -- a caller scripted
`[ $rc -eq 1 ]` would read a prose table as *not refused*. So the last line the tool prints is
`brief-check: exit <code> -- <the two strengths> -- <refused>, <prose>`, and that is where the code
is read, the same idiom `make denominator` uses.

Not `make briefs-lint`: that is the linter over every brief's markers and claims (and its own skip
list reds at `870136f90`: it still names `HEAD.md` and six other files that moved to
`docs/harness/`). This is one brief's premises, as the lane's second command.
"""

from __future__ import annotations

import ast
import os
import re
import sys
from pathlib import Path

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from typing import NamedTuple

#: Two columns, the header the manager writes. A table with another header is not a premise table.
HEADER = ("premise", "command")
#: The statuses. Four, and the fourth is the point: `RESOLVES` is a *success* that a careless
#: consumer cannot mistake for a pass, because a lane greps `^OK` or `| grep OK` and a new token is
#: the only version that grep misses. A name resolving is not the same claim as a printed number.
#: There is no fifth: a `SKIPPED` status would let an unmeasured row read as fine, so a row the
#: tool cannot run is counted as prose and the brief refuses at exit 2 instead.
OK, RESOLVES, ABSENT, DRIFTED = "OK", "RESOLVES", "ABSENT", "DRIFTED"
#: The suffix a resolving row carries, so the line says its own limit where it is read.
_RESOLVING = "— a name resolving, not what it prints"


class Outcome(NamedTuple):
    """What one brief measured: the exit code, the line for the colophon, and the two strengths."""

    code: int
    summary: str
    named: int = 0
    printed: int = 0
    refused: int = 0
    prose: int = 0


#: A row whose command cannot finish in this long is refused, not passed. Override per run.
TIMEOUT = float(os.environ.get("BRIEF_CHECK_TIMEOUT", "30"))
#: Source suffixes that make a single bare token a path rather than a word.
PATH_SUFFIXES = (".py", ".md", ".toml", ".json", ".jsonl", ".sh", ".ts", ".svelte", ".yml", ".yaml")
#: `path::symbol`, the shape the briefs already use for a function claim.
SYMBOL = re.compile(r"(?P<path>[A-Za-z0-9_][\w./+-]*)::(?P<symbol>[A-Za-z_][\w.]*)")
#: One repository-relative token: no spaces, no shell metacharacter.
TOKEN = re.compile(r"[A-Za-z0-9_][\w./+-]*")
#: A target and nothing else: `make explain`. Arguments need a base, which is a lane's job.
TARGET = re.compile(r"make\s+(?P<target>[A-Za-z0-9_.-]+)")
#: A number a premise asserts, backticked: `25/26`, `16 660`, `503/503`.
NUMBER = re.compile(r"`\s*(\d[\d\s,/._]*\d|\d)\s*`")
#: `| premise | command |` with markdown's escaped pipe, which a command cell needs for `| wc -c`.
CELL = re.compile(r"(?<!\\)\|")


def cells(line: str) -> list[str]:
    """The cells of one markdown table row, pipes unescaped, empty edge cells dropped."""
    parts = [part.replace("\\|", "|").strip() for part in CELL.split(line)]
    while parts and not parts[0]:
        parts.pop(0)
    while parts and not parts[-1]:
        parts.pop()
    return parts


def rows(text: str) -> list[tuple[int, str, str]] | None:
    """`(line number, premise, command)` per table row, or None when there is no premise table."""
    lines = text.splitlines()
    fenced = False
    start = None
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        found = cells(line)
        if len(found) >= 2 and (found[0].lower(), found[1].lower()) == HEADER:
            start = index
            break
    if start is None:
        return None
    table: list[tuple[int, str, str]] = []
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if not line.strip() or line.lstrip().startswith(("#", "```")):
            break
        found = cells(line)
        if all(set(cell) <= set("-: ") and cell for cell in found):  # |---|---|
            continue
        if len(found) == 2:
            table.append((index + 1, found[0], found[1]))
        elif found:
            table.append((index + 1, " ".join(found[:-1]), found[-1]))
    return table


def _one_span(command: str) -> str | None:
    """The single backticked command in a cell, or None when the cell is prose or has several."""
    match = re.fullmatch(r"`([^`]+)`", command.strip())
    return match.group(1).strip() if match else None


def _targets(root: Path) -> set[str]:
    """Every rule name in the root Makefile and the `*.mk` files beside it."""
    names: set[str] = set()
    for name in ["Makefile", *sorted(p.name for p in root.glob("*.mk"))]:
        path = root / name
        if not path.exists():
            continue
        for line in path.read_text(errors="replace").splitlines():
            match = re.match(r"^([A-Za-z0-9_.-]+)\s*::?(?!=)", line)
            if match:
                names.add(match.group(1))
    return names


def _binds(node: ast.AST, head: str) -> bool:
    """Does this node *bind* `head`? A read of the name is not a definition of it."""
    if isinstance(node, ast.Name):
        return isinstance(node.ctx, ast.Store) and node.id == head
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name == head
    if isinstance(node, ast.alias):
        return (node.asname or node.name.split(".")[0]) == head
    return False


def _defines(path: Path, symbol: str) -> bool:
    """Does `path` **define** `symbol`? A comment, a string or a read of it does not count."""
    if path.suffix == ".py":
        try:
            tree = ast.parse(path.read_text(errors="replace"))
        except SyntaxError:
            return False
        head = symbol.partition(".")[0]
        return any(_binds(node, head) for node in ast.walk(tree))
    text = path.read_text(errors="replace") if path.is_file() else ""
    escaped = re.escape(symbol.split(".")[-1])
    return bool(re.search(rf"^\s*(?:\[)?{escaped}\s*(?:[:=\]]|:)", text, re.MULTILINE))


def _flat(text: str) -> str:
    """A number and an output compared without the separators a desk varies: `16 660` == `16660`."""
    return re.sub(r"[\s,_]", "", text)


def check(root: Path, premise: str, command: str) -> tuple[str, str, str, str | None]:
    """`(status, shape, detail, exit code)` for one row. Never `OK` for something not measured."""
    span = _one_span(command)
    if span is None:
        return "", "", "not a single backticked command", None
    target = TARGET.fullmatch(span)
    if target:
        name = target.group("target")
        if name in _targets(root):
            return RESOLVES, "target", f"make {name} {_RESOLVING}", None
        return ABSENT, "target", f"make {name} (no such rule in the Makefile)", None
    symbol = SYMBOL.fullmatch(span)
    if symbol:
        path = root / symbol.group("path")
        if not path.exists():
            return ABSENT, "symbol", f"{symbol.group('path')} is not there", None
        if _defines(path, symbol.group("symbol")):
            return RESOLVES, "symbol", f"{span} {_RESOLVING}", None
        return (
            ABSENT,
            "symbol",
            f"{symbol.group('path')} does not define {symbol.group('symbol')}",
            None,
        )
    if TOKEN.fullmatch(span) and ("/" in span or span.endswith(PATH_SUFFIXES)):
        if (root / span).exists():
            return RESOLVES, "path", f"{span} {_RESOLVING}", None
        return ABSENT, "path", f"{span} is not there", None
    stated = NUMBER.search(premise)
    if not stated:
        return "", "", "a command with no backticked number to check", None
    expected = stated.group(1)
    # One runner under `scripts/` (harness/tests/test_primitive_duplication.py): a premise is a shell line,
    # so it goes through `sh -c` with the wrapper that owns argv, cwd, timeout and capture. That wrapper
    # reports a timeout and a child that never started as *codes*, never as exceptions.
    done = proc.run(["sh", "-c", span], cwd=root, timeout=TIMEOUT)
    if done.code == proc.TIMEOUT:
        return ABSENT, "count", f"{span} (no output in {TIMEOUT:.0f}s)", None
    output = _flat(done.stdout + done.stderr)
    if done.code != 0:
        return ABSENT, "count", f"{span} (exit {done.code})", done.code
    if _flat(expected) in output:
        return OK, "count", f"{span} printed {expected}", done.code
    return DRIFTED, "count", f"{span} (exit 0, output lacks {expected})", done.code


def _root(start: Path) -> Path:
    """The nearest checkout above this file, so the check runs where the lane does."""
    for parent in start.resolve().parents:
        if (parent / "Makefile").exists():
            return parent
    return Path.cwd()


def report(brief: Path, root: Path, banner: bool = False) -> Outcome:
    """Print one bounded line per verifiable row; return `(exit code, one-line summary)`.

    The summary splits the greens by **strength**, because they are not the same claim: a `target`,
    `path` or `symbol` row proves a name resolves, and a `count` row proves the command prints the
    number the premise asserts. `errors-view.md` row 13 is the case that made the split necessary --
    "the wall page prints the red honestly: `(ok, red read)`" read `OK` on 2026-12-15 while
    `make tip-audit` printed `45/45 · 0 red` and the page carried four `(STALE,` lines. The premise
    had drifted and the row could not see it, because a name resolving is all it ever asserted.

    `banner` prints the exit line the caller must read instead of `make`'s `$?`: `make` reports 2
    for any failed recipe, so 1 and 2 are one number at that surface.
    """
    table = rows(brief.read_text())
    if table is None:
        summary = "no `| premise | command |` table — a brief with no premises"
        if banner:
            print(f"brief-check: exit 2 — {summary}")
        return Outcome(2, f"{brief.name}: {summary}")
    named = printed = bad = skipped = 0
    lines: list[str] = []
    for number, premise, command in table:
        status, shape, detail, code = check(root, premise, command)
        if not status:
            skipped += 1
            continue
        bad += status in (ABSENT, DRIFTED)
        named += status == RESOLVES
        printed += status == OK
        exit_code = "-" if code is None else str(code)
        lines.append(f"{status:<8} row {number:<3} {shape:<6} exit {exit_code:<3} {detail}"[:160])
    for line in lines:
        print(line)
    measured = len(lines)
    counts = (
        f"{named} resolve on a name, {printed} green on a printed number"
        f" · {bad} refused, {skipped} prose"
    )
    if not measured:
        summary = f"{brief.name}: {counts} — nothing was measured, so this is not a pass"
        if banner:
            print(f"brief-check: exit 2 — {counts} · nothing was measured, so this is not a pass")
        return Outcome(2, summary, refused=bad, prose=skipped)
    code_wanted = 1 if bad else 0
    if banner:
        print(f"brief-check: exit {code_wanted} — {counts}")
    return Outcome(code_wanted, f"{brief.name}: {counts}", named, printed, bad, skipped)


def _briefs(root: Path) -> list[Path]:
    """The active set this checkout carries, however many that is (0 in a foreign worktree)."""
    directory = root / "harness-local/agent-workflow/briefs"
    return sorted(directory.glob("*.md")) if directory.is_dir() else []


def main(argv: list[str]) -> int:
    root = _root(Path(__file__).resolve().parent)
    target = argv[1] if len(argv) > 1 else ""
    if target:
        brief = Path(target).expanduser()
        if not brief.is_absolute():
            brief = (Path.cwd() / brief).resolve()
        if not brief.exists():
            print(
                f"brief-check: exit 2 — {target} is not there; a missing path is the first refusal"
            )
            return 2
        return report(brief, root, banner=True)[0]
    briefs = _briefs(root)
    if not briefs:
        print("brief-check: exit 2 — measured nothing: this checkout carries no briefs to check")
        return 2
    greens = refused = prose = silent = named = printed = resolved_only = numbered = 0
    for brief in briefs:
        if rows(brief.read_text()) is None:
            silent += 1  # in the count below, not once per file: 174 identical lines is noise
            continue
        outcome = report(brief, root)
        print(outcome.summary)
        greens += outcome.code == 0
        prose += outcome.code == 2
        refused += outcome.code == 1
        named += outcome.named
        printed += outcome.printed
        resolved_only += outcome.code == 0 and outcome.printed == 0
        numbered += outcome.printed > 0
    measured = len(briefs) - silent
    print(
        f"\n{len(briefs)} briefs: {greens} exit 0 — {resolved_only} on a name resolving only, "
        f"{numbered} with a number compared · {prose} table(s) of prose, {silent} with no table"
    )
    print(f"{measured} brief(s) carried a premise table at all; {len(briefs) - measured} did not")
    print(
        f"brief-check: exit {0 if greens == len(briefs) else 1} — {named} resolve on a name, "
        f"{printed} green on a printed number · {refused} brief(s) refused, {prose} prose"
    )
    return 0 if greens == len(briefs) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
