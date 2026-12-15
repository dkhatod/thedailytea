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
#: `~~…~~` is struck text: a record of a verb that once existed (`~~`make who`~~ was retired`).
#: It asserts a *removal*, so it must not be read as an instruction. The law page carries these by
#: design and its struck names outnumber its dead ones, so reading them as claims is a false red.
_STRUCK = re.compile(r"~~[^~]+~~")
#: A target that does not exist is allowed when the page admits it in the same breath. Without this
#: the honest fix would be to delete a planned target from a plan, which is worse than naming it.
#: Markdown wraps, so the marker may sit on the line before or after the claim.
_PLANNED = re.compile(
    r"\b(planned|not built|unbuilt|does not exist|nonexistent|queued|proposed|aspiration"
    r"|not yet|retired|withdrawn|removed|no longer)\b",
    re.I,
)

#: Read at every pre-flight, so a dead verb here is a red.
_ENFORCED = ("docs/harness",)
#: Enforced files outside those directories.
_ENFORCED_FILES = ("AGENTS.md", "docs/README.md")
#: Printed, never blocking: prompts for finished lanes, decisions of their day, the record of a day.
_REPORT_ONLY = ("briefs", "docs/adr", "docs/notes")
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


def claims(text: str, page: str) -> list[Claim]:
    """Each backticked `make <target>` in a page, with the line it sits on."""
    lines = text.split("\n")
    out: list[Claim] = []
    struck = [(hit.start(), hit.end()) for hit in _STRUCK.finditer(text)]
    for match in _CLAIM.finditer(text):
        if any(lo <= match.start() < hi for lo, hi in struck):
            continue  # a struck verb is a removal, not an instruction
        line = text.count("\n", 0, match.start())
        window = " ".join(lines[max(0, line - 1) : line + 2])
        out.append(
            Claim(
                target=match.group(1),
                page=page,
                line=line + 1,
                planned=bool(_PLANNED.search(window)),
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
