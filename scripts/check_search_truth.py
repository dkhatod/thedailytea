"""Is a repo-wide search's silence an answer, or a blind spot? Three halves, each able to go red.

* **The invocation hides paths and says so nowhere.** `.gitignore` ignores per-developer local
  material such as `harness-local/`, so `rg` from the root cannot see it. This page prints the
  paths a search walks and the paths it hides instead of letting silence stand for absence.
* **A miss and an error wear the same face.** `rg` exits 1 when it searched and found nothing and 2
  when the pattern was invalid or the path was not there. `scripts/found_nothing.py` already owns
  the sentence a reader prints for the first case; this file makes the second case impossible to
  reach without saying so.

So this instrument does not search for a *thing*; it searches for the *search*: a phrase known to
be in a known file must come back with that file, a phrase known not to exist must come back as
exit 1 on zero output, and the set of paths the invocation walks must match the set this page
declares: product source roots walked, per-developer local material excluded, and product docs
visible. Then it prints that set, because a search command that hides paths without naming them is
`git grep`'s lesson again: `git grep` cannot see an untracked file at all.

Exit 0 every half held · 1 a half is blind (the page names which, and what it means) · 2 nothing
could be measured (no `rg` on this host, or the tree is not where it was said to be) — never green.

    uv run python scripts/check_search_truth.py [--root DIR]

What this cannot see, and does not claim: whether the phrase is the phrase a reader wanted (it pins
*finding*, not relevance); whether a human's own alias, `RIPGREP_CONFIG_PATH` or shell function is
what hid the hits (`rg` here is the plain binary on `PATH`, and `--root` is the tree); and whether
an ignored path holds the answer — the scope block names `--no-ignore` as the way to read it.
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

PRESENT_PHRASE = "single cost rule"
PRESENT_FILE = "backend/app/curated/contracts/minutes.py"

ABSENT_PHRASE = "zz" + "-search-truth-absent-" + "probe"

# Directories a default root search must walk, because they are the product and its proofs.
REQUIRED_ROOTS = ("backend", "docs", "frontend", "harness", "scripts")

LOCAL_ROOT = "harness-local"

PRODUCT_DOC = "harness/README.md"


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
    """Run `rg` the way a reader does — no flags of our own — and keep code, lines and stderr.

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
    """The declared scope against the measured one: source walked, local data not, docs visible."""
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

    local = [one for one in paths if one.startswith(LOCAL_ROOT + "/")]
    walked = Counter("/".join(one.split("/")[:2]) for one in local)
    rows.append(
        Row(
            "local",
            not walked,
            "0 per-developer local file(s) walked"
            if not walked
            else "per-developer local material walked by a default search (meant to stay behind "
            "`.ignore`/`.gitignore`): "
            + ", ".join(f"{name} {count}" for name, count in walked.most_common()),
        )
    )

    doc = root / PRODUCT_DOC
    if not doc.is_file():
        rows.append(
            Row(
                "product-doc",
                True,
                f"{PRODUCT_DOC} not in this tree — the document half is unverifiable here",
            )
        )
        return rows
    if any(one == PRODUCT_DOC for one in paths):
        rows.append(Row("product-doc", True, f"{PRODUCT_DOC} visible from the root"))
    else:
        rows.append(
            Row(
                "product-doc",
                False,
                f"{PRODUCT_DOC} exists and a default root search cannot see it — product docs must "
                f"not be hidden by ignore rules",
            )
        )
    return rows


def scope_block(root: Path, counts: Counter[str]) -> list[str]:
    """What a repo-wide search looks at, and what it does not: printed on every run."""
    walked = ", ".join(f"{name} {count}" for name, count in counts.most_common())
    return [
        f"search scope at {_sha(root)} (`rg PATTERN .` from {root.name}/, no flags):",
        f"  walked {sum(counts.values())} file(s): {walked}",
        "  blind unless you ask: per-developer local material such as `harness-local/` "
        "(gitignored),",
        "    `.git/` and every dot-directory, binary files, and each path `.ignore`/`.gitignore` "
        "names",
        "    (*.jsonl, *.png, node_modules/, .venv/). `git grep` sees none of the ignored paths at",
        "    all — it reads the index only.",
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
