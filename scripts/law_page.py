"""The law page, read as rules: a heading, a body, and the status its first line states.

This is the half of `scripts/law_check.py` that turns text into `Rule`s, split out when the audit
side hit the 700-line ceiling: one module reads the page, the other judges it against the tree.
Nothing here touches git, so a reader who wants to know *what the page says* does not have to
understand a checkout.

§63's words are "says so in its first line", so the status is the **first non-empty line** and
nothing below it. `WITHDRAWN` and `MERGED` are terminal and are matched case-insensitively and
**before** `LANDED`, because §42 opened with `**LANDED @ 9304307f9** — withdrawn 15 Dec`: a gate
that tested `LANDED` first certified a rule whose own page calls it withdrawn.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

#: `## 42 - title` and `## 42 - title`. The queue uses a middle dot; a hyphen is accepted too.
RULE_HEAD = re.compile(r"^##\s+(\d+)\s*[·-]\s*(.+?)\s*$")
#: A numbered changelog entry: `35. **...` at the left margin (no indent).
ENTRY_HEAD = re.compile(r"^(\d+)[.)]\s+(.*\S)\s*$")
#: A changelog block heading carries the date an entry was true: `## 15 Dec - ...`.
BLOCK_HEAD = re.compile(r"^##\s+(.+?)\s*$")

LANDED = re.compile(r"\bLANDED\s*@\s*([0-9a-f]{7,40})\b")
UNMERGED = re.compile(r"\bUNMERGED\s*@\s*([A-Za-z0-9._][A-Za-z0-9._/-]*)")
PROSE = re.compile(r"\bPROSE\b")
#: Case-insensitive, and tested **before** `LANDED` (§42's `LANDED ... withdrawn` first line).
TERMINAL = re.compile(r"\b(WITHDRAWN|MERGED)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Status:
    """Where a rule is true: `kind` is one of landed / unmerged / prose / withdrawn / merged."""

    kind: str
    value: str = ""


@dataclass
class Rule:
    """One unit of law: a queue rule or a changelog entry. `where` is the line a reader jumps to."""

    source: str
    number: int
    title: str
    body: str
    where: str
    status: Status | None = None
    block: str = ""


def read_status(body: str) -> Status | None:
    """The status header is the rule's **first non-empty line** - §63's "in its first line".

    A reader who has to scan a paragraph for the status has the same problem as no status: the
    distinction between "true now" and "true on a branch" must be where the eye lands first.
    """
    for raw in body.splitlines():
        line = raw.strip().strip("*").strip()
        if not line:
            continue
        if m := UNMERGED.search(line):
            return Status("unmerged", m.group(1))
        if TERMINAL.search(line):
            return Status("terminal", line)
        if m := LANDED.search(line):
            return Status("landed", m.group(1))
        if PROSE.search(line):
            return Status("prose")
        return None
    return None


def parse_law(text: str, source: str) -> list[Rule]:
    """The queue's rules: `## <n> · <title>` then a body, and the body's first line is the
    status."""
    rules: list[Rule] = []
    current: Rule | None = None
    pending: list[str] = []
    for index, line in enumerate(text.splitlines(), start=1):
        if head := RULE_HEAD.match(line):
            if current is not None:
                current.body = "\n".join(pending)
                current.status = read_status(current.body)
                rules.append(current)
            current = Rule(source, int(head.group(1)), head.group(2), "", f"{source}:{index + 1}")
            pending = []
            continue
        if current is not None:
            pending.append(line)
    if current is not None:
        current.body = "\n".join(pending)
        current.status = read_status(current.body)
        rules.append(current)
    return rules


def parse_changelog(text: str, source: str) -> list[Rule]:
    """The live changelog: numbered entries under a dated block, which is their status header.

    An entry may still carry `UNMERGED @ <branch>` in its own text; that escape is read from the
    whole
    entry rather than from its first line, because a changelog entry is one paragraph and not a rule
    with a header. Its dated block is the status the page has.
    """
    rules: list[Rule] = []
    current: Rule | None = None
    pending: list[str] = []
    block = ""
    for index, line in enumerate(text.splitlines(), start=1):
        head = BLOCK_HEAD.match(line)
        if head and not line.startswith("###"):
            if current is not None:
                current.body = "\n".join(pending)
                current.status = read_status(current.body) or Status("dated", block)
                rules.append(current)
                current = None
            block = head.group(1)
            continue
        entry = None if line.startswith(("    ", "\t")) else ENTRY_HEAD.match(line)
        if entry:
            if current is not None:
                current.body = "\n".join(pending)
                current.status = read_status(current.body) or Status("dated", block)
                rules.append(current)
            current = Rule(
                source, int(entry.group(1)), entry.group(2)[:80], "", f"{source}:{index}"
            )
            pending = []
            current.block = block
            continue
        if current is not None:
            pending.append(line)
    if current is not None:
        current.body = "\n".join(pending)
        current.status = read_status(current.body) or Status("dated", block)
        rules.append(current)
    return rules
