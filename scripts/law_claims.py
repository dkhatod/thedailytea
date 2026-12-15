"""What a rule's text claims about the tree, and whether the tree agrees.

The law gate reads in two halves and judges in a third: `law_page` turns the page into `Rule`s,
this module turns a rule's text into **claims** about the tree (paths, `make` targets, and
assertions of absence), and `law_check` asks git. Nothing here runs a command, so a reader who wants
to know *what a sentence claims* does not need a checkout.

It was split out of `scripts/law_check.py` when the blind review at `184b510e3` closed three
forgeries in one place: an assertion of absence is the one claim a presence-checking gate cannot
see, and every shape it hid in — a struck name that is a **basename** in a subdirectory, a casing
variant on a case-folding checkout, and a **body sentence** that says the tree does not have a path
it has — is a way of *resolving a name against the tree*. One home for that resolution, tested by
`scripts/tests/test_law_absence.py`.

Three limits, said here rather than discovered later:

- a bare name is a claim only when the tree holds **one** of it. `ops.py` and `facts.py` are two
  live files each, so a rule naming one names no path a reader could open, and this module does not
  invent the missing directory for it.
- the words a body uses to assert absence are a **list** (§75): the next spelling re-opens the
  class.
- the list is **vocabulary, not tense**, so `TIMESCOPE` is what makes a history sentence safe: a
  sentence that names a date, a sha, `until` or `before` is about *then* and is not a claim about
  today. The price is stated where the gate prints it: a false **historical** absence is never
  caught by this module.
- an absence asserted about a **pronoun** ("It does not exist at HEAD") is unreachable: the phrase
  is in one sentence and the name in the previous one, no window reaches it, and the widest window
  that would reach it reds the honest form as well. **The page does not use the shape** — §76 was
  rewritten to "nothing builds it yet" — and a rule that wants the pronoun form must name the
  artefact or say `PROSE` (§80).
"""

from __future__ import annotations

import os
import re

#: A path claim: a directory we own, then anything, ending in a name or a slash.
PATH_CLAIM = re.compile(
    r"(?<![\w./@-])"
    r"((?:scripts|harness|docs|backend|frontend|plugins|evidence|harness-local)/[\w.@/-]*[\w/])"
)
#: A bare file name that may still be a claim: resolved only when it is unique in the tree.
BARE_CLAIM = re.compile(
    r"(?<![\w./@-])([A-Za-z_][\w.-]*\.(?:py|md|json|jsonl|toml|ya?ml|sh|svelte|ts|js))(?![:\w])"
)
#: Names that live at the repository root and are never written with a directory.
ROOT_FILES = frozenset(
    {"Makefile", "conftest.py", "pyproject.toml", "compose.yaml", "alembic.ini", "openapi.json"}
)

#: `make foo` is a claim only inside a code span, or when the name cannot be an English word.
CODE_SPAN = re.compile(r"`([^`\n]+)`")
MAKE_IN_SPAN = re.compile(r"(?<![\w./-])make\s+([a-z][a-z0-9-]*)")
MAKE_UNSPACED = re.compile(r"(?<![\w./-])make\s+([a-z][a-z0-9]*[-_][a-z0-9-]*)")
#: A struck name is an assertion of absence, not a claim of presence.
STRUCK = re.compile(r"~~([^~\n]+)~~")

#: The present-tense words a body uses to say a path is not in the tree. A list, so §75 applies.
ABSENCE = (
    "does not exist",
    "do not exist",
    "did not land",
    "never landed",
    "no remote contains",
    "nowhere in the tree",
    "not in this tree",
    "absent from the tree",
    "is absent",
)
#: A sentence: the phrase and the name have to be one claim, and a wrapped page splits one sentence
#: over three lines (§81's `does not` / `exist`), so the body is flowed before it is split.
SENTENCE = re.compile(r"(?<=[.!?])\s+")
#: Words that place a sentence in the **past**, so its absence is a claim about *then*: a date, a
#: sha, `until`, `before`, `as of`. Without this the list above is a rule about vocabulary and reds
#: honest history — `` `scripts/law_claims.py` was not in this tree at `4b98efb9e`, and is now ``
#: was true and was red. A bare hex token needs a digit so an English word cannot be mistaken for a
#: sha. The cost is printed with the window: a false *historical* absence is not caught here.
TIMESCOPE = re.compile(
    r"\b(?:until|before|as of|prior to|on that head|at that head|at the time)\b"
    r"|`[0-9a-f]{7,40}`"
    r"|\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b"
    r"|\b20\d\d-\d\d-\d\d\b"
    r"|\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b",
    re.IGNORECASE,
)
#: How far from the phrase its subject is read — back to catch `` `x.py` did not land `` and forward
#: to catch "does not exist … `x.py`". A whole-sentence window reds the paths in the *other* clause
#: (`facts.py` returns …, and `gone.py` never landed), which is a rule the gate would be inventing.
#: Both numbers are **printed** by `law_check.LEGEND` and by the page's legend: the reach is a
#: choice, not a measurement, and a reader who cannot see it is reading a green over nothing.
NEAR = (40, 120)


def basenames(tree: frozenset[str]) -> dict[str, list[str]]:
    """Every path in `tree`, keyed by its last segment."""
    index: dict[str, list[str]] = {}
    for path in tree:
        index.setdefault(os.path.basename(path), []).append(path)
    return index


def unique_path(claim: str, tree: frozenset[str]) -> str:
    """The path a bare name denotes in `tree`: the one file with that name, or the name itself."""
    found = basenames(tree).get(claim, [])
    return found[0] if "/" not in claim and len(found) == 1 else claim


def strip_struck(text: str) -> tuple[str, list[str]]:
    """Remove struck names, returning them: they are assertions of absence, so they are not
    checked as claims of presence."""
    struck: list[str] = []

    def take(match: re.Match[str]) -> str:
        struck.append(match.group(1).strip())
        return " "

    return STRUCK.sub(take, text), struck


def tree_holds(claim: str, tree: frozenset[str]) -> bool:
    """Does `tree` hold the name a **struck** claim says it does not?

    Three ways a name denotes a path in a checkout, and the absence of all three has to be true
    before a strike is honest: the repo-relative path itself, a **directory** the tree has files
    under, and a **basename** in any directory. Comparing only the exact repo-relative string
    certified three absences it never checked — `~~quick.py~~` printed `ok … asserted absent` while
    `scripts/quick.py` was at HEAD, which is the failure this function exists to make impossible.

    Case is folded because the checkout folds it: on the APFS worktrees this repo is read in,
    `docs/harness/law-queue.md` and `LAW_CHECK.py` open the tracked files, so "the tree does not
    have this name" is false on the machine a lane reads it on. Git's own tree is case-sensitive;
    the two registers are compared folded, and a page that needs to assert an absence which differs
    from a tracked file only in case cannot be written here — that is the price, and it is the
    cheaper of the two errors.
    """
    probe = claim.strip().strip("`").strip().rstrip("/").casefold()
    if not probe:
        return False
    return any(
        path.casefold() == probe
        or path.casefold().startswith(f"{probe}/")
        or path.casefold().rsplit("/", 1)[-1] == probe
        for path in tree
    )


def path_claims(text: str, tree: frozenset[str]) -> set[str]:
    """Every path this text claims. A bare name counts only when the tree holds exactly one of it.

    A name in two places (`ops.py`, `facts.py`, both real and both live) names no path a reader
    could open, so treating it as a claim would red a rule that is right. Zero places is a claim
    that fails; two or more is ambiguity, and this gate does not invent the missing directory.
    """
    index = basenames(tree)
    claims = {found.rstrip("/.") for found in PATH_CLAIM.findall(text)}
    for name in BARE_CLAIM.findall(text):
        if name in ROOT_FILES or len(index.get(name, [])) <= 1:
            claims.add(name)
    return {claim for claim in claims if claim}


def target_claims(text: str) -> set[str]:
    """`make foo` inside a code span, plus any bare name shaped like a target (a hyphen or `_`).

    Bare `make it`, `make one`, `make the` are English and would red every rule that reads well; a
    name that cannot be prose is unambiguous, and every real claim in this queue is backticked.
    """
    claims: set[str] = set()
    for span in CODE_SPAN.findall(text):
        claims |= set(MAKE_IN_SPAN.findall(span))
    claims |= set(MAKE_UNSPACED.findall(text))
    return claims


def missing_paths(claims: set[str], tree: frozenset[str]) -> list[str]:
    """The claims `tree` cannot answer, in a stable order."""
    index = basenames(tree)
    missing = []
    for claim in sorted(claims):
        if claim in ROOT_FILES or claim in tree:
            continue
        if any(path.startswith(claim + "/") for path in tree):
            continue
        if "/" not in claim and len(index.get(claim, [])) == 1:
            continue
        missing.append(claim)
    return missing


def false_absences(text: str, tree: frozenset[str]) -> tuple[list[str], int]:
    """Paths a body sentence calls absent while the tree has them, and how many sentences it read.

    The live case, one commit after a status flip to `LANDED`: "the file does not exist and `grep -c
    'partial\\|recent-red' scripts/quick.py` → **0**" — false, `scripts/quick.py` is at HEAD with 12
    matches, and nothing could see it, because no check ever read prose for a claim about a
    *presence*. It needs no model: the rule already names the path, so the sentence that names it
    and denies it is the falsifier.

    Three shapes are deliberately not read, and the page's legend states all three: a sentence that
    carries a **strike** (the same assertion spelled so a person sees it, with its own red in
    `tree_holds` — and the phrase there belongs to the struck name, so reading it against the paths
    beside it would red §46 for the names it got right), a sentence `TIMESCOPE` places in the past
    (it is read and let go: `checked` still counts it, so the number is the sentences the gate
    opened, not the ones it found something in), and anything further from the phrase than `NEAR`.
    """
    found: list[str] = []
    checked = 0
    for sentence in SENTENCE.split(" ".join(text.split())):
        if STRUCK.search(sentence):
            continue
        low = sentence.casefold()
        phrases = [at for phrase in ABSENCE if (at := low.find(phrase)) >= 0]
        if not phrases:
            continue
        checked += 1
        if TIMESCOPE.search(sentence):
            continue
        for at in phrases:
            window = sentence[max(0, at - NEAR[0]) : at + NEAR[1]]
            for claim in path_claims(window, tree):
                real = unique_path(claim, tree)
                if real not in found and not missing_paths({claim}, tree):
                    found.append(real)
    return found, checked
