"""The standard lives in `docs/harness/` once; this proves it stays one copy.

Owner ruling 14 Dec 2026: the harness standard (`HEAD.md`, the `HOWTO-*`, `WORKLOG.md`,
`WRITING.md` and the rest) is canonical in tracked `docs/harness/`, and every old path under
`harness-local/agent-workflow/` is a **pointer**. The defect is the quiet one: a pointer grows
back into a copy, or a tracked page starts citing the old path, and two homes drift apart with
nothing red. Four mechanical checks, each a path with a line number or nothing:

1. **pointers resolve** - every promoted name still has a pointer at the path it was moved from,
   that pointer is at most five lines, and the tracked page it names exists. The path is recorded
   per name rather than discovered: `briefs/CAPACITY.md` is a lane's commission that shares a name
   with the promoted capacity page, and two redirects to one rule is the ambiguity this refuses.
2. **no forks** - the pointer holds no substantive prose, and no tracked page cites the
   `harness-local/` path of *itself*. That citation is how a copied page announces it was copied
   rather than moved. The five-line rule is the anti-fork rule, not a brevity rule.
3. **live references repointed** - a tracked file under `docs/`, `AGENTS.md`, `harness/`,
   `scripts/` or the root `conftest.py` that still names
   `harness-local/agent-workflow/<promoted name>` is a finding with its line number (`STANDARD.md`
   sec 5b: a fix, not an exemption). Rendered evidence under `harness/report/` is the one carve-out,
   because its `sources/` lines name the path as it was at the captured `# sha:`.
4. **the read cut** - the standard's only mechanical length (owner ruling 14 Dec: no byte cap). A
   page read whole stays under 8 KB; a longer one opens with a five-line `**TL;DR:**` before its
   first section, so a reader who stops there knows where to jump. No page fails for being long,
   and no page is asked to be short.

Exit: 0 every check ran and found nothing; 1 findings; 2 not a checkout, so nothing was measured.

A fresh clone and CI have no `harness-local/` (`.gitignore:12`): the pointer half has nothing to
read. That is named on the summary line - `0 pointers, no harness-local/` - not passed silently,
because a green that measured nothing is the failure this repository keeps paying for.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

#: The repository this script lives in, so `harness.core.proc` imports as a package whatever
#: directory the guard is run from: `main` reads `Path.cwd()`, which may be a scratch clone.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: `git ls-files` over four roots on a warm cache takes about 20 ms; a checkout that takes longer
#: than this has a lock, not a slow disk, and HEAD.md forbids an unbounded command.
GIT_BUDGET_S = 30

#: The promoted set: name -> the `harness-local/agent-workflow/` subdirectory its pointer sits in.
#: Two roots because the brief family (`HEAD.md`, the HOWTOs, `TEMPLATE.md`) was already under
#: `briefs/` before the move, and every brief that says `> **Standard:** briefs/HEAD.md` must keep
#: resolving to the same file it resolved to yesterday.
PROMOTED: dict[str, str] = {
    "HEAD": "briefs",
    "HOWTO-report": "briefs",
    "HOWTO-change": "briefs",
    "HOWTO-tooling": "briefs",
    "WORKLOG": "briefs",
    "ANSWERING": "briefs",
    "LANDING": "briefs",
    "TEMPLATE": "briefs",
    "WRITING": "briefs",
    "MANAGER": "",
    "LANE-RITUAL": "",
    "EXEMPLARS": "",
    "FRAMEWORK": "",
    "TOOLBELT": "",
    "CAPACITY": "",
    "DEVX-PLAN": "",
    "CONTEXT-PLAN": "",
    "STUDIES": "",
}

CANONICAL = Path("docs/harness")
PRIVATE = Path("harness-local/agent-workflow")
#: A pointer past five lines is a fork, not a pointer: it is the whole anti-duplication rule.
POINTER_MAX_LINES = 5
#: The read cut: under it a page is read whole; over it a five-line TL;DR comes first.
READ_CUT = 8 * 1024
TLDR_MARKER = "tl;dr"
#: Tracked trees that ship to a reader, so a citation there is a forwarding address, not a habit.
#: The root `conftest.py` is here because it is a page a stranger reads, not because it is a root.
LIVE_ROOTS = ("docs", "AGENTS.md", "conftest.py", "harness", "scripts")
#: Rendered evidence, not law: a report page is the record of one run, like a receipt. Its
#: `sources/` lines name the path as it was at the captured `# sha:` - a tree older than this move -
#: and editing them would forge the record they exist to be. `make report` re-renders the page.
GENERATED = ("harness/report/",)


@dataclass(frozen=True)
class Finding:
    """One defect, located: `path:line: message`, the shape a reader can open."""

    path: str
    line: int
    message: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.message}"


def old_path(sub: str, name: str) -> str:
    """The pre-move path of a promoted page, as a page or a habit would write it."""
    return str(PRIVATE / sub / f"{name}.md") if sub else str(PRIVATE / f"{name}.md")


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def _speaks(line: str) -> bool:
    """A line that says something: not blank, not an HTML comment."""
    stripped = line.strip()
    return bool(stripped) and not stripped.startswith("<!--")


def _tracked(root: Path) -> list[str]:
    """Tracked paths, staged files included, relative to `root`."""
    told = proc.run(["git", "ls-files", "--", *LIVE_ROOTS], cwd=root, timeout=GIT_BUDGET_S)
    if not told.ok:
        raise SystemExit(
            f"harness-docs: `git ls-files` failed in {root} (exit {told.code}): "
            f"{str(told.stderr).strip()}"
        )
    return [line for line in str(told.stdout).splitlines() if line.strip()]


def _pointer(root: Path, name: str) -> tuple[Path | None, list[Finding]]:
    """The one pointer for `name`, or the reason there is not exactly one."""
    # The exact pre-move path, not "whichever exists": `briefs/CAPACITY.md` is a lane's commission
    # and shares a name with the promoted capacity page, and two redirects for one rule is the
    # ambiguity this check exists to refuse.
    pointer = root / PRIVATE / PROMOTED[name] / f"{name}.md"
    if pointer.is_file():
        return pointer, []
    return None, [Finding(str(pointer.relative_to(root)), 1, f"no pointer for {name}")]


def check_pointers(root: Path) -> list[Finding]:
    """Checks 1 and 2: the pointer resolves, is short, and the page it names is the real one."""
    findings: list[Finding] = []
    if not (root / PRIVATE).is_dir():
        # A clone or CI: there are no pointers to read. The summary line says so; inventing 18
        # findings here would make the guard red on every tree that never had the private copy.
        return findings
    for name in PROMOTED:
        page = root / CANONICAL / f"{name}.md"
        if not page.is_file():
            findings.append(
                Finding(str(page.relative_to(root)), 1, f"canonical page for {name} is missing")
            )
            continue
        pointer, trouble = _pointer(root, name)
        findings += trouble
        if pointer is None:
            continue
        rel = str(pointer.relative_to(root))
        lines = _lines(pointer)
        spoke = [(number, text) for number, text in enumerate(lines, 1) if _speaks(text)]
        if len(spoke) > POINTER_MAX_LINES:
            over = spoke[POINTER_MAX_LINES][0]
            findings.append(
                Finding(
                    rel,
                    over,
                    f"pointer is {len(spoke)} lines of prose, not a redirect "
                    f"(max {POINTER_MAX_LINES}): a fork",
                )
            )
        if not any(f"docs/harness/{name}.md" in text for text in lines):
            findings.append(Finding(rel, 1, f"pointer never names docs/harness/{name}.md"))
        for sub in {PROMOTED[name], "briefs"}:
            old = old_path(sub, name)
            for number, text in enumerate(_lines(page), 1):
                if old in text:
                    findings.append(
                        Finding(
                            str(page.relative_to(root)),
                            number,
                            f"{name}.md cites its old path {old}: copied, not moved",
                        )
                    )
    return findings


def check_live_references(root: Path, tracked: list[str] | None = None) -> list[Finding]:
    """Check 3: nothing that ships still points at an old standard path."""
    findings: list[Finding] = []
    pointers = {
        str((root / PRIVATE / sub / f"{name}.md").relative_to(root))
        for name, sub in PROMOTED.items()
    }
    for rel in tracked if tracked is not None else _tracked(root):
        if rel in pointers or rel.startswith(GENERATED):
            continue
        path = root / rel
        if not path.is_file():
            continue
        for number, text in enumerate(_lines(path), 1):
            for name, sub in PROMOTED.items():
                for sub_text in {sub, "briefs"}:
                    old = old_path(sub_text, name)
                    if old in text:
                        findings.append(
                            Finding(
                                rel,
                                number,
                                f"live reference to the moved page: {old} -> "
                                f"docs/harness/{name}.md",
                            )
                        )
    return findings


def _tldr_block(lines: list[str]) -> tuple[int, int] | None:
    """(first line, line count) of the TL;DR paragraph, if it opens the page.

    The block is the paragraph that starts at the marker: five lines is the cut, and the prose that
    follows it is the page, not the signpost. Counting the whole preamble would have measured a
    23-line introduction and reported it as a bloated summary.
    """
    first_section = next(
        (number for number, text in enumerate(lines, 1) if text.startswith("## ")), len(lines) + 1
    )
    start = next(
        (
            number
            for number, text in enumerate(lines, 1)
            if TLDR_MARKER in text.lower() and number < first_section
        ),
        None,
    )
    if start is None:
        return None
    end = start
    while end < len(lines) and lines[end].strip():
        end += 1
    return start, end - start + 1


def check_read_cut(root: Path) -> tuple[list[Finding], int, int]:
    """Check 4: over the read cut, a five-line TL;DR comes before the first section."""
    findings: list[Finding] = []
    long_pages = 0
    for name in PROMOTED:
        page = root / CANONICAL / f"{name}.md"
        if not page.is_file():
            continue
        size = page.stat().st_size
        if size <= READ_CUT:
            continue
        long_pages += 1
        rel = str(page.relative_to(root))
        block = _tldr_block(_lines(page))
        if block is None:
            findings.append(
                Finding(
                    rel,
                    1,
                    f"{size} B is over the {READ_CUT} B read cut and no `**TL;DR:**` "
                    "opens the page",
                )
            )
        elif block[1] > POINTER_MAX_LINES:
            findings.append(
                Finding(
                    rel,
                    block[0],
                    f"the TL;DR is {block[1]} lines; five is the cut "
                    "(it is a signpost, not a summary)",
                )
            )
    return findings, len(PROMOTED) - long_pages, long_pages


def check(root: Path = ROOT, tracked: list[str] | None = None) -> tuple[list[Finding], str]:
    """Every check, and the one line that says what was measured. Never a green on nothing."""
    findings = check_pointers(root)
    findings += check_live_references(root, tracked)
    cut_findings, short, long_pages = check_read_cut(root)
    findings += cut_findings
    private_there = (root / PRIVATE).is_dir()
    pointers = (
        f"{len(PROMOTED)} pointers resolve (<= {POINTER_MAX_LINES} lines)"
        if private_there
        else f"0 pointers: no {PRIVATE}/ here, so the redirect half was not measured"
    )
    summary = (
        f"harness-docs: {pointers} · {short} pages under the {READ_CUT} B read cut · "
        f"{long_pages} over it with a TL;DR"
    )
    return findings, summary


def main(argv: list[str] | None = None) -> int:
    told = proc.run(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, timeout=GIT_BUDGET_S)
    if not told.ok:
        print(f"harness-docs: {ROOT} is not a checkout, so no page was measured", file=sys.stderr)
        return 2
    findings, summary = check()
    for finding in findings:
        print(finding)
    print(summary)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
