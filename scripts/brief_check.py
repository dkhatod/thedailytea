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

| shape  | command cell | assertion | refusal |
|--------|--------------|-----------|---------|
| target | `make explain` | `explain` is a rule in the Makefile | `ABSENT` |
| path   | `scripts/facts.py` | the path exists | `ABSENT` |
| symbol | `scripts/impact.py::select` | the path exists and **defines** the name | `ABSENT` |
| count  | a command, plus a backticked number in the premise | exits 0 and prints it | `DRIFTED` |

The symbol row parses Python with `ast`, so a mention in a comment or a string is not a
definition. The count row compares after dropping whitespace and thousands separators, so
`16 660` matches `16660`, and a command that fails is `ABSENT` with its code rather than
`DRIFTED`: a command that did not run proved nothing either way.

Anything else -- a prose cell, two backticked spans, `same command`, a bare `pytest` -- is not
checked and is counted once in the summary. The mark is therefore the backtick pair plus the
number: nothing new to learn, and a manager who writes `None` instead of a command says so by
accident rather than by rule.

A green names the *shape* it proved, because the shapes are not equally strong: `target` and
`path` say the name resolves, not that the tool prints what the premise claims beside it. The
failed premise of 2026-12-14 ("the wall page prints the red honestly: `(ok, red read)`") is a
`count` row or a test, never a `target` row.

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

Not `make briefs`: that is the linter over every brief's markers and claims. This is one brief's
premises, as the lane's second command.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

#: Two columns, the header the manager writes. A table with another header is not a premise table.
HEADER = ("premise", "command")
#: The statuses. Three, because a fourth (`SKIPPED`) would let an unmeasured row read as fine.
OK, ABSENT, DRIFTED = "OK", "ABSENT", "DRIFTED"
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
            return OK, "target", f"make {name}", None
        return ABSENT, "target", f"make {name} (no such rule in the Makefile)", None
    symbol = SYMBOL.fullmatch(span)
    if symbol:
        path = root / symbol.group("path")
        if not path.exists():
            return ABSENT, "symbol", f"{symbol.group('path')} is not there", None
        if _defines(path, symbol.group("symbol")):
            return OK, "symbol", span, None
        return (
            ABSENT,
            "symbol",
            f"{symbol.group('path')} does not define {symbol.group('symbol')}",
            None,
        )
    if TOKEN.fullmatch(span) and ("/" in span or span.endswith(PATH_SUFFIXES)):
        if (root / span).exists():
            return OK, "path", span, None
        return ABSENT, "path", f"{span} is not there", None
    stated = NUMBER.search(premise)
    if not stated:
        return "", "", "a command with no backticked number to check", None
    expected = stated.group(1)
    try:
        done = subprocess.run(  # noqa: S602 - the row's own command, the lane's second command
            span, shell=True, cwd=root, capture_output=True, text=True, timeout=TIMEOUT, check=False
        )
    except subprocess.TimeoutExpired:
        return ABSENT, "count", f"{span} (no output in {TIMEOUT:.0f}s)", None
    except OSError as why:  # a command the shell cannot start at all
        return ABSENT, "count", f"{span} ({why})", None
    output = _flat(done.stdout + done.stderr)
    if done.returncode != 0:
        return ABSENT, "count", f"{span} (exit {done.returncode})", done.returncode
    if _flat(expected) in output:
        return OK, "count", f"{span} printed {expected}", done.returncode
    return DRIFTED, "count", f"{span} (exit 0, output lacks {expected})", done.returncode


def _root(start: Path) -> Path:
    """The nearest checkout above this file, so the check runs where the lane does."""
    for parent in start.resolve().parents:
        if (parent / "Makefile").exists():
            return parent
    return Path.cwd()


def report(brief: Path, root: Path) -> tuple[int, str]:
    """Print one bounded line per verifiable row; return `(exit code, one-line summary)`."""
    table = rows(brief.read_text())
    if table is None:
        return 2, f"{brief.name}: no `| premise | command |` table — a brief with no premises"
    bad, lines, skipped = 0, [], 0
    for number, premise, command in table:
        status, shape, detail, code = check(root, premise, command)
        if not status:
            skipped += 1
            continue
        bad += status != OK
        exit_code = "-" if code is None else str(code)
        lines.append(f"{status:<8} row {number:<3} {shape:<6} exit {exit_code:<3} {detail}"[:160])
    for line in lines:
        print(line)
    measured = len(lines)
    verb = "row" if measured == 1 else "rows"
    summary = f"{brief.name}: {measured} verifiable {verb}, {skipped} prose, {bad} refused"
    if not measured:
        summary += " — nothing was measured, so this is not a pass"
        print(summary)
        return 2, summary
    print(summary)
    return (1 if bad else 0), summary


def main(argv: list[str]) -> int:
    root = _root(Path(__file__).resolve().parent)
    target = argv[1] if len(argv) > 1 else ""
    if target:
        brief = Path(target).expanduser()
        if not brief.is_absolute():
            brief = (Path.cwd() / brief).resolve()
        if not brief.exists():
            print(f"{target}: no such brief — a path that is not there is the first refusal")
            return 2
        return report(brief, root)[0]
    briefs = sorted(p for p in (root / "harness-local/agent-workflow/briefs").glob("*.md"))
    if not briefs:
        print("measured nothing: no briefs to check")
        return 2
    greens, prose, silent = 0, 0, 0
    for brief in briefs:
        if rows(brief.read_text()) is None:
            silent += 1  # said in the count below, not once per file: 174 identical lines is noise
            continue
        code, _ = report(brief, root)
        greens += code == 0
        prose += code == 2
    measured = len(briefs) - silent
    print(
        f"\n{greens} of {len(briefs)} green · {prose} table(s) of prose (exit 2) · "
        f"{silent} with no `| premise | command |` table (exit 2 by rule)"
    )
    print(f"{measured} brief(s) carried a premise table at all; {len(briefs) - measured} did not")
    return 0 if greens == len(briefs) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
