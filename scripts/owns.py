"""Which module owns this word, and what is it called there — derived from the tree, per run.

The tax this answers, in a blind lane's own words: *"the vocabulary is split across four files with
no map — the refusal is in `flow/picture_width.py`, the vocabulary in `contracts/picture_scale.py`,
the rate in `styles/magazine/pictures.json`, the re-check in `critic/rules/picture.py`, and none of
them greps for 'enlarge'."* Four lanes lost 6, 8, 20 and 25 minutes to it. `make find` answers
"does a concept already exist"; `make measure` answers "which command prints a number about X";
this answers the third question a reader asks first:

    make owns TERM=enlarge

Every row is derived on the run, from five sources and no hand-written map:

* **contract** — a symbol (model, function, field) in `backend/app/curated/contracts/`, the tree's
  vocabulary. Its words are the module's name, the symbol's name, and the first sentence of its
  docstring.
* **check** — a row of the critic's rule registry (`curated/critic/rules/__init__.py`), resolved to
  the function that runs it. The rule id is the word the tree's own verdicts print.
* **rule** — a top-level decision function outside `contracts/` (the refusal, the width solver), and
  a contract module's own docstring line when the sentence states the rule ("a plate is never
  upscaled").
* **constant** — a module-level constant, and a style row (`curated/styles/*/*.json`): the rate the
  desk sets, named by its key path (`facts.picture.caption`, `picture.loupe`).
* **test** — the test that asserts an owner, because a word with a check but no witness is a word
  nobody follows.

**When the tree does not use the reader's word.** `enlarge` appears zero times in
`contracts/picture_scale.py`: the tree calls that rule `upscaled` there. So a word with no
`contract` row also gets a **bridge**: the words that share a prose line with it anywhere in
`backend/app` (a docstring or a `#:` comment — `core/upscale.py:72` writes "not enlarged (an
upscaled plate is a worse plate)"). A shared line is this tree's own claim that two words name one
thing, and the row prints the line so a reader can disagree with it. The bridge word is then looked
up like any other term, which is how `enlarge` reaches `contracts/picture_scale.py`. A word nothing
in the index holds **refuses** (exit 2) and names the nearest words the index does hold — never a
green empty table.

**Ranking** is centrality, in one order: a contract (the vocabulary) before a check (what enforces
it) before a rule (where it is decided) before a constant (the value a desk sets) before a test (the
witness). Inside a kind, the row whose own declared names the term reaches most directly comes
first; ties break by path. A test is never allowed to outrank the code it asserts.

What this cannot see, and therefore never claims: **synonyms the tree never writes together** (no
bridge, so the page says so), **prose outside `backend/app`** (an ADR is read for citations by
nothing — see `docs/README.md`), **a word that is only a JSON value** (a writer's copy is not a
name), and **dynamic dispatch** (`getattr(module, name)` is not a declared name).

Usage: `python scripts/owns.py <word> [--all] [--json]`.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from measure import singular  # pyrefly: ignore[missing-import]
from owns_index import (  # pyrefly: ignore[missing-import]
    CONTRACTS,
    KINDS,
    ROOT,
    Owner,
    _relative,
    declaring_counts,
    forms,
    index,
    reaches,
    stem,
    vocabulary,
    words,
)

#: Rows printed before the rest are counted: this is a route, not a dump.
SHOWN = 10

#: Witnesses printed beside the owners: a test tree names every rule, and the row a lane wants is
#: the owner, not the assertion.
TESTS_SHOWN = 2

#: A bridge word must be *specific*: a word that half the tree declares ("run", "page", "band")
#: shares a line with everything and says nothing. Above this many declaring units it is dropped.
SPECIFIC_MAX = 8

#: And it must be used: a word one docstring writes is that docstring's flourish ("blurry",
#: "fetching"), not the tree's word for a concept. Two vocabulary units share a word.
MIN_DECLARED = 2

#: Bridge words named: every word the vocabulary shares a line with the term, up to this many.
#: The list is the point -- a ranking that silently drops the one word the reader needs (`upscaled`
#: is fifth on this tree, behind `plate` and `poster`) is the green empty table wearing a suit.
BRIDGES = 12

#: Owners printed per bridge word: the module that states it in words, then the row that names it.
BRIDGE_OWNERS = 2


#: The words a sentence uses that name nothing: articles, joins, and the qualifiers every sentence
#: has. Kept small on purpose — a stop list that grows is a hand-written map wearing a hat.
def matched(rows: list[Owner], term: str) -> list[Owner]:
    """The rows that own the term, ranked by centrality; ties by path and line."""
    wanted = forms(term)
    found = [row for row in rows if any(reaches(wanted, word) for word in row.words)]
    return sorted(found, key=lambda row: row.rank(wanted))


@dataclass(frozen=True)
class Bridge:
    """A word this tree writes on the same line as the reader's word, and where it wrote it."""

    word: str
    path: str
    line: int
    declared_by: int  # how many units declare the bridge word: its specificity
    lines: int = 1  # how many prose lines it shares with the term, never a score


def bridges(root: Path, rows: list[Owner], term: str, limit: int = BRIDGES) -> list[Bridge]:
    """The vocabulary's words for the term, learned from the sentence that defines the term.

    The evidence is strict on purpose: a word counts only when it shares a line with the term
    **inside the docstring of a symbol whose own name is the term**. `core/upscale.py:72` writes
    "a picture that already fills a half page is not enlarged (an upscaled plate is a worse plate)"
    in `should_enlarge`'s docstring, which is how a reader's `enlarge` reaches the vocabulary's
    `upscaled`. Any looser rule is noise: prose anywhere in `backend/app` answered `run`,
    `candidate` and `bounded` first, and rank-tuning cannot fix a candidate set that starts wrong.

    A candidate must also be a word the vocabulary *names* something with (a field, a parameter, a
    model) and that at least two vocabulary units use: a word one docstring writes is that
    docstring's flourish, not the tree's word for a concept.
    """
    wanted = forms(term)
    held = vocabulary(rows)
    counts = declaring_counts(held)
    named = declaring_counts(
        [Owner(row.kind, row.path, row.line, row.name, row.names, row.names) for row in held]
    )
    shared: dict[str, Bridge] = {}
    for path, line, text in _definition_lines(root, rows, wanted):
        where = _relative(root, path)
        if not any(reaches(wanted, word) for word in words(text)):
            continue
        for word in _sentence_with(text, wanted):
            declared = counts.get(stem(word), 0)
            if (
                reaches(wanted, word)
                or not MIN_DECLARED <= declared <= SPECIFIC_MAX
                or named.get(stem(word), 0) == 0
            ):
                continue
            if word in shared:
                shared[word] = Bridge(word, where, line, declared, shared[word].lines + 1)
            else:
                shared[word] = Bridge(word, where, line, declared)
    ranked = sorted(shared.values(), key=lambda each: (-each.lines, -each.declared_by, each.word))
    return ranked[:limit]


def _definition_lines(
    root: Path, rows: list[Owner], wanted: frozenset[str]
) -> list[tuple[Path, int, str]]:
    """The docstring lines of every symbol whose own *name* is the term, with their line numbers.

    A constant has no docstring and a `#:` comment is nobody's definition, so both are skipped:
    the sentence that defines the thing is the only sentence that may rename it.
    """
    found: list[tuple[Path, int, str]] = []
    defining = [row for row in rows if row.kind != "test" and _names(row, wanted)]
    for path in sorted({root / row.path for row in defining}):
        try:
            source = path.read_text()
            tree = ast.parse(source)
        except (OSError, SyntaxError):
            continue
        wanted_names = {row.name for row in defining if root / row.path == path}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                if node.name not in wanted_names:
                    continue
                doc = ast.get_docstring(node, clean=False)
                if doc and node.body:
                    start = getattr(node.body[0], "lineno", node.lineno)
                    found += [
                        (path, start + index, text) for index, text in enumerate(doc.splitlines())
                    ]
    return found


def _sentence_with(text: str, wanted: frozenset[str]) -> frozenset[str]:
    """The words of the one sentence that names the term: proximity is the claim, not the line.

    A docstring line is often two sentences ("... is not enlarged (...); a 200 px speck is not
    enlarged at all"), and the second one shares words that name something else entirely. Only the
    sentence that states the rule may rename it, so the term and its other word must be in the
    same sentence -- which is exactly how `core/upscale.py:72` says "not enlarged (an upscaled
    plate is a worse plate)".
    """
    for sentence in re.split(r"(?<=[.;!?])\s+", text):
        found = words(sentence)
        if any(reaches(wanted, word) for word in found):
            return found
    return frozenset()


def _names(row: Owner, wanted: frozenset[str]) -> bool:
    """Whether the row's own identifier is the term: the tightening that makes a bridge evidence."""
    return any(reaches(wanted, word) for word in row.names)


def nearest(rows: list[Owner], term: str, limit: int = 8) -> list[str]:
    """The closest words the index does hold, for the refusal: shared head, then edit distance.

    An index that answers "no such word" has to name what it does have, or the reader cannot tell a
    missing concept from a misspelling — the same silence `make search-truth` exists for. When
    nothing is close (a typo of a word nobody uses), it falls back to the words the index holds
    most: a refusal that names nothing is the green empty table with a sad face.
    """
    focus = stem(singular(term.strip().lower())) or term.strip().lower()
    known = sorted({word for row in rows for word in row.words})
    scored: list[tuple[int, int, str]] = []
    for word in known:
        head = 0
        for left, right in zip(focus, stem(word), strict=False):
            if left != right:
                break
            head += 1
        distance = _edit_distance(focus, stem(word))
        if head >= 3 or distance <= 2:
            scored.append((head, distance, word))
    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    held = [word for _head, _distance, word in scored[:limit]]
    if not held:
        counts = declaring_counts(rows)
        common = sorted(counts, key=lambda word: (-counts[word], word))
        held = [word for word in common if word][:limit]
    return held


def _edit_distance(left: str, right: str) -> int:
    """Levenshtein, two rows, because the only use is a refusal of a seven-letter word."""
    previous = list(range(len(right) + 1))
    for position, char in enumerate(left, 1):
        current = [position]
        for column, other in enumerate(right, 1):
            current.append(
                min(
                    previous[column] + 1,
                    current[column - 1] + 1,
                    previous[column - 1] + (char != other),
                )
            )
        previous = current
    return previous[-1]


def _vocabulary(rows: list[Owner], word: str) -> list[Owner]:
    """The rows a bridge word leads to, vocabulary first: the contract that names it, then the
    module whose own title sentence states it, then the check that enforces it.

    A witness is not printed here. The bridge answers "what does the vocabulary call this", and a
    test that renames the concept is the thing a lane already knows how to grep for.
    """
    wanted = forms(word)
    found = matched(rows, word)
    contracts = [row for row in found if row.path.startswith(CONTRACTS)]
    stated = [row for row in contracts if row.kind == "rule"]  # a module that says it in words
    named = [row for row in contracts if any(reaches(wanted, each) for each in row.names)]
    checks = [row for row in found if row.kind == "check"]
    ordered = stated + named + checks + contracts
    unique: list[Owner] = []
    for row in ordered:
        if row not in unique:
            unique.append(row)
    return (unique or found)[:BRIDGE_OWNERS]


# --- printing -----------------------------------------------------------------------------------


def _table(rows: list[Owner], shown: int) -> list[str]:
    """One line per row: the kind, `file:line`, the identifier there, and why it matched."""
    head = f"{'kind':<9} {'file:line':<52} identifier"
    lines = [head, "-" * len(head)]
    width = max((len(f"{row.path}:{row.line}") for row in rows[:shown]), default=0)
    for row in rows[:shown]:
        where = f"{row.path}:{row.line}"
        lines.append(f"{row.kind:<9} {where:<{width}}  {row.name}")
    return lines


def _shown(rows: list[Owner], limit: int) -> list[Owner]:
    """The rows a reader is shown: the owners first, at most `TESTS_SHOWN` witnesses.

    A test tree names every rule in its own function names, so an uncapped list is 600 witnesses
    and 6 owners -- the corpus this page exists to escape. The count line still says how many
    there are, and `--all` prints them.
    """
    owners = [row for row in rows if row.kind != "test"]
    witnesses = [row for row in rows if row.kind == "test"]
    room = max(limit - len(owners), 0)
    return (owners + witnesses[: min(room, TESTS_SHOWN)])[:limit]


def render(
    term: str, rows: list[Owner], bridged: list[tuple[Bridge, list[Owner]]], limit: int
) -> list[str]:
    """The answer: the owners, then the bridge (when the tree spells the word differently)."""
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.kind] = counts.get(row.kind, 0) + 1
    said = " · ".join(f"{counts[kind]} {kind}" for kind in KINDS if counts.get(kind))
    lines = [f"owns {term.strip().lower()}: {len(rows)} owner(s) — {said or 'none'}", ""]
    shown = _shown(rows, limit)
    lines += _table(shown, limit)
    if len(rows) > len(shown):
        lines.append(f"  ... and {len(rows) - len(shown)} more; --all prints every one")
    if bridged:
        lines += [
            "",
            "the tree's words for it — each shares a defining line with this word, and each line",
            "the module that declares it. A shared line is this tree's claim that two words name",
            "one thing; read the line before you believe it:",
        ]
    for bridge, owners in bridged:
        where = (
            " · ".join(f"{row.path}:{row.line} ({row.kind}, {row.name})" for row in owners)
            or "no owner"
        )
        lines.append(f"  {bridge.word:<12} {where}")
        lines.append(f"  {'':<12} shares {bridge.path}:{bridge.line}")
    if bridged:
        lines += [
            "",
            f"next: make owns TERM={bridged[0][0].word}   # the whole answer for that word",
        ]
    if not any(row.kind == "contract" for row in rows):
        lines += [
            "",
            "no contract owns this word. Read the nearest row above before quoting a number: the",
            "row that states the rule may call it something else entirely.",
        ]
    return lines


def refusal(term: str, rows: list[Owner]) -> list[str]:
    """The honest answer for a word nothing owns: exit 2, naming the words the index does hold."""
    held = nearest(rows, term)
    return [
        f"no module owns {term.strip().lower()!r} — this index holds {len(rows)} rows and none "
        "declares it.",
        f"the nearest words it does hold ({len(held)}): " + (", ".join(held) or "none"),
        "",
        "a word reaches a module when the module declares it — in its name, a symbol's name, a",
        "rule id, a style row, or the first sentence of a docstring. If the concept lives under a",
        "word, one of the names above is that word.",
    ]


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    """Print the owners of one word, or refuse by name; see the module docstring for the exits."""
    parser = argparse.ArgumentParser(
        description="which module owns this word, and what it is called"
    )
    parser.add_argument(
        "term", nargs="?", default="", help="the word a reader would use, e.g. enlarge"
    )
    parser.add_argument("--all", action="store_true", help="print every row, not the first ten")
    parser.add_argument("--json", action="store_true", help="the rows as data, for a caller")
    arguments = parser.parse_args(argv)
    if not arguments.term.strip():
        parser.print_usage(sys.stderr)
        print(
            "owns: name the word you are looking for an owner of, e.g. `make owns TERM=enlarge`",
            file=sys.stderr,
        )
        return 2
    rows = index(root)
    found = matched(rows, arguments.term)
    if not found:
        print("\n".join(refusal(arguments.term, rows)))
        return 2
    if arguments.json:
        print(json.dumps([row.__dict__ | {"words": sorted(row.words)} for row in found]))
        return 0
    limit = len(found) if arguments.all else SHOWN
    bridged = [(each, _vocabulary(rows, each.word)) for each in bridges(root, rows, arguments.term)]
    print("\n".join(render(arguments.term, found, bridged, limit)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
