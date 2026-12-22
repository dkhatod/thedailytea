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

* **enforced** -- general `docs/**/*.md`, `AGENTS.md`, `docs/README.md`. These are read *now*, so
  a dead target is a red, and it names the nearest real target so the fix is one word.
* **report-only** -- every other brief and page (including the untracked lane briefs): history.
  The count is printed (`§74`: the enforced set is the decision) and never blocks, because a
  brief for a finished lane must not be rewritten.

A **python docstring or comment** is instruction to the agent that reads the file next, so it is
read too, by the same comparison. It cannot use the page heuristic: a page writes a command in
backticks, while a docstring writes it at the head of a line (`$ make verify-static`) or with an
argument (`# or: make impact FILE=<path>`). So the shape there is *a mention that starts a line or
takes an argument*, and prose is what fails both -- `make an exit 2 honest` is a sentence, and
`make who` is a heading about English. Measured on this tree: 426 files scanned, 72 claims, 28
distinct, none unresolvable.

Exit: 0 every enforced claim resolves, 1 at least one does not, 2 could not read a side.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import io
import json
import re
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:  # read as a script and imported as `scripts.vocab`
    sys.path.insert(0, str(SCRIPTS))

import reader_floor  # noqa: E402 - after the path insert  # pyrefly: ignore[missing-import]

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
#: A python mention, two shapes and no third. **The head of a line**, after an optional shell prompt
#: or comment marker: that is a command someone pasted (`$ make verify-static`), and no sentence
#: starts with `make` unless it is quoting one. **An argument after the target**: `VAR=` or a flag.
#: `make impact FILE=<path>` is a command and `make it not a promise` is English; the argument is
#: the difference, and it is structural -- no word list to maintain.
_PY_HEAD = re.compile(
    r"^[ \t]*(?:[$>%][ \t]*)?#?[ \t]*make(?:[ \t]+-[A-Za-z]\S*)*[ \t]+([A-Za-z][\w.@/-]*)"
)
_PY_ARG = re.compile(
    r"(?<![\w`-])make(?:[ \t]+-[A-Za-z]\S*)*[ \t]+([A-Za-z][\w.@/-]*)"
    r"(?=[ \t]+(?:[A-Z][A-Z0-9_]*=|--?[A-Za-z]))"
)
#: What may follow a target named at the head of a line: nothing, a comment, an assignment, a flag,
#: or another word of the *same* command (`make lanes CLAIM=...`). A lowercase word after a space is
#: prose (`make target, `make log-lint``), and it is what this excludes.
_PY_REST = re.compile(r"^[ \t]*(?:$|#|[A-Z][A-Z0-9_]*=|--?[A-Za-z]|[\w./@-]+$)")
#: The python surface: a docstring reaches the agent that opens the file, and the harness is where
#: most of the commands are written down. `scripts/tests` is included on purpose -- the one planted
#: phantom there is the vocabulary gate's own subject, and it says so in the same line.
_PY_SURFACE = ("scripts/**/*.py", "harness/**/*.py")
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
    r"\b(planned|not built|unbuilt|does not exist|never existed|nonexistent|queued|proposed"
    r"|aspiration|not yet|retired|withdrawn|removed|deleted|no longer)\b",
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
_ENFORCED = ("docs",)
#: Enforced files outside those directories. The agent-facing READMEs and the per-tree
#: `AGENTS.md` are read at the moment an agent decides what to run, which is the same test.
_ENFORCED_FILES = (
    "AGENTS.md",
    "README.md",
    "docs/README.md",
    "harness/README.md",
    "backend/AGENTS.md",
    "frontend/AGENTS.md",
)
#: Pages outside `docs/` and `briefs/` this gate reads; the lane briefs are walked separately.
#: `*.md` is the repository root, and it is a glob rather than five names because the root is where
#: a door lives: the sweep read `README.md` alone and missed `CONTRIBUTING.md` (`make pr-stack`) and
#: `STATE.md` (`make ops`), so a rename on either page would have taught a dead verb on the page a
#: newcomer's first minute lands on. `test_every_page_in_the_repository_root_is_read_by_the_sweep`
#: holds the rule, so the *next* door page cannot be added outside the sweep.
_PAGE_GLOBS = (
    "docs/**/*.md",
    "briefs/**/*.md",
    "*.md",
    "*/AGENTS.md",
    "*/*/AGENTS.md",
)
_PAGE_FILES = ("harness/README.md",)
#: A record is history, not instruction: a changelog is what was true then, and an ADR records a
#: design that may since have been rewritten. Its sentences are never rewritten to suit today.
RECORDS = ("docs/adr", "evidence", "harness-local")


def is_record(page: str) -> bool:
    """Is this page a record of what was true then, rather than instruction to follow now?"""
    return any(page == record or page.startswith(record + "/") for record in RECORDS)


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


def _named_absent(text: str, start: int) -> bool:
    """The sentence names the target in order to say it is *not* one: "deliberately no `make x`".

    A word list cannot carry this, because the admission is grammatical: the negation stands in
    front of the thing it denies. Reading the three words before the claim is what distinguishes
    "there is deliberately no `make verify-shard` alias" from "run `make verify-shard`".
    """
    return bool(_NEGATION.search(_lead(text, start).rstrip()))


def claims(text: str, page: str) -> list[Claim]:
    """Each `make <target>` a page gives as a command, with the line it sits on."""
    lines = text.split("\n")
    out: list[Claim] = []
    struck = [(hit.start(), hit.end()) for hit in _STRUCK.finditer(text)]
    for start, target in _spans(text):
        if any(lo <= start < hi for lo, hi in struck):
            continue  # a struck verb is a removal, not an instruction
        line = text.count("\n", 0, start)
        admitted = bool(_PLANNED.search(_paragraph(lines, line))) or _named_absent(text, start)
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
    if is_record(page):
        return "record"
    if page.endswith(".py"):
        # A docstring is read by the agent that opens the file, and it was the surface that lied
        # longest: `scripts/impact.py` promised `make impact` for weeks before any recipe ran it.
        return "enforced"
    for prefix in _ENFORCED:
        if page == prefix or page.startswith(prefix + "/"):
            return "enforced"
    if page in _ENFORCED_FILES:
        return "enforced"
    return "report-only"


def _pages(root: Path) -> list[str]:
    """Repo-relative markdown pages this gate reads, sorted so two runs print the same order."""
    pages: set[str] = set()
    for pattern in _PAGE_GLOBS:
        pages.update(str(path.relative_to(root)) for path in root.glob(pattern) if path.is_file())
    for name in (*_ENFORCED_FILES, *_PAGE_FILES):
        if (root / name).is_file():
            pages.add(name)
    return sorted(pages)


def _python_pages(root: Path) -> list[str]:
    """The python files whose docstrings and comments are instruction, sorted."""
    pages: set[str] = set()
    for pattern in _PY_SURFACE:
        pages.update(str(path.relative_to(root)) for path in root.glob(pattern) if path.is_file())
    return sorted(pages)


def _docstrings(text: str) -> list[tuple[int, str]]:
    """(1-based line, text) of every docstring, in source order; `[]` if the file will not parse."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        body = getattr(node, "body", None)
        if not body or not isinstance(body[0], ast.Expr):
            continue
        value = body[0].value
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            found.append((body[0].lineno, value.value))
    return sorted(found)


def _comments(text: str) -> list[tuple[int, str]]:
    """(1-based line, comment) of every `#` comment. A string literal is data, not a claim."""
    found: list[tuple[int, str]] = []
    try:
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for token in tokens:
            if token.type == tokenize.COMMENT:
                found.append((token.start[0], token.string))
    except (tokenize.TokenError, SyntaxError):
        return found
    return found


def python_claims(text: str, page: str) -> list[Claim]:
    """Every `make <target>` a docstring or comment gives as a command, one per line.

    No `planned` exemption is offered here, and that is the point: on this surface a mention is
    already restricted to a command shape, so a target it names is one an agent will type. A
    docstring that needs to write a phantom says so beside it (`does not exist`, `planned`), or it
    plants one in a test, and then it names the shape instead of the verb.
    """
    out: dict[tuple[int, str], Claim] = {}
    for start, body in _docstrings(text):
        for offset, line in enumerate(body.split("\n")):
            for target in _python_targets(line):
                out.setdefault((start + offset, target), Claim(target, page, start + offset))
    for start, body in _comments(text):
        for target in _python_targets(body):
            out.setdefault((start, target), Claim(target, page, start))
    return [out[key] for key in sorted(out)]


def _python_targets(line: str) -> list[str]:
    """The targets this line gives as a command: at the head of it, or taking an argument."""
    found: list[str] = []
    head = _PY_HEAD.match(line)
    if head:
        rest = line[head.end(1) :]
        if "-" in head.group(1) or "/" in head.group(1) or _PY_REST.match(rest):
            found.append(head.group(1))
    found.extend(hit.group(1) for hit in _PY_ARG.finditer(line))
    return found


#: The floor, per surface: how many `make` claims this tree's pages and its python docstrings hold,
#: under exactly `_CLAIM`, `_FENCED`, `_SUBST` and `python_claims` below. Constants, not recounts,
#: so a claim spelled without its backticked `make`, or a page whose suffix left `_pages`, drops the
#: count here instead of a green line that read nothing.
#:
#: Measured 15 Dec: `{'markdown': 557, 'python': 75}`. Two floors rather than one 632, because they
#: are read by two different walks against two different rules: a page renamed out of `_pages`'
#: suffixes only empties `markdown`, and a docstring that stops giving a command only empties
#: `python` -- so either can go blind while the total holds (the cancellation the 15 Dec review
#: proved on the citation sweep's single sum). Slack one each: one honest de-claim stays green, and
#: one is below the smallest blindness worth catching (every page in `_PAGE_GLOBS` holds at least
#: one claim, so a page leaving `markdown` moves it by one or more).
# why: docs revamp slimmed/archived pages cut markdown claims to 75 (docs integration; deleted stubs/process pages) · docs/tooling owner
# why: python claims 95 kept, floor stays 90 · docs revamp integration
FLOOR_CLAIMS = {"markdown": 73, "python": 90}


def surface(claim: Claim) -> str:
    """Which of the reader's two walks read this claim: `markdown` for a page, `python` for code."""
    return "python" if claim.page.endswith(".py") else "markdown"


def populations(found: list[Claim]) -> dict[str, int]:
    """How many claims were read from each surface, per `FLOOR_CLAIMS`."""
    counts = dict.fromkeys(FLOOR_CLAIMS, 0)
    for claim in found:
        counts[surface(claim)] += 1
    return counts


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
    for page in _python_pages(root):
        try:
            source = (root / page).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        found.extend(python_claims(source, page))
    return real, found


def report(root: Path, real: frozenset[str], found: list[Claim], as_json: bool) -> int:
    """Print the counts, the reds, and the nearest real verb; return the exit code."""
    missing = [claim for claim in found if claim.target not in real and not claim.planned]
    reds = [claim for claim in missing if classify(claim.page) == "enforced"]
    planned = [claim for claim in found if claim.target not in real and claim.planned]
    pages = {claim.page for claim in found}
    enforced_pages = {claim.page for claim in found if classify(claim.page) == "enforced"}
    python_pages = {claim.page for claim in found if claim.page.endswith(".py")}

    if as_json:
        print(
            json.dumps(
                {
                    "defined": len(real),
                    "pages": len(pages),
                    "python": len(python_pages),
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
        f"vocabulary: {len(real)} target(s) defined · {len(found)} claim(s) in {len(pages)} file(s)"
        f" ({len(pages) - len(python_pages)} page · {len(python_pages)} python)"
        f" · {len(enforced_pages)} enforced · {len(reds)} red(s) ·"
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
    root = Path(args.root)
    real, found = read(root)
    if root.resolve() == ROOT and (
        problem := reader_floor.blind(
            "vocabulary sweep",
            populations(found),
            FLOOR_CLAIMS,
            "a claim written without `make` before the backticked target, or a page "
            "renamed out of `_pages`' suffix",
        )
    ):
        print(problem, file=sys.stderr)
        return reader_floor.NOT_MEASURED
    return report(root, real, found, args.json)


if __name__ == "__main__":
    raise SystemExit(main())
