"""The law page, read as rules: a heading, a body, and the status its first line states.

This is the half of `scripts/law_check.py` that turns text into `Rule`s, split out when the audit
side hit the 700-line ceiling: one module reads the page, the other judges it against the tree.
Nothing here touches git, so a reader who wants to know *what the page says* does not have to
understand a checkout.

§63's words are "says so in its first line", so LANDED/UNMERGED/PROSE are read from the **first
non-empty line** and nothing below it. `WITHDRAWN` and `MERGED` are a different claim - a
*retirement* - and are read from the whole rule, in two shapes, both case-insensitive and both
before `LANDED`:

- a **marker line**: the word opens a line, dressed as the page dresses a status (`>`, bold). A rule
  that retires itself says so on a line of its own, wherever that line sits; the blind review at
  `49db40b0c` put `MERGED into §60` three lines under a `LANDED` header and the gate counted the
  rule `LANDED` and checked nothing.
- the word **on the status line**, outside quotation marks — §42 read `LANDED @ 9304307f9` beside a
  lowercase `withdrawn` and was certified as landed for two weeks.

What does *not* retire a rule, and why the shape is this narrow: a `merged` in the middle of a body
sentence. §69 says "on the merged head" and §60 says "merged here from §62"; both are live rules
about a *head* and a *move*, and a keyword match over the paragraph retired §69 the first time this
was tried. Quotation matters for the same reason: changelog entry 39 reports that `git branch -d`
refused `"not fully merged"`, and a keyword match retired a live rule for a phrase it was quoting.
A retirement is **declared** — on its own line, or on the status line — not mentioned.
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
#: A retirement marker: the word opens a line at the left margin, behind the decoration a status
#: line wears. The margin matters: changelog continuation lines are indented four spaces, and one
#: of them opens "**Four pages had to be merged, not copied.**" — a keyword match there retired a
#: live entry.
MARKER = re.compile(r"(?m)^>?\**[ \t]*(?:WITHDRAWN|MERGED)\b", re.IGNORECASE)
#: What a line quotes is reported, not claimed: `"not fully merged"` is about someone else's branch.
QUOTED = re.compile(r'"[^"\n]*"|`[^`\n]*`')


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
    """Where the rule is true: a retirement, else the status its **first non-empty line** states.

    A retirement is read from a **marker line anywhere in the rule** or from the word on the status
    line outside quotation marks; both outrank `LANDED`, and both are why a rule the page has
    retired can never be counted as landed. Returning `None` means the rule states no status at
    all, which is a red of its own.
    """
    if marker := MARKER.search(body):
        return Status("terminal", marker.group(0).strip())
    first = ""
    for raw in body.splitlines():
        if raw.strip():
            first = raw.strip().strip("*").strip()
            break
    if TERMINAL.search(QUOTED.sub("", first)):
        return Status("terminal", first)
    if not first:
        return None
    if m := UNMERGED.search(first):
        return Status("unmerged", m.group(1))
    if m := LANDED.search(first):
        return Status("landed", m.group(1))
    if PROSE.search(first):
        return Status("prose")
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
