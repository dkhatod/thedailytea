"""Every make target a tooling page names must exist, or the page is teaching a dead verb.

An agent's first minute is spent on the verb a page put in front of it. When that verb was
renamed two days ago -- or never existed at all -- the agent runs `make board`, reads
`No rule to make target`, and either invents a substitute or spends a turn guessing. The page
said "use this" and the tool said "there is no this". That is not a documentation wrinkle; it is
the harness handing out a wrong answer at the moment of need.

So this reads both sides and compares them:

* **the defined side** is the `Makefile` -- every `name:` rule and every `.PHONY` name;
* **the claim side** is a backticked `` `make <target>` `` in a page. Backticks are the whole
  heuristic: `make the page valid` is English, `` `make selftest` `` is an instruction. A bare
  prose scan reports `make the` and `make it` as missing targets and teaches nobody anything.

Two classes, because a page and a prompt are not the same artefact:

* **enforced** -- `docs/harness/*.md`, `AGENTS.md`, `docs/README.md`. These are read *now*, so
  a dead target is a red, and it names the nearest real target so the fix is one word.
* **report-only** -- every other brief and page (including the untracked lane briefs): history.
  The count is printed (`§74`: the enforced set is the decision) and never blocks, because a
  brief for a finished lane must not be rewritten.

Exit: 0 every enforced claim resolves, 1 at least one does not, 2 could not read a side.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: A rule (`name:`), not an assignment (`name :=`) and not a pattern rule (`%.o: %.c`).
_RULE = re.compile(r"^([A-Za-z][\w.@/-]*):(?!=)", re.M)
_PHONY = re.compile(r"^\.PHONY:\s*(.+)$", re.M)
#: The claim: a target inside backticks, after `make` and any flags.
_CLAIM = re.compile(r"`\s*make(?:\s+-[A-Za-z]\S*)*\s+([A-Za-z][\w.@/-]*)")
#: The substitution form: `$(make board)` runs the target and inlines what it printed. A page that
#: teaches it is teaching the verb, and it was invisible because no backtick sits before `make`.
_SUBST = re.compile(r"\$\(\s*make(?:\s+-[A-Za-z]\S*)*\s+([A-Za-z][\w.@/-]*)")
#: The copyable form: a bare `make <target>` line inside a fence. That is the line a lane pastes
#: into a shell, so it is the strongest instruction on the page -- and it carried no backtick.
#: A commented line (`# make x`) is not matched: it is not a command anyone runs.
_FENCED = re.compile(r"^[ \t]*make(?:[ \t]+-[A-Za-z]\S*)*[ \t]+([A-Za-z][\w.@/-]*)", re.M)
#: `~~…~~` is struck text: a record of a verb that once existed (`~~`make who`~~ was retired`).
#: It asserts a *removal*, so it must not be read as an instruction. The law page carries these by
#: design and its struck names outnumber its dead ones, so reading them as claims is a false red.
#: One line wide, because `[^~]` reads a newline: two stray tildes in separate paragraphs swallowed
#: every live claim between them, and the page went green on a dead verb.
_STRUCK = re.compile(r"~~[^~\n]+~~")
#: A target that does not exist is allowed when the page admits it in the same breath. Without this
#: the honest fix would be to delete a planned target from a plan, which is worse than naming it.
#: The window is the **paragraph**, not one line: Markdown wraps, so a two-line admission whispered
#: "planned and not built" one line too far above the verb and excused nothing.
_PLANNED = re.compile(
    r"\b(planned|not built|unbuilt|does not exist|nonexistent|queued|proposed|aspiration"
    r"|not yet|retired|withdrawn|removed|no longer)\b",
    re.I,
)
#: An admission excuses a plan and never an instruction. `The `board` column was removed in the
#: rewrite. / Run `make board` now.` was counted *planned* because "removed" sat in the paragraph --
#: the sentence that gives the command is the one that decides, and it says run. An imperative
#: stands next to its object ("run `make x`", "then `make x`"), so only the words *before* the claim
#: are read: "`make who` was retired ... recorded a run" describes the target, and "re-runs" is a
#: verb about a gate, not a command to a reader.
_INSTRUCTION = re.compile(r"(?<![\w-])(run|runs|use|uses|then|invoke|call)(?![\w-])", re.I)
#: "not run by hand", "never use " -- a description of what a target is, not a command to run it.
_NEGATION = re.compile(r"(?<![\w-])(not|never|no|without|nobody)\Z", re.I)
#: How close an imperative must stand to the claim: the three words before it.
_LEAD = 3
#: Where a sentence ends: the claim's own sentence is what gives a command, not its paragraph.
_SENTENCE_END = re.compile(r"[.!?\n]")

#: Read at every pre-flight, so a dead verb here is a red.
_ENFORCED = ("docs/harness",)
#: Enforced files outside those directories.
_ENFORCED_FILES = ("AGENTS.md", "docs/README.md")
#: A changelog is a record: its sentences are what was true then, so it is never rewritten.
_RECORDS = ("docs/harness/STANDARD-CHANGELOG.md",)


@dataclass(frozen=True)
class Claim:
    target: str
    page: str
    line: int
    #: The page says, within a line of the claim, that this target is not built. Then it is a plan
    #: and not an instruction -- still counted, never red.
    planned: bool = False


def defined(makefile: str) -> frozenset[str]:
    """Every target the Makefile defines: rules plus `.PHONY` names, variables excluded."""
    found = {match.group(1) for match in _RULE.finditer(makefile)}
    for match in _PHONY.finditer(makefile):
        found.update(name for name in match.group(1).split() if name)
    return frozenset(found)


def _fences(text: str) -> list[tuple[int, int]]:
    """The character spans of the fenced code blocks in a page, opening and closing line excluded.

    Line-based, because a fence is a line that begins with three or more backticks or tildes: a
    regular expression over the whole page confuses an inline ``` with the delimiter and then
    swallows the page after it.
    """
    spans: list[tuple[int, int]] = []
    opening: str | None = None
    start = 0
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        marker = stripped[:3]
        if opening is None and marker in ("```", "~~~"):
            opening = marker
            start = offset + len(line)
        elif opening is not None and stripped.startswith(opening) and not stripped[3:].strip():
            spans.append((start, offset))
            opening = None
        offset += len(line)
    return spans


def _paragraph(lines: list[str], line: int) -> str:
    """The paragraph the claim sits in: up and down to the nearest blank line.

    A wrapped paragraph is one thought in Markdown, so it is the window an admission lives in. One
    line was too narrow: "planned and not built" sat in the previous line of the same paragraph and
    excused nothing.
    """
    lo = line
    while lo > 0 and lines[lo - 1].strip():
        lo -= 1
    hi = line
    while hi + 1 < len(lines) and lines[hi + 1].strip():
        hi += 1
    return " ".join(lines[lo : hi + 1])


def _lead(text: str, start: int) -> str:
    """The claim's own sentence, up to the claim: where an imperative stands ("run `make x`")."""
    begin = 0
    for match in _SENTENCE_END.finditer(text, 0, start):
        begin = match.end()
    return text[begin:start]


def _gives_a_command(text: str, start: int) -> bool:
    """The claim is handed over as an instruction: an imperative in the three words before it."""
    words = _lead(text, start).split()[-_LEAD:]
    return any(
        _INSTRUCTION.search(word) and not (index and _NEGATION.search(words[index - 1]))
        for index, word in enumerate(words)
    )


def _spans(text: str) -> list[tuple[int, str]]:
    """(offset, target) of every `make <target>` a page shows, in the three shapes it is written."""
    found = [(hit.start(), hit.group(1)) for hit in _CLAIM.finditer(text)]
    found.extend((hit.start(), hit.group(1)) for hit in _SUBST.finditer(text))
    for lo, hi in _fences(text):
        found.extend((lo + hit.start(), hit.group(1)) for hit in _FENCED.finditer(text[lo:hi]))
    return sorted(found)


def claims(text: str, page: str) -> list[Claim]:
    """Each `make <target>` a page gives as a command, with the line it sits on."""
    lines = text.split("\n")
    out: list[Claim] = []
    struck = [(hit.start(), hit.end()) for hit in _STRUCK.finditer(text)]
    for start, target in _spans(text):
        if any(lo <= start < hi for lo, hi in struck):
            continue  # a struck verb is a removal, not an instruction
        line = text.count("\n", 0, start)
        admitted = bool(_PLANNED.search(_paragraph(lines, line)))
        out.append(
            Claim(
                target=target,
                page=page,
                line=line + 1,
                planned=admitted and not _gives_a_command(text, start),
            )
        )
    return out


def nearest(target: str, real: frozenset[str], limit: int = 2) -> list[str]:
    """The real targets a reader most likely meant, best first; empty when nothing is close.

    A target the claim *begins* outranks a closer edit distance: someone who typed `make test`
    meant `tests` or `test-visible`, and `selftest` is the prettier string match with the wrong
    meaning. Naming the wrong verb is the defect this gate exists to prevent.
    """
    ranked = sorted(
        real,
        key=lambda name: (
            not name.startswith(target),
            -difflib.SequenceMatcher(None, target, name).ratio(),
        ),
    )
    close = difflib.get_close_matches(target, sorted(real), n=limit, cutoff=0.55)
    out: list[str] = []
    for name in [*ranked, *close]:
        if name != target and name not in out and (name.startswith(target) or name in close):
            out.append(name)
        if len(out) == limit:
            break
    return out


def classify(page: str) -> str:
    """`enforced`, `record`, or `report-only`, by where the page lives."""
    if page in _RECORDS:
        return "record"
    for prefix in _ENFORCED:
        if page == prefix or page.startswith(prefix + "/"):
            return "enforced"
    if page in _ENFORCED_FILES:
        return "enforced"
    return "report-only"


def _pages(root: Path) -> list[str]:
    """Repo-relative markdown pages this gate reads, sorted so two runs print the same order."""
    pages: set[str] = set()
    for base in ("docs", "briefs"):
        directory = root / base
        if not directory.is_dir():
            continue
        pages.update(
            str(path.relative_to(root)) for path in directory.rglob("*.md") if path.is_file()
        )
    for name in _ENFORCED_FILES:
        if (root / name).is_file():
            pages.add(name)
    return sorted(pages)


def read(root: Path) -> tuple[frozenset[str], list[Claim]]:
    """The defined targets and every claim, or `SystemExit(2)` if a side is unreadable."""
    makefile = root / "Makefile"
    if not makefile.is_file():
        print(f"vocabulary: exit 2 — NOT MEASURED: no Makefile in {root}", file=sys.stderr)
        raise SystemExit(2)
    real = defined(makefile.read_text(encoding="utf-8"))
    if not real:
        print(
            f"vocabulary: exit 2 — NOT MEASURED: {makefile} defines no target this gate can read",
            file=sys.stderr,
        )
        raise SystemExit(2)
    found: list[Claim] = []
    for page in _pages(root):
        try:
            text = (root / page).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:  # a binary or unreadable page is not a claim
            print(f"vocabulary: skipped {page}: {error}", file=sys.stderr)
            continue
        found.extend(claims(text, page))
    return real, found


def report(root: Path, real: frozenset[str], found: list[Claim], as_json: bool) -> int:
    """Print the counts, the reds, and the nearest real verb; return the exit code."""
    missing = [claim for claim in found if claim.target not in real and not claim.planned]
    reds = [claim for claim in missing if classify(claim.page) == "enforced"]
    planned = [claim for claim in found if claim.target not in real and claim.planned]
    pages = {claim.page for claim in found}
    enforced_pages = {claim.page for claim in found if classify(claim.page) == "enforced"}

    if as_json:
        print(
            json.dumps(
                {
                    "defined": len(real),
                    "pages": len(pages),
                    "claims": len(found),
                    "distinct": len({claim.target for claim in found}),
                    "absent": len({claim.target for claim in missing}),
                    "planned": sorted({claim.target for claim in planned}),
                    "enforced_reds": [
                        {
                            "target": claim.target,
                            "page": claim.page,
                            "line": claim.line,
                            "nearest": nearest(claim.target, real)[:1],
                        }
                        for claim in reds
                    ],
                },
                indent=2,
            )
        )
        return 1 if reds else 0

    print(
        f"vocabulary: {len(real)} target(s) defined · {len(found)} claim(s) in {len(pages)} page(s)"
        f" · {len(enforced_pages)} page(s) enforced · {len(reds)} red(s) ·"
        f" {len(planned)} planned (admitted absent) · {len(missing) - len(reds)} report-only"
    )
    for claim in sorted(reds, key=lambda c: (c.page, c.line)):
        near = nearest(claim.target, real)
        hint = (
            f"nearest: {', '.join('`make ' + n + '`' for n in near)}" if near else "nearest: none"
        )
        print(f"  RED {claim.page}:{claim.line} `make {claim.target}` — no such target; {hint}")
    if not reds:
        print("vocabulary: every make target a tooling page names exists")
    return 1 if reds else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root", default=str(ROOT), help="repository root (default: this checkout)"
    )
    parser.add_argument("--json", action="store_true", help="one object, for another tool")
    args = parser.parse_args(argv)
    real, found = read(Path(args.root))
    return report(Path(args.root), real, found, args.json)


if __name__ == "__main__":
    raise SystemExit(main())
