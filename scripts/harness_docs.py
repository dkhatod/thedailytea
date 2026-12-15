"""The standard lives in `docs/harness/` once; this proves there is no second home.

Owner ruling 14 Dec 2026 (MANAGER.md sec "Break-first"): the harness standard (`HEAD.md`, the
`HOWTO-*`, `WORKLOG.md`, `WRITING.md` and the rest) is canonical in tracked `docs/harness/`, and the
paths it was moved from under `harness-local/agent-workflow/` are **gone**, not pointers. A pointer
is a shim - an empty file that exists only so a stale reference keeps resolving - and the same sweep
that deleted it repointed every reference to `docs/harness/`. So a file standing at an old path is a
**copy that came back**, and the shape refused is two homes for one rule. Three mechanical checks,
each a path with a line number or nothing:
1. **no second home** - none of the promoted names exists at the path it was moved from, and the
   tracked page each one moved to exists. The path is recorded per name rather than discovered:
   `briefs/CAPACITY.md` is a lane's commission that shares a name with the promoted capacity page,
   and two homes for one rule is the ambiguity this refuses.
2. **live references repointed** - a tracked file under `docs/`, `AGENTS.md`, `harness/`, `scripts/`
   or the root `conftest.py` that still names an old path is a finding with its line number. Both
   forms count: the long one (`harness-local/agent-workflow/` + the name) and the short one
   (`briefs/<name>.md`), which is what the standard, the briefs and the `Makefile` actually wrote
   and which resolved to the private copy until the sweep. Short form is checked only for the
   brief family: a bare `HEAD.md` is a filename a page may quote, and `briefs/CAPACITY.md` is a
   lane's commission, not a second home. The fix is a repoint, not an exemption
   (`STANDARD.md` sec 5b). Rendered evidence under `harness/report/` is the one carve-out, because
   its `sources/` lines name the path as it was at the captured `# sha:`.
3. **the read cut** - the standard's only mechanical length (owner ruling 14 Dec: no byte cap). A
   page read whole stays under 8 KB; a longer one opens with a five-line `**TL;DR:**` before its
   first section, so a reader who stops there knows where to jump. No page fails for being long,
   and no page is asked to be short.

Exit: 0 every check ran and found nothing; 1 findings; 2 not a checkout, so nothing was measured.

A fresh clone and CI have no `harness-local/` (`.gitignore:12`): check 1 has nothing to read.
That is named on the summary line - `0 old paths readable, no harness-local/` - not passed
silently, because a green that measured nothing is the failure this repository keeps paying for.
a green that measured nothing is the failure this repository keeps paying for.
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

#: The promoted set: name -> the `harness-local/agent-workflow/` subdirectory it was moved FROM.
#: The map records where a copy must NOT be, so it cannot keep a redirect alive: two roots because
#: the brief family (`HEAD.md`, the HOWTOs, `TEMPLATE.md`) sat under `briefs/` before the move, so
#: `briefs/<name>.md` is the short form a page writes and the sweep had to repoint.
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
    "STANDARD-CHANGELOG": "briefs",
    "MANAGER": "",
    "LANE-RITUAL": "",
    "EXEMPLARS": "",
    "FRAMEWORK": "",
    "TOOLBELT": "",
    "CAPACITY": "",
    "DEVX-PLAN": "",
    "CONTEXT-PLAN": "",
    "STUDIES": "",
    "PLACEMENT": "",
    "ADOPTION": "",
    "REVIEW": "",
    "BETA": "",
    "INCREMENTAL": "",
    "FLAKES": "",
    # Promoted 15 Dec (owner decision (A), lane `law-track`): the queue was the last page lanes
    # treat as law and `git` did not track it, so `law_check.py` audited whichever copy the
    # tree happened to hold - `9 reds, exit 2` in one worktree and `0 reds, exit 0` in another,
    # 40 minutes apart. Registering it here is what makes the old copy a **red** rather than a
    # deletion one lane remembered to do: `harness-local/` is gitignored, so no commit can carry
    # that deletion, and this check is the only place it can be enforced (LAW-QUEUE 74).
    "LAW-QUEUE": "",
}
#: Three rows left this map on 15 Dec with the pages themselves (`GAMEPLAN`, `SELFHOSTING`,
#: `VALUE`, pruned by e6b7a216c): a deleted page is not a *moved* page, and the row kept for it
#: redded `check_absence` on every dev tree -- "canonical page for GAMEPLAN is missing" -- so a
#: decision the owner made read as drift. `test_every_promoted_page_still_exists` holds the line.

CANONICAL = Path("docs/harness")
PRIVATE = Path("harness-local/agent-workflow")
#: Five lines is the signpost cut: a TL;DR longer than this is a summary, not a signpost.
SIGNPOST_MAX_LINES = 5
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


def old_forms(name: str) -> set[str]:
    """Every way a page writes this name's pre-move path: the long form, and the short one.

    The long form is the path that must not exist. The short form (`briefs/<name>.md`) is what the
    standard, the briefs and the `Makefile` actually write, and it resolved to that path until the
    sweep; matching it is the point. It is added only for the brief family: `MANAGER.md` has no
    pre-move short form under `briefs/`, and a bare `HEAD.md` is a filename, not a path.
    """
    sub = PROMOTED[name]
    forms = {old_path(sub, name)}
    if sub == "briefs":
        forms.add(f"briefs/{name}.md")
    return forms


def _tracked(root: Path) -> list[str]:
    """Tracked paths, staged files included, relative to `root`."""
    told = proc.run(["git", "ls-files", "--", *LIVE_ROOTS], cwd=root, timeout=GIT_BUDGET_S)
    if not told.ok:
        raise SystemExit(
            f"harness-docs: `git ls-files` failed in {root} (exit {told.code}): "
            f"{str(told.stderr).strip()}"
        )
    return [line for line in str(told.stdout).splitlines() if line.strip()]


def check_absence(root: Path) -> list[Finding]:
    """Check 1: every page moved to `docs/harness/`, and nothing stands where it used to be."""
    findings: list[Finding] = []
    if not (root / PRIVATE).is_dir():
        # A clone or CI: there is no private tree, so no old path can be read. The summary line
        # says so; inventing findings here would make the guard red on every tree that never had it.
        return findings
    for name, sub in PROMOTED.items():
        page = root / CANONICAL / f"{name}.md"
        if not page.is_file():
            findings.append(
                Finding(str(page.relative_to(root)), 1, f"canonical page for {name} is missing")
            )
        # The exact pre-move path, not "whichever exists": `briefs/CAPACITY.md` is a lane's
        # commission and shares a name with the promoted capacity page, and a finding there would
        # tell a lane to delete its own brief.
        old = root / old_path(sub, name)
        if old.is_file():
            findings.append(
                Finding(
                    str(old.relative_to(root)),
                    1,
                    f"a copy of {name} is back at the path it moved from: the standard lives once, "
                    f"in docs/harness/{name}.md - delete this file and repoint references to it",
                )
            )
    return findings


def check_live_references(root: Path, tracked: list[str] | None = None) -> list[Finding]:
    """Check 3: nothing that ships still points at an old standard path."""
    findings: list[Finding] = []
    forms = {name: old_forms(name) for name in PROMOTED}
    for rel in tracked if tracked is not None else _tracked(root):
        if rel.startswith(GENERATED):
            continue
        path = root / rel
        if not path.is_file():
            continue
        for number, text in enumerate(_lines(path), 1):
            for name, olds in forms.items():
                hit = next((old for old in sorted(olds) if old in text), None)
                if hit is not None:
                    findings.append(
                        Finding(
                            rel,
                            number,
                            f"live reference to the moved page: {hit} -> docs/harness/{name}.md",
                        )
                    )
    return findings


def _opens_with_tldr(text: str) -> bool:
    """The signpost itself, not prose that mentions one.

    A page describing this rule ("a page that needs more opens with a five-line `**TL;DR:**`") would
    otherwise *pass* the mark check by naming it, and a page describing the read cut would *fail* it
    on the sentence that explains the rule. Both were measured on `docs/harness/HEAD.md`, which
    reports its own rule. The marker has to open the line, after any emphasis characters.
    """
    return text.strip().lstrip("*_ ").lower().startswith(TLDR_MARKER)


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
            if _opens_with_tldr(text) and number < first_section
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
        elif block[1] > SIGNPOST_MAX_LINES:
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
    findings = check_absence(root)
    findings += check_live_references(root, tracked)
    cut_findings, short, long_pages = check_read_cut(root)
    findings += cut_findings
    private_there = (root / PRIVATE).is_dir()
    absent = (
        f"{len(PROMOTED)} old paths stay deleted"
        if private_there
        else f"0 old paths readable: no {PRIVATE}/ here, so the deletion half was not measured"
    )
    summary = (
        f"harness-docs: {absent} · {short} pages under the {READ_CUT} B read cut · "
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
