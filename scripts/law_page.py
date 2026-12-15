"""The law page, read as rules: a heading, a body, and the status its first line states.

This is the half of `scripts/law_check.py` that turns text into `Rule`s, split out when the audit
side hit the 700-line ceiling: one module reads the page, the other judges it against the tree.
Nothing here touches git, so a reader who wants to know *what the page says* does not have to
understand a checkout.

§63's words are "says so in its first line", so LANDED/UNMERGED/PROSE are read from the **first
non-empty line** and nothing below it. `WITHDRAWN` and `MERGED` are a different claim - a
*retirement* - and are read from the whole rule, in two shapes, both case-insensitive and both
before `LANDED`:

- a **marker line**: the word opens the line at the **true left margin**, dressed as the page
  dresses a status (`>`, bold). A rule that retires itself says so on a line of its own; the review
  at
  `49db40b0c` put `MERGED into §60` three lines under a `LANDED` header and the gate counted the
  rule `LANDED` and checked nothing.
- the word **on the status line**, outside quotation marks — §42 read `LANDED @ 9304307f9` beside a
  lowercase `withdrawn` and was certified as landed for two weeks.

What does *not* retire a rule, and why the shape is this narrow: a `merged` in the middle of a body
sentence. §69 says "on the merged head" and §60 says "merged here from §62"; both are live rules
about a *head* and a *move*, and a keyword match over the paragraph retired §69 the first time this
was tried. Quotation matters for the same reason: changelog entry 39 reports that `git branch -d`
refused `"not fully merged"`, and a keyword match retired a live rule for a phrase it was quoting.
A retirement is **declared** — on its own line at the margin, or on the status line — not mentioned.

The margin is now literally the margin. `MARKER` used to carry `[ \t]*` where the word opens the
line, so **any** indentation declared a retirement, a fence at column 0 did the same, and
single quotes were not stripped from the status line: §107 (a `LANDED` rule quoting
`    MERGED into §60`) was counted terminal and its sha was never asked, one commit after §108 (the
same rule without the indentation) red. The rule now is: indented, fenced or quoted, the word does
**not** retire — and `REFUSED` reports it, because a status that hides is worse than one that is
refused. `refused(body)` is what `law_check` reds.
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
#: The decoration a status line wears before the word: a blockquote, then **bold**. Nothing else —
#: a `\s*` here would eat the indentation back and make the margin claim false again, and `\*{1,2}`
#: let `* MERGED` **declare**, because `*` is both bold and a list bullet: one list, two verdicts,
#: and the one that declared also bought back the sha check. A single star is a bullet, not bold.
_LEAD = r"(?:>\s*)?(?:\*\*\s*)?"
#: A **declared** retirement: the word opens the line at the true left margin, behind that
#: decoration. `[ \t]*` used to sit where `_LEAD` now stands and accepted any indentation, so four
#: spaces of quotation retired a live rule and took its sha check with it (§107).
MARKER = re.compile(rf"(?m)^{_LEAD}(?:WITHDRAWN|MERGED)\b", re.IGNORECASE)
#: What a line can wear before the word and still **not** declare it: a markdown list marker, a
#: table pipe, a nested quote, a quote mark. `^[ \t]*` then `_LEAD` alone could not cross `-`, `|`
#: or a second `>`, so `- MERGED`, `| MERGED |` and `> > MERGED` retired nothing **and** red
#: nothing — the one outcome this module calls worse than a refusal. The class is the list forms a
#: person actually writes, because the narrow one was a hole one spelling over: `+`, an ordered
#: `1.`/`1)` and a checkbox `- [x]` are bullets too, and each retired nothing and red nothing while
#: the page said a bullet is refused whatever the status is.
_LIST = r"(?:[-*+|>]+\s*|\d+[.)]\s*|\[[ xX]\]\s*)"
REFUSED = re.compile(rf"(?m)^[ \t]*(?:{_LIST})*['\"]?(?:WITHDRAWN|MERGED)\b", re.IGNORECASE)
#: A line with one of those markers **between** the margin and the word. None of them can declare
#: whatever the rule's status is, so a retirement written there is refused whatever the status is:
#: the page's reader sees a retirement, and the gate saw nothing.
_HIDDEN = re.compile(rf"(?m)^[ \t]*(?:{_LIST})+")
#: A code fence: a retirement inside one is a quotation of some page, not this page's own status.
FENCE = re.compile(r"^[ \t]*(?:```|~~~)")
#: What a line quotes is reported, not claimed: `"not fully merged"` is about someone else's branch.
#: A single quote counts only when it is not inside a word, so `rule's` is an apostrophe and
#: `called it 'merged'` is a quotation.
QUOTED = re.compile(r'"[^"\n]*"|`[^`\n]*`|(?<![\w])' + r"'[^'\n]*'(?![\w])")


def _lines(body: str) -> list[tuple[str, bool]]:
    """Every line of `body` with whether a code fence is open at it — fences' own lines included."""
    out: list[tuple[str, bool]] = []
    fenced = False
    for line in body.splitlines():
        if FENCE.match(line):
            fenced = not fenced
            out.append((line, True))
            continue
        out.append((line, fenced))
    return out


def retirement(body: str) -> str | None:
    """The retirement this rule **declares**: `WITHDRAWN`/`MERGED` opening a line at the margin.

    A fence is not the page's own status, so a marker inside one is not read here — `refused`
    reports it instead.
    """
    for line, fenced in _lines(body):
        if not fenced and MARKER.match(line):
            return line.strip()
    return None


def refused(body: str, *, indented_reds: bool = True) -> str | None:
    """The retirement word this rule **hides**: it opens a line, but not at the left margin.

    None when the rule declares a retirement (that one is read) or carries no line-opening word at
    all (that one is a mention, like §69's). Anything else is refused and `law_check` reds it,
    because a word four spaces in — behind a bullet, or in a quote that opens the line — buys back
    the sha check while reading as history.

    Two shapes are not a hiding, and each for its own reason:

    - a **fence** is always skipped: a fenced line is a quotation of some page, and the word there
      already retires nothing (`retirement` would not read it either), so refusing it bought
      loudness and cost the page the right to illustrate its own syntax. §132 shows the marker
      inside a fence stays `LANDED` and has its sha asked either way — the refusal was never the
      safety.
    - pure **indentation** is refused only when `indented_reds` is true, which the caller sets when
      the rule has a status the word could have retired. A `PROSE` rule, or the dated changelog
      (“the record of what was true then” in the page's own words), has no sha or branch to take,
      so an indented illustration of the syntax under it is prose about the syntax. A bullet, a
      table pipe or a nested quote is refused whatever the status is: nothing can declare behind
      them, so the reader sees a retirement the gate does not.
    """
    if retirement(body):
        return None
    for line, fenced in _lines(body):
        if fenced or not REFUSED.match(line):
            continue
        if indented_reds or _HIDDEN.match(line):
            return line.strip()
    return None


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

    A retirement is read from a **marker line at the left margin** or from the word on the status
    line outside quotation marks; both outrank `LANDED`, and both are why a rule the page has
    retired can never be counted as landed. Returning `None` means the rule states no status at
    all, which is a red of its own.
    """
    if marker := retirement(body):
        return Status("terminal", marker)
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
