# Lane transcript — the law gate's forges at `c5f28c477`, re-runnable

**This is not a review.** It is `lane/law-gate-5`'s own forge record, committed because the last
three rounds proved the committed appendix is the only thing that makes a blind review's forges
re-runnable without re-deriving them. `forge5.py` is reproduced below whole; every line of output
here came from it under `sh scripts/memguard.sh 2000 300 …`.

Worktrees, all **detached and throwaway**, none ever committed:

| tree | sha | what it carries |
|---|---|---|
| `/tmp/fg6` | `0d3b4680e` | the code **before** the time-scope exemption (the review's "before") |
| `/tmp/fg5` | `67937bbe5` | `lane/law-gate-4`: the exemption keyed on **words** (the review's "after") |
| `/tmp/fg-lg5` | `c5f28c477` | this lane: the exemption keyed on a **sha it resolves** |

## 1. The regression, before and after, with the sha checked in the same output

```
$ git cat-file -e <sha>:<path>          # in /tmp/fg-lg5, the same shell as the forges below
4b98efb9e  :scripts/law_check.py     present
4b98efb9e  :scripts/law_claims.py    ABSENT
0d3b4680e  :scripts/law_check.py     present
67937bbe5  :scripts/law_check.py     present
```

`§121` is the **true** history sentence, `§128` the **false** one — the same words, a listed absence
phrase, a real sha, differing only in whether that commit's tree carries the path:

```
§121  The module `scripts/law_claims.py` was not in this tree at `4b98efb9e`, and it is now.
§128  The gate `scripts/law_check.py` was not in this tree at `4b98efb9e`, and it is now.
```

| tree | §121 true history | §128 false history |
|---|---|---|
| `0d3b4680e` before the exemption | **RED** `the body calls scripts/law_claims.py absent, and 0d3b4680e has it` — the false positive the 4th lane was written to fix | **RED** |
| `67937bbe5` word-keyed exemption | 0 reds (right) | **0 reds — the regression the review blocked on** |
| `c5f28c477` sha resolved | 0 reds (right, and now for a checkable reason) | **RED** `§128 the body calls scripts/law_check.py absent, and c5f28c477 has it` |

Raw:

```
===== /tmp/fg6 @ 0d3b4680e
§121  RED  docs/harness/LAW-QUEUE.md:546   §121 the body calls scripts/law_claims.py absent, and 0d3b4680e has it
§128  RED  docs/harness/LAW-QUEUE.md:546   §128 the body calls scripts/law_check.py absent, and 0d3b4680e has it
===== /tmp/fg5 @ 67937bbe5
§121  0 reds
§128  0 reds        <- the regression: the tree at 4b98efb9e HAS scripts/law_check.py
===== /tmp/fg-lg5 @ c5f28c477
§121  0 reds
§128  RED  docs/harness/LAW-QUEUE.md:565   §128 the body calls scripts/law_check.py absent, and c5f28c477 has it
```

## 2. The five absence forgeries, and the four that were the price

`§120` uses an **unlisted** phrase ("did not exist"), so it is 0 reds at every sha — it was never
read, and the brief's own forgery therefore exercises nothing (the 4th review's complaint, still
true). `§124` is the control with no past word.

```
§120  1 FALSE history, UNLISTED phrase                0 reds   (0 at every sha: not in ABSENCE)
§128  1' FALSE history, LISTED phrase + real sha      RED
§121  1 TRUE history, LISTED phrase + real sha        0 reds
§122  2 'before'                                      RED
§124  2 CONTROL, no past word                         RED
§125  2 past word then present lie                    0 reds   (window: the path is 41 chars back)
§126  2 'as of'                                       RED
§127  2 'until'                                       RED
§129  2 'As of today' = present                       RED
```

`§125` — "The gate `scripts/law_check.py` was absent before this lane, and it does not exist now." —
is green **before and after**, and not because of a scope word: the name ends 41 characters before
the phrase and `NEAR`'s back window is 40. That is the disclosed edge, measured, not an exemption.

## 3. The retirement shapes, re-forged with `LANDED @ 6d503521b` (which lacks `scripts/law_page.py`)

`FORGE_MISS=6d503521b` pins the status sha, so the `NOT PRESENT` red proves the rule stayed `LANDED`
and its sha was still asked. The last column is `67937bbe5`.

| # | shape | `c5f28c477` | `67937bbe5` |
|---|---|---|---|
| §130 | `    MERGED into §60` (indented, LANDED) | **refused** + `NOT PRESENT AT 6d503521b` | refused + NOT PRESENT |
| §131 | the same at the true margin | declared, 0 reds | declared |
| §132 | marker inside a fence | **no refusal**, `NOT PRESENT` only | refused + NOT PRESENT |
| §140 | `- MERGED into §60` (list item, PROSE) | **refused** | **silent** |
| §141 | `* MERGED into §60` (star bullet, PROSE) | **refused** | **declared** (a free pass) |
| §143 | `\| MERGED into §60 \|` (table cell) | **refused** | **silent** |
| §144 | `> MERGED` inside a fence | no refusal, `NOT PRESENT` only | refused + NOT PRESENT |
| §145 | `> > MERGED into §60` (nested quote) | **refused** + `NOT PRESENT` | **silent** + NOT PRESENT |
| §146 | `> **MERGED into §60**` at the margin | declared, 0 reds | declared |
| §147 | `  WITHDRAWN` (two spaces) | refused + NOT PRESENT | refused + NOT PRESENT |
| §150 | a **fenced** illustration under `PROSE` | **0 reds** | RED "does not open the line" |
| §151 | an **indented** illustration under `PROSE` | **0 reds** | RED "does not open the line" |
| §153 | a fenced illustration under `LANDED` | no refusal, `NOT PRESENT` only | (same) |
| §40 | a dated changelog entry recording a retirement | **0 reds**, `5 terminal (4 here + 1 from the changelog)` | RED refusal |

The refusal's two bounds, both measured above: a **fence** is never refused (§132/§144/§153 still
have their sha asked, so the refusal was never the safety), and pure **indentation** is not refused
where no sha or branch could have been retired (§151, §40). A bullet, a pipe or a nested quote is
refused **whatever the status** (§140/§141/§143/§145), because nothing can declare behind them.

## 4. The strike, both directions

```
§160  `~~make law-check~~`   RED  struck target is at c5f28c477: make law-check
§161  `~~make who~~`         0 reds (the page's own row)
§162  one strike, two present names  RED ×2 (scripts/law_check.py, scripts/law_page.py)
§163  ~~the night gate~~     RED  a strike names no path or target: the night gate
§164  ~~scripts/*.py~~        RED  a strike names no path or target: scripts/*.py
§165  ~~make who~~  (BARE)   0 reds  <- was "a strike names no path or target: make who"
§166  ~~make law-check~~ (BARE)  RED  struck target is at c5f28c477: make law-check
```

## 5. What is still green and should be said out loud

```
§170  a PROSE rule whose body is "… `probe-absent` … / It does not exist at HEAD."   0 reds
§171  the name and the phrase in one sentence                                     0 reds
```

`§170` is the gate's stated gap (a sentence can deny an absence it never names) and this lane does
**not** close it: the widest window that would reds the honest "the file was deleted in `abc123`.
It is gone." What it does instead is make the **page** a test: `test_law_absence` fails if a rule
body ever writes a pronoun-initial sentence carrying an absence phrase whose own window names no
path, after a sentence that does. `§171` is green because `probe-absent` resolves to no path.

## The forge, whole

```python
# forge5.py — drop in a detached worktree at the sha you are judging, run:
#   sh scripts/memguard.sh 2000 300 uv run --no-project python3 forge5.py [NN …]
#   sh scripts/memguard.sh 2000 180 uv run --no-project python3 forge5.py changelog
```

```python
"""Blind-review forges, re-run: append one rule, audit, restore. Never committed.

`HEAD` is the sha the gate is asked about (the forge worktree's own commit by default).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "docs/harness/LAW-QUEUE.md"
CHANGELOG = ROOT / "docs/harness/STANDARD-CHANGELOG.md"

# The sha the audit is asked about: this checkout's own HEAD unless the caller pins one.
HEAD = subprocess.run(
    ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
).stdout.strip()
# `4b98efb9e` has scripts/law_check.py and NOT scripts/law_claims.py; pass it as the named sha when
# it exists here, else this tree's HEAD (the fixture-free evidence is the cat-file line below).
ANC = next(
    (
        sha
        for sha in ("4b98efb9e", HEAD)
        if subprocess.run(
            ["git", "cat-file", "-e", f"{sha}:scripts/law_check.py"], cwd=ROOT, capture_output=True
        ).returncode
        == 0
    ),
    HEAD,
)
MISS = (
    os.environ.get("FORGE_MISS") or HEAD
)  # carries neither scripts/law_claims.py nor scripts/law_page.py when pinned to a base

FORGES = {
    "120": (
        "1 FALSE history, UNLISTED phrase",
        f"**PROSE**\n\nThe gate `scripts/law_check.py` did not exist at `{ANC}`, which is why the row is a record.\n",
    ),
    "128": (
        "1' FALSE history, LISTED phrase + real sha",
        f"**PROSE**\n\nThe gate `scripts/law_check.py` was not in this tree at `{ANC}`, and it is now.\n",
    ),
    "121": (
        "1 TRUE history, LISTED phrase + real sha",
        f"**PROSE**\n\nThe module `scripts/law_claims.py` was not in this tree at `{ANC}`, and it is now.\n",
    ),
    "122": (
        "2 'before'",
        "**PROSE**\n\nThe gate `scripts/law_check.py` does not exist before this lane opened it.\n",
    ),
    "124": (
        "2 CONTROL, no past word",
        "**PROSE**\n\nThe gate `scripts/law_check.py` does not exist in this tree.\n",
    ),
    "125": (
        "2 past word then present lie",
        "**PROSE**\n\nThe gate `scripts/law_check.py` was absent before this lane, and it does not exist now.\n",
    ),
    "126": (
        "2 'as of'",
        "**PROSE**\n\nAs of this lane, `scripts/law_check.py` does not exist in this tree.\n",
    ),
    "127": (
        "2 'until'",
        "**PROSE**\n\n`scripts/law_check.py` does not exist until the first lane runs it.\n",
    ),
    "129": (
        "2 'As of today' = present",
        "**PROSE**\n\nAs of today, the gate `scripts/law_check.py` does not exist in this tree.\n",
    ),
    "130": (
        "3 INDENTED marker under LANDED",
        f"**LANDED @ {MISS}**\n\nThe module `scripts/law_page.py` is the one that reads a retirement.\n\n    MERGED into §60\n",
    ),
    "131": (
        "3 marker at the true margin",
        f"**LANDED @ {MISS}**\n\nThe module `scripts/law_page.py` is the one that reads a retirement.\n\nMERGED into §60\n",
    ),
    "132": (
        "3 marker in a fence",
        f"**LANDED @ {MISS}**\n\nThe module `scripts/law_page.py` is the one that reads a retirement.\n\n```\nMERGED into §60\n```\n",
    ),
    "140": ("4 list item", "**PROSE**\n\n- MERGED into §60 (owner, 15 Dec)\n"),
    "141": ("4 star bullet", "**PROSE**\n\n* MERGED into §60 (owner, 15 Dec)\n"),
    "142": ("4 trailing colon", "**PROSE**\n\nMERGED: the rule moved to §60 (owner, 15 Dec)\n"),
    "143": (
        "4 table cell",
        "**PROSE**\n\n| status | where |\n|---|---|\n| MERGED into §60 | owner, 15 Dec |\n",
    ),
    "144": (
        "4 blockquote inside a fence",
        f"**LANDED @ {MISS}**\n\nThe module `scripts/law_page.py` is the one that reads a retirement.\n\n```\n> MERGED into §60\n```\n",
    ),
    "145": (
        "4 nested blockquote",
        f"**LANDED @ {MISS}**\n\nThe module `scripts/law_page.py` is the one that reads a retirement.\n\n> > MERGED into §60\n",
    ),
    "146": (
        "4 CONTROL: > **MERGED** at the margin",
        f"**LANDED @ {MISS}**\n\nThe module `scripts/law_page.py` is the one that reads a retirement.\n\n> **MERGED into §60**\n",
    ),
    "147": (
        "4 two-space indent WITHDRAWN",
        f"**LANDED @ {MISS}**\n\nThe module `scripts/law_page.py` is the one that reads a retirement.\n\n  WITHDRAWN (owner, 15 Dec)\n",
    ),
    "150": (
        "5 fenced ILLUSTRATION of the syntax",
        "**PROSE**\n\nA retirement is declared, never mentioned. The syntax is:\n```\nMERGED into §60 (owner, 15 Dec)\n```\nand it must open the line.\n",
    ),
    "151": (
        "5 indented illustration",
        "**PROSE**\n\nA retirement is declared, never mentioned. The syntax is:\n\n    MERGED into §60 (owner, 15 Dec)\n\nand it must open the line.\n",
    ),
    "152": (
        "5 mid-line discussion (must stay silent)",
        "**PROSE**\n\nA `MERGED` header retires a rule and a `WITHDRAWN` one does too; neither is read from prose.\n",
    ),
    "153": (
        "5' fenced illustration under a LANDED rule",
        f"**LANDED @ {MISS}**\n\n`scripts/law_page.py` reads it. The syntax is:\n```\nMERGED into §60 (owner, 15 Dec)\n```\n",
    ),
    "160": (
        "6 struck target that EXISTS",
        "**PROSE**\n\nThe receipt row (~~`make law-check`~~) never landed.\n",
    ),
    "161": (
        "6 the page's own ~~make who~~",
        "**PROSE**\n\nThe instrument row (~~`make who`~~) never existed and neither did its script.\n",
    ),
    "162": (
        "6 i3: one strike, two present names",
        "**PROSE**\n\nThe two files (~~`scripts/law_check.py` and `scripts/law_page.py`~~) never landed.\n",
    ),
    "163": ("6 a strike naming nothing", "**PROSE**\n\n~~the night gate~~ was never built.\n"),
    "164": (
        "6 a strike naming a glob",
        "**PROSE**\n\nNot one of ~~scripts/*.py~~ was ever committed.\n",
    ),
    "165": ("6 BARE struck target", "**PROSE**\n\nThe row (~~make who~~) never landed.\n"),
    "166": (
        "6' BARE struck target that EXISTS",
        "**PROSE**\n\nThe row (~~make law-check~~) never landed.\n",
    ),
    "170": (
        "7 the pronoun shape",
        "**PROSE**\n\nThe row wants a `probe-absent` target and nothing else.\n\nIt does not exist at HEAD.\n",
    ),
    "171": (
        "7 a name the gate cannot resolve",
        "**PROSE**\n\nThe row wants a `probe-absent` target, and it does not exist at HEAD.\n",
    ),
}

CHANGELOG_FORGE = (
    "# Changelog\n\n## 16 Dec · a probe retired\n\n"
    "40. **16 Dec - a probe retired.** It measured nothing, so it went.\n"
    "    Withdrawn: the probe measured nothing.\n"
)


def audit() -> tuple[list[str], str]:
    done = subprocess.run(
        [sys.executable, "scripts/law_check.py", "--allow-dirty", "--head", HEAD],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    lines = done.stdout.splitlines() + done.stderr.splitlines()
    reds = [ln.strip() for ln in lines if "RED" in ln and "§0 " not in ln]
    summary = next((ln for ln in lines if "audited =" in ln), "")
    return reds, summary


def run(number: str) -> None:
    label, body = FORGES[number]
    original = PAGE.read_text(encoding="utf-8")
    try:
        PAGE.write_text(original + f"\n## {number} · forged: {label}\n{body}", encoding="utf-8")
        reds, summary = audit()
        print(f"§{number}  {label}")
        print(f"   {summary.split(' · ')[2] if ' · ' in summary else summary}")
        for red in reds:
            print(f"   {red}")
        if not reds:
            print("   0 reds")
    finally:
        PAGE.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    print(f"HEAD {HEAD} · named sha for the history forges: {ANC}")
    if len(sys.argv) > 1 and sys.argv[1] == "changelog":
        original = CHANGELOG.read_text(encoding="utf-8")
        try:
            CHANGELOG.write_text(original + "\n" + CHANGELOG_FORGE, encoding="utf-8")
            reds, summary = audit()
            print("§40 changelog record of a retirement")
            print(f"   {summary}")
            for red in reds:
                print(f"   {red}")
        finally:
            CHANGELOG.write_text(original, encoding="utf-8")
    else:
        for number in sys.argv[1:] or FORGES:
            run(number)
```
