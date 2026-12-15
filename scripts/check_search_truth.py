"""Is a repo-wide search's silence an answer, or a blind spot? Three halves, each able to go red.

On 15 Dec 2026 a blind lane ran `rg 'reading.?time|readingTime|min read|words_per_min' .`, got no
output, and spent five minutes re-running it with different flags before it started returning
hits. It never learned why the first run was empty — and could not, because an empty result and a
broken search print the same nothing. Two facts made that undecidable:

* **The invocation hides paths and says so nowhere.** `.gitignore:12` ignores `harness-local/`,
  so `rg` from the root cannot see `harness-local/agent-workflow/` — the standard that governs the
  repository, and the briefs themselves. Measured 15 Dec on a lane worktree, a phrase that lives in
  four `harness-local/agent-workflow/*.md` files: `rg -c 'the five commands' .` names one file
  (`docs/harness/CONTEXT-PLAN.md`), and the other four appear only under `--no-ignore`.
* **A miss and an error wear the same face.** `rg` exits 1 when it searched and found nothing and 2
  when the pattern was invalid or the path was not there. An invoker that keeps stdout and drops
  the code cannot tell "absent" from "never asked". `scripts/found_nothing.py` already owns the
  sentence a reader prints for the first case; this file makes the second case impossible to reach
  without saying so.

So this instrument does not search for a *thing*; it searches for the *search*: a phrase known to
be in a known file must come back with that file, a phrase known not to exist must come back as
exit 1 on zero output, and the set of paths the invocation walks must match the set this page
declares. Then it prints that set, because a search command that hides `harness-local/` without
naming it is `git grep`'s lesson again: `git grep` cannot see an untracked file at all, and one
lane's "no matches" was vacuous for exactly that reason.

Exit 0 every half held · 1 a half is blind (the page names which, and what it means) · 2 nothing
could be measured (no `rg` on this host, or the tree is not where it was said to be) — never green.

    uv run python scripts/check_search_truth.py [--root DIR]

What this cannot see, and does not claim: whether the phrase is the phrase a lane wanted (it pins
*finding*, not relevance); whether a human's own alias, `RIPGREP_CONFIG_PATH` or shell function is
what hid the hits (`rg` here is the plain binary on `PATH`, and `--root` is the tree); and whether
an ignored path holds the answer — the third half reports that paths are ignored, and the scope
block names `--no-ignore` as the way to read them.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # `harness.core.proc` is the repo's one proc primitive

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

EXIT_OK = 0
EXIT_BLIND = 1
EXIT_UNMEASURED = 2

# The phrase and the file that holds it: `scripts/tests/test_check_search_truth.py` guards the pair
# in a fixture tree, and a lane that renames the cost rule updates this line with the rename.
PRESENT_PHRASE = "single cost rule"
PRESENT_FILE = "backend/app/curated/contracts/minutes.py"

# A phrase shaped like a query a lane would type, and built from parts so that this file's own
# text cannot hold the joined phrase — a probe the checker contaminates is a probe that always
# reports "stale" and tests nothing.
ABSENT_PHRASE = "zz" + "-search-truth-absent-" + "probe"

# Directories a default root search must walk, because they are the product and its proofs.
REQUIRED_ROOTS = ("backend", "docs", "frontend", "harness", "scripts")

# `harness-local/` is per-developer material. `.ignore` whitelists the prose that governs the repo
# (agent-workflow markdown, `briefs/`, `recon/`) and nothing else. These subtrees must contribute
# zero files to a default search: on 15 Dec the whitelist re-included all of `harness-local/` and a
# root search walked 5708 files of corpus, cache and review (3.4 GB read, 2293 of them under
# `review/` alone) — a hundred times the 33 MB a bare worktree costs, for material the file's own
# comment says must stay out. Exact zero rather than a ceiling: a widened whitelist is the failure,
# and it is the one thing a count can name without arguing about how many briefs a lane wrote.
HEAVY_DIRS = (
    "harness-local/agent-workflow/evidence",
    "harness-local/cache",
    "harness-local/corpus",
    "harness-local/evidence",
    "harness-local/review",
    "harness-local/runs",
    "harness-local/scratch",
)

# The prose half needs a directory of markdown that a lane can find without `--no-ignore`.
PROSE_DIR = "harness-local/agent-workflow/briefs"


@dataclass(frozen=True)
class Row:
    """One assertion: what it asked, whether it held, and the sentence a reader acts on.

    `refused` says the search never ran (no `rg` on this host, or any code outside 0 and 1): the
    one state that must never be reported as either answer. A missing tool reading as "absent" is
    the incident this file exists for, one level down.
    """

    name: str
    ok: bool
    detail: str
    refused: bool = False


def search(root: Path, *args: str) -> tuple[int, list[str], str]:
    """Run `rg` the way a lane does — no flags of our own — and keep code, lines and stderr.

    The code is returned rather than folded into "found/not found" on purpose: 1 is an answer and
    2 is a failure, and the whole point of this instrument is that a caller can tell them apart.
    """
    ran = proc.run(["rg", *args], cwd=root, timeout=180)
    lines = [line for line in ran.stdout.splitlines() if line]
    return ran.code, lines, ran.stderr.strip()


def present_row(root: Path, phrase: str = PRESENT_PHRASE, known: str = PRESENT_FILE) -> Row:
    """A phrase that is in a file must come back naming that file — else the search is blind."""
    if not (root / known).is_file():
        return Row("present", False, f"{known} is not in this tree: the pair needs a new witness")
    code, lines, err = search(root, phrase)
    named = [line for line in lines if line.split(":", 1)[0].lstrip("./") == known]
    if code not in (0, 1):
        return Row(
            "present",
            False,
            f"the search did not run (exit {code}): {err or 'no stderr'} — not an empty answer",
            refused=True,
        )
    if named:
        return Row("present", True, f"{phrase!r} found in {known} ({len(lines)} hit line(s))")
    return Row(
        "present",
        False,
        f"{phrase!r} is in {known} and a default root search did not name it "
        f"({len(lines)} hit(s) elsewhere, exit {code}) — an empty or partial answer here is the "
        f"blind spot, not absence",
    )


def absent_row(root: Path, phrase: str = ABSENT_PHRASE) -> Row:
    """A phrase that is not in the tree must come back as exit 1 on no output — and say so.

    Exit 0 means the probe has gone stale (something now holds the phrase) and absence is no longer
    being tested; exit 2 means the search did not run, which is never *the phrase is absent*.
    """
    code, lines, err = search(root, phrase)
    if code not in (0, 1):
        return Row(
            "absent",
            False,
            f"exit {code}, not a miss: the search did not run ({err or 'no stderr'})",
            refused=True,
        )
    if code == 0:
        return Row(
            "absent",
            False,
            f"{phrase!r} now matches {len(lines)} line(s) — the probe is stale, so absence is no "
            f"longer tested; pick a phrase the tree cannot hold",
        )
    if lines:
        return Row(
            "absent", False, f"exit {code} with output: {lines[0]!r} — neither a miss nor an error"
        )
    return Row("absent", True, f"{phrase!r} absent, proved by exit 1 (`{_found_nothing(phrase)}`)")


def _found_nothing(what: str) -> str:
    """The one owner of the empty-result sentence, so this page cannot invent a second wording."""
    from scripts.found_nothing import found_nothing

    return found_nothing(what)


def census(root: Path) -> tuple[Counter[str], list[str]]:
    """Which top-level paths a default root search walks, and the files behind each count."""
    code, lines, err = search(root, "--files")
    if code not in (0, 1):
        raise RuntimeError(f"`rg --files` did not run (exit {code}): {err or 'no stderr'}")
    counts: Counter[str] = Counter()
    paths = [line.lstrip("./") for line in lines]
    for one in paths:
        parts = one.split("/")
        counts[parts[0] if len(parts) > 1 else "<root>"] += 1
    return counts, paths


def scope_rows(root: Path, counts: Counter[str], paths: list[str]) -> list[Row]:
    """The declared scope against the measured one: source walked, heavy material not, prose yes."""
    rows: list[Row] = []
    missing = [name for name in REQUIRED_ROOTS if (root / name).is_dir() and not counts[name]]
    rows.append(
        Row(
            "source",
            not missing,
            f"walked: {', '.join(f'{n} {counts[n]}' for n in REQUIRED_ROOTS if counts[n])}"
            if not missing
            else f"declared source root(s) contribute no files: {', '.join(missing)}",
        )
    )

    local = [one for one in paths if one.startswith("harness-local/")]
    walked_heavy = Counter(
        name for one in local for name in HEAVY_DIRS if one.startswith(name + "/")
    )
    rows.append(
        Row(
            "heavy",
            not walked_heavy,
            f"{len(local)} harness-local file(s) walked, all prose"
            if not walked_heavy
            else "heavy material walked by a default search (meant to stay behind `.ignore`): "
            + ", ".join(f"{name} {count}" for name, count in walked_heavy.most_common()),
        )
    )

    prose_visible = [one for one in paths if one.startswith(PROSE_DIR + "/")]
    prose = root / PROSE_DIR
    if not prose.is_dir():
        rows.append(
            Row(
                "prose", True, f"{PROSE_DIR} not in this tree — the prose half is unverifiable here"
            )
        )
        return rows
    if prose_visible:
        rows.append(
            Row("prose", True, f"{PROSE_DIR} visible from the root ({len(prose_visible)} file(s))")
        )
    else:
        rows.append(
            Row(
                "prose",
                False,
                f"{PROSE_DIR} holds {_count_files(prose)} file(s) and a default root search sees "
                f"none — the law is unfindable from the root: `.gitignore` hides it and only a "
                f"`.ignore` whitelist brings prose back. `rg --files {PROSE_DIR}` lists them "
                f"anyway, and that is the trap: an explicit path is never filtered, so it reads "
                f"as visible when the root cannot see it",
            )
        )
    return rows


def _count_files(path: Path) -> int:
    return sum(1 for one in path.rglob("*") if one.is_file())


def scope_block(root: Path, counts: Counter[str]) -> list[str]:
    """What a repo-wide search looks at, and what it does not: printed on every run."""
    walked = ", ".join(f"{name} {count}" for name, count in counts.most_common())
    return [
        f"search scope at {_sha(root)} (`rg PATTERN .` from {root.name}/, no flags — what a lane "
        f"types first):",
        f"  walked {sum(counts.values())} file(s): {walked}",
        "  blind unless you ask: `harness-local/` outside the agent-workflow prose (per-developer,",
        "    `.gitignore:12`), `.git/` and every dot-directory, binary files, and each path",
        "    `.ignore`/`.gitignore` names (corpus, cache, review, *.jsonl, *.png, node_modules/,",
        "    .venv/). `git grep` sees none of the ignored paths at all — it reads the index only.",
        "  to look anyway: `rg --no-ignore --hidden PATTERN .`, or `rg --files <dir>` for one "
        "dir's set; `make search-selftest` re-proves the halves above.",
    ]


def _sha(root: Path) -> str:
    from scripts.found_nothing import head_sha

    return head_sha(root)


def check(root: Path = ROOT) -> tuple[int, list[Row], Counter[str] | None]:
    """Every half, in one call: the code a caller returns, the rows, and the census it measured."""
    rows = [present_row(root), absent_row(root)]
    try:
        counts, paths = census(root)
    except RuntimeError as exc:
        return EXIT_UNMEASURED, [*rows, Row("census", False, str(exc))], None
    rows.extend(scope_rows(root, counts, paths))
    if any(row.refused for row in rows):
        return EXIT_UNMEASURED, rows, counts
    return (EXIT_OK if all(row.ok for row in rows) else EXIT_BLIND), rows, counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--root", type=Path, default=ROOT, help="the tree to prove the search on")
    options = parser.parse_args(argv)
    root = options.root.resolve()
    code, rows, counts = check(root)
    for row in rows:
        mark = "ok   " if row.ok else "BLIND" if not row.refused else "GREY "
        print(f"  {mark} {row.name}: {row.detail}")
    if counts is not None:
        print()
        for line in scope_block(root, counts):
            print(line)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
