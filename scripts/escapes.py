"""`scripts/escapes.py`: escapes per landed gate, per week — does the harness work?

`recon/GAMEPLAN.md` opens with two numbers and calls this one "now unmeasured": for every gate
that lands, how many defects of the class it was landed to kill still reach the tree. Nothing
here is a hand-kept list of escapes. The defects are the rows of `evidence/reds.jsonl`, the
review findings are the rows of `evidence/reviews.jsonl`, the landed gates are
`scripts/explain_gates.py`'s catalogue, and "the guard existed at that sha" is asked of git —
`git show <sha>:<path>` for a test's file (its name parsed by `ast` there), `git show
<sha>:Makefile` for a `make` target — never assumed from what the catalogue claims today.

**The criterion, in one sentence** (the same sentence `CRITERION` prints on every run). An
escape is a defect in `evidence/reds.jsonl` whose reporting guard — the suite test a `source:
"red"` row names (its file there, and the test's name defined in it when the row gives one), or
the `make <target>` / `scripts/<name>.py` gate a `source: "review"` row's `found_by` citation
resolves to, where a catalogue gate declares that target or runs that script — already existed in
the tree at the sha the defect entered (`introduced_at`), so a gate covering that class was there
and the defect landed anyway.

**The word is gate, and it is bound to the catalogue.** A helper target that happens to exist in
the Makefile, a `ci`-kind gate id reused as a `make` target, a script a gate recipe only echoes,
comments or merely names to a program that does not run it (`ls`, `grep`, `test -f` — only a
runner runs its file argument), and a test name its file only quotes in a docstring are all text,
not a gate: gap lines, never escapes. `introduced_at` is a **hex sha**, never a ref — `HEAD`
resolves to today's commit, and a reading about the sha a defect entered cannot ask about today.

**What the ledgers cannot decide, and why it is printed.** A row carries no gate to blame when
its entry sha is absent, `unknown` or not a hex sha (no tree to ask about), when a review row's
`found_by` cites only the review that found it (the ledger's own word for that is "no test reports
it"), when the guard the row names is not in this tree, or when it is in the tree but is no
gate the catalogue declares. Those rows are counted and printed and never folded into the
numerator: the reading is a **LOWER BOUND** over decidable rows and the top line says so.
`0 of 0 measured` is not `0 escapes` — an unreadable ledger, a window that holds no defect, or a
window whose every row is undecided exits **2**.

**Three denominators, each printed beside the number.** defects observed in the window (reds
opened in it plus any live review finding with no reds row), the landed gates in the window
(`make`/`ci` catalogue gates whose landing sha is an ancestor of the sha read at and whose commit
date is in the window), and the window's length in weeks. `escapes per landed gate per week`
divides by the last two; with no gate landed the rate is not computable, the escapes still print.

**A class is the guard, not the defect.** One row per reporting guard — the thing a gate should
kill — because the class that recurs is the finding and a defect is one instance of it.

`--root DIR` reads the ledgers and git of another tree (the pair is one argument, the same rule
`reviews.py` keeps between its two ledgers). `--since`/`--until` are bare dates, `YYYY-MM-DD`,
and default to the span the reds ledger covers, which is printed. Any other argument is a
refusal.
"""

from __future__ import annotations

import ast
import datetime as dt
import re
import shlex
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
for _path in (str(ROOT), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import makefile_census  # noqa: E402  # pyrefly: ignore[missing-import]
import reds  # noqa: E402  # pyrefly: ignore[missing-import]
import reviews  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

#: The two ledgers, as one pair: a defect lives only in the reds ledger, which is the only place a
#: review finding is tracked (`reviews.py` keeps the same split).
REDS = ("evidence", "reds.jsonl")
REVIEWS = ("evidence", "reviews.jsonl")

#: The criterion, one sentence, printed as a line of every reading: a number a reader cannot restate
#: as a rule is a number nobody can argue with.
CRITERION = (
    "an escape is a defect in evidence/reds.jsonl whose reporting guard — the suite test a "
    "`source: red` row names (its file there, and the test's name defined in it when the row "
    "gives one), or the `make <target>` / `scripts/<name>.py` gate a `source: review` row's "
    "`found_by` citation resolves to, where a catalogue gate declares that target or runs that "
    "script — already existed in the tree at the sha the defect entered (`introduced_at`), so a "
    "gate covering that class was there and the defect landed"
)

#: A bare date, the only thing a window bound may be: an ISO stamp compares as a string and an
#: unvalidated bound discards nothing (`adoption.py` paid for that lesson).
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

#: A hex sha, the only thing `introduced_at` may be. `HEAD` and a branch name are refs that resolve
#: to today's commit, and a reading about the sha a defect entered cannot ask git about today.
SHA = re.compile(r"^[0-9a-fA-F]{7,40}$")

#: A `make` target at the head of a line in a Makefile at some sha. `reds.GATE_REF` parses a
#: citation (`make <target>`); this reads the recipe list the target has to be in to exist there.
MAKEFILE_TARGET = re.compile(r"^(?P<target>[\w][\w.-]*):", re.MULTILINE)


def _git(root: Path, *args: str) -> tuple[int, str]:
    """`git` in `root`: its exit code and stdout, never a traceback; an absent git is code != 0.

    `harness.core.proc.run` rather than `subprocess`, because the primitive-duplication guard owns
    how many raw runners `scripts/` carries and its answer is "no new ones".
    """
    done = proc_run(("git", *args), cwd=root, timeout=60)
    return done.code, str(done.stdout or "")


def _at(root: Path, sha: str) -> bool:
    """Whether `sha` is a commit in the tree being read."""
    code, _ = _git(root, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")
    return code == 0


def _day(value: object) -> str:
    """The `YYYY-MM-DD` a ledger writes, or `""`: the unit a window is bounded in."""
    said = str(value or "").strip()[:10]
    return said if DATE.match(said) else ""


def _head(root: Path) -> str:
    """The sha this reading is taken at, or `""` when the tree has no commit."""
    code, out = _git(root, "rev-parse", "--short=9", "HEAD")
    return out.strip() if code == 0 else ""


def _dirty(root: Path) -> bool:
    """Whether the checkout has changes: a reading holds, but names a tree that is not a sha."""
    code, out = _git(root, "status", "--porcelain")
    return code == 0 and bool(out.strip())


@dataclass(frozen=True)
class Guard:
    """The reporting guard a defect's own row names: the thing that should have killed its class.

    `kind` is `test` (a suite test a `red` row names — `ref` the file and `test` the name inside
    it, when the row gives one), `make` (a Makefile target a `review` row cites) or `script` (the
    `scripts/<name>.py` a `review` row cites). A `test` is the reporting gate a `red` row points
    at; the other two must be a gate the catalogue declares, which `not_a_gate` asks.
    """

    kind: str  # "test" (a suite test) | "make" (a Makefile target) | "script" (a gate script)
    ref: str  # the test's file, the target, or the script path
    test: str = ""  # the test's name inside `ref`, when the row names one

    @property
    def label(self) -> str:
        said = f"make {self.ref}" if self.kind == "make" else self.ref
        return f"{said}::{self.test}" if self.test else said

    def present(self, root: Path) -> bool:
        """Whether this guard is in the tree read today — a guard the ledger cannot name is a shape
        problem, not an escape and not a gate that came later."""
        try:
            text = (root / "Makefile" if self.kind == "make" else root / self.ref).read_text(
                encoding="utf-8"
            )
        except OSError:
            return False
        if self.kind == "make":
            return any(found["target"] == self.ref for found in MAKEFILE_TARGET.finditer(text))
        return not self.test or _defines(text, self.test)

    def existed_at(self, root: Path, sha: str) -> bool:
        """Whether this guard was in the tree at `sha`: the git question, not a catalogue claim.

        The text is read out of git, not off the working tree: a named test has to be defined in
        the file *at that sha*, because a file that held a different set of tests then is not the
        guard the row names.
        """
        path = "Makefile" if self.kind == "make" else self.ref
        code, text = _git(root, "show", f"{sha}:{path}")
        if code != 0:
            return False
        if self.kind == "make":
            return any(found["target"] == self.ref for found in MAKEFILE_TARGET.finditer(text))
        return not self.test or _defines(text, self.test)


def _defines(text: str, name: str) -> bool:
    """Whether the Python source defines `name`: parsed, so a `def` in a docstring is no def."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return False
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    return any(isinstance(node, kinds) and node.name == name for node in ast.walk(tree))


def guard_of(row: dict[str, Any], root: Path = ROOT) -> Guard | None:
    """The guard a reds row names, from its own fields and nothing else.

    A `red` row names the test that reports it: a suite and a test, as a file (`scripts/tests` +
    `test_x.py`) or as a file and a name inside it (`scripts/tests/test_x.py` +
    `test_the_case`). A `review` row names, in `found_by`, the gate (`make <target>`) or the script
    that gate runs (`scripts/<name>.py`) — the two citation forms the ledger documents. A path
    outside `scripts/` is a location, not a guard, and a citation of the review that found the
    defect names no guard at all: nothing in the tree reports that class.
    """
    if row.get("source") == "red":
        suite = str(row.get("suite") or "").strip()
        test = str(row.get("test") or "").strip()
        if suite.endswith(".py"):
            # A suite that is itself a file names the test by function or class inside it; a
            # `test` that is a filename is the file the row names, not a name inside another.
            named = "" if not test or test.endswith(".py") else test
            return Guard("test", suite, named)
        if suite and test:
            return Guard("test", f"{suite}/{test if test.endswith('.py') else f'{test}.py'}")
        return Guard("test", suite) if suite else None
    for said in reds.citations(str(row.get("found_by") or "")):
        if found := reds.GATE_REF.match(said):
            return Guard("make", found["target"])
        if found := reds.COMMAND_SCRIPT.match(said):
            name = found["name"]
            path = name if "/" in name else f"scripts/{name}.py"
            if path.startswith("scripts/") and (root / path).is_file():
                return Guard("script", path)
    return None


@dataclass(frozen=True)
class Defect:
    """One reds row in the window, and the most the tree can say about whether it escaped."""

    id: str
    source: str
    opened: str
    entered: str  # `introduced_at` as the ledger writes it, or ""
    guard: Guard | None
    existed: bool | None  # None = the ledgers and git cannot decide
    gap: str  # "" when decided; else why no gate can be blamed

    @property
    def escape(self) -> bool:
        return self.existed is True


@dataclass(frozen=True)
class Gate:
    """One catalogue gate: its name, the commit that landed it, and the command it runs."""

    id: str
    sha: str
    kind: str = "make"  # "make" | "ci"
    runs: str = ""  # the gate's reproduced command, the catalogue's own word for what it runs


def catalogue() -> tuple[Gate, ...]:
    """The gates this tree can blame: `explain_gates.GATES` of kind `make` or `ci`.

    `prep` prepares a gate and `tool` (`observe`) answers no yes/no question, so neither is a gate a
    defect escaped from. Imported inside the function on purpose: a fixture tree reads its own
    ledger pair and needs no catalogue of this repository's.
    """
    import explain_gates  # pyrefly: ignore[missing-import]  # a sibling script; catalogue owner

    return tuple(
        Gate(gate.id, gate.sha, gate.kind, gate.reproduce)
        for gate in explain_gates.GATES
        if gate.kind in ("make", "ci")
    )


#: Shell operators that end one command.
SEPARATOR = frozenset({";", "&&", "||", "|", "&", "(", ")"})


def _executed(line: str, script: str) -> bool:
    """Whether a shell line runs `script`: as its own command, or as a runner's file argument."""
    line = re.sub(r"^[@+-]+", "", line.strip())
    lex = shlex.shlex(line, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = "#"
    try:
        words = list(lex)
    except ValueError:
        words = line.split("#", 1)[0].split()
    command: list[str] = []
    for word in [*words, ";"]:
        if word not in SEPARATOR:
            command.append(word)
            continue
        run = [str(Path(one)) for one in command if not re.match(r"^[A-Za-z_]\w*=", one)]
        if (inner := makefile_census.shell_command(run)) is not None and _executed(inner, script):
            return True
        cut = -1 if inner is not None else (run.index(script) if run and script in run else -1)
        runs_it = cut > 0 and not makefile_census.reads_only(run[: cut + 1])
        if cut == 0 or (runs_it and makefile_census.RUNNER.match(Path(run[0]).name)):
            return True
        command = []
    return False


def _runs(gate: Gate, script: str, root: Path) -> bool:
    """Whether a catalogue gate executes `script`: its make target's recipe, or a `ci` reproduce."""
    if gate.kind == "make":
        try:
            text = (root / "Makefile").read_text(encoding="utf-8")
        except OSError:
            text = ""
        lines = makefile_census.recipe_lines(text, gate.id)
    elif gate.kind == "ci":
        lines = tuple(str(gate.runs or "").splitlines())
    else:
        return False
    return any(_executed(line, script) for line in lines)


def not_a_gate(guard: Guard, gates: Sequence[Gate], root: Path) -> str:
    """Why the thing a `review` row cites is no gate, or `""` when a catalogue gate is behind it.

    The criterion's word is **gate**: a helper target that happens to exist in the Makefile, and a
    script no gate runs, are both in the tree and neither would have caught anything. A `test` a
    `red` row names is the reporting gate by being a test in its suite (its own rule is that the
    file defines it at the sha); the other two have to be a gate the catalogue declares.
    """
    if guard.kind == "test":
        return ""
    if guard.kind == "make":
        if any(gate.id == guard.ref and gate.kind == "make" for gate in gates):
            return ""
        return f"the guard the row names ({guard.label}) is not a catalogue gate"
    if any(_runs(gate, guard.ref, root) for gate in gates):
        return ""
    return f"the guard the row names ({guard.label}) is run by no catalogue gate"


@dataclass
class Answer:
    """The reading: the rows, the window, the gates and the three denominators."""

    root: Path
    sha: str
    dirty: bool
    since: str
    until: str
    days: int
    defects: list[Defect]
    findings_in_window: int = 0
    findings_linked: int = 0
    findings_set_aside: int = 0
    findings_live: int = 0
    findings_undated: int = 0
    gates_in_window: list[str] = field(default_factory=list)
    gates_existed: int = 0

    @property
    def observed(self) -> int:
        """Defects the ledgers record in the window: reds rows, plus live review findings."""
        return len(self.defects) + self.findings_live

    @property
    def decided(self) -> list[Defect]:
        """The rows where the ledgers and git can answer: the only denominator the numerator has."""
        return [one for one in self.defects if one.existed is not None]

    @property
    def escaped(self) -> list[Defect]:
        return [one for one in self.decided if one.escape]

    @property
    def gaps(self) -> dict[str, int]:
        """Why each undecided row is undecided, counted — the gap is part of the reading."""
        out: dict[str, int] = {}
        for one in self.defects:
            if one.existed is None:
                out[one.gap] = out.get(one.gap, 0) + 1
        return out

    @property
    def weeks(self) -> float:
        return self.days / 7.0

    @property
    def rate(self) -> float | None:
        """Escapes per landed gate per week: `None` when no gate landed in the window."""
        span = self.weeks * len(self.gates_in_window)
        return len(self.escaped) / span if span > 0 else None

    def measured(self) -> bool:
        """Whether there is a number here at all: observed defects AND at least one decided row."""
        return self.observed > 0 and len(self.decided) > 0

    def classes(self) -> list[tuple[str, int, int, int]]:
        """One row per reporting guard: (label, escapes, decided, defects), worst first."""
        rows: dict[str, list[int]] = {}
        for one in self.defects:
            label = one.guard.label if one.guard else "(no guard named)"
            cell = rows.setdefault(label, [0, 0, 0])
            cell[2] += 1
            if one.existed is not None:
                cell[1] += 1
            if one.escape:
                cell[0] += 1
        ordered = sorted(rows.items(), key=lambda item: (-item[1][0], -item[1][2], item[0]))
        return [(label, cell[0], cell[1], cell[2]) for label, cell in ordered]


def read(
    root: Path = ROOT,
    since: str = "",
    until: str = "",
    gates: Sequence[Gate] | None = None,
) -> Answer | None:
    """The reading, or `None` when a ledger cannot be read: an absence a caller refuses on.

    The window is inclusive on both dates and defaults to the span the reds ledger covers, so a run
    with no flags measures the nights the ledger holds and prints the window it used.
    """
    try:
        red_rows = reds.read(root / Path(*REDS))
        review_rows = reviews.read(root / Path(*REVIEWS))
    except (OSError, ValueError):
        return None

    opened = [day for day in (_day(row.get("opened")) for row in red_rows) if day]
    start = since or (min(opened) if opened else "")
    end = until or (max(opened) if opened else "")
    days = 0
    if DATE.match(start) and DATE.match(end) and start <= end:
        days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days + 1

    defects: list[Defect] = []
    known = catalogue() if gates is None else tuple(gates)
    for row in red_rows:
        day = _day(row.get("opened"))
        if not day or not (start <= day <= end):
            continue
        entered = str(row.get("introduced_at") or "").strip()
        guard = guard_of(row, root)
        existed: bool | None = None
        gap = ""
        if not entered or entered == "unknown":
            gap = "no entry sha (introduced_at absent or unknown)"
        elif not SHA.match(entered):
            gap = f"entry sha {entered!r} is not a hex sha"
        elif not _at(root, entered):
            gap = f"entry sha {entered} is not a commit in this tree"
        elif guard is None:
            gap = "no reporting guard named in the row"
        elif not guard.present(root):
            gap = f"the guard the row names ({guard.label}) is not in this tree"
        else:
            gap = not_a_gate(guard, known, root)
            if not gap:
                existed = guard.existed_at(root, entered)
        defects.append(
            Defect(
                id=str(row.get("id") or "?"),
                source=str(row.get("source") or ""),
                opened=day,
                entered=entered,
                guard=guard,
                existed=existed,
                gap=gap,
            )
        )

    tracked = {str(row.get("id")) for row in red_rows if row.get("id")}
    findings = linked = set_aside = live = undated = 0
    for row in review_rows:
        found = list(row.get("findings") or [])
        day = _day(row.get("at"))
        if not day:
            undated += len(found)
            continue
        if not (start <= day <= end):
            continue
        findings += len(found)
        addressed = set(row.get("addressed") or [])
        for index, one in enumerate(found):
            ref = str((one.get("ref") if isinstance(one, dict) else "") or "")
            if ref and ref in tracked:
                linked += 1
            elif row.get("backfilled") or index in addressed:
                set_aside += 1
            else:
                live += 1

    read_sha = _head(root)
    landed: list[str] = []
    existed_gates = 0
    for gate in known:
        if not gate.sha or not _at(root, gate.sha):
            continue
        if not read_sha or _git(root, "merge-base", "--is-ancestor", gate.sha, "HEAD")[0] != 0:
            continue
        existed_gates += 1
        code, day_text = _git(root, "show", "-s", "--format=%cs", gate.sha)
        gate_day = _day(day_text) if code == 0 else ""
        if gate_day and start and end and start <= gate_day <= end:
            landed.append(gate.id)

    return Answer(
        root=root,
        sha=read_sha,
        dirty=_dirty(root),
        since=start,
        until=end,
        days=days,
        defects=defects,
        findings_in_window=findings,
        findings_linked=linked,
        findings_set_aside=set_aside,
        findings_live=live,
        findings_undated=undated,
        gates_in_window=landed,
        gates_existed=existed_gates,
    )


# --- the page -----------------------------------------------------------------------------------


def rate_line(answer: Answer) -> str:
    """The number on one line with both its numerator and its denominator, never a bare count."""
    if not answer.measured():
        return (
            f"escapes: NOT MEASURED — {len(answer.escaped)} of {len(answer.decided)} decidable "
            f"defects (of {answer.observed} observed in the window), so there is no number: "
            "`0 of 0` is not `0 escapes`"
        )
    if answer.rate is None:
        tail = "no gate landed in the window, so the per-gate-week rate is not computable"
    else:
        tail = (
            f"{answer.rate:.2f} escapes per landed gate per week "
            f"({len(answer.escaped)} / {len(answer.gates_in_window)} gates landed over "
            f"{answer.weeks:.3f} weeks)"
        )
    return (
        f"escapes: {len(answer.escaped)} of {len(answer.decided)} decidable defects "
        f"(of {answer.observed} observed in the window) — LOWER BOUND · {tail}"
    )


def window_line(answer: Answer) -> str:
    """The window and the sha it was read at: a rate without both is not a reading."""
    state = "dirty tree" if answer.dirty else "clean"
    unit = "day" if answer.days == 1 else "days"
    return (
        f"window: {answer.since}..{answer.until} ({answer.days} {unit}) · "
        f"read at {answer.sha or '?'} ({state})"
    )


def criterion_line() -> str:
    return f"criterion: {CRITERION}"


def classes_table(answer: Answer) -> list[str]:
    """One row per guard — the class a gate should kill — not one row per defect."""
    rows = answer.classes()
    lines = ["one row per guard (the class a gate should kill), not per defect:"]
    if not rows:
        return [*lines, "  (no defect in the window)"]
    width = max(len("guard"), *(len(label) for label, *_ in rows))
    lines.append(f"  {'guard':<{width}}  {'escapes':>7}  {'decided':>7}  {'defects':>7}")
    for label, escapes, decided, total in rows:
        lines.append(f"  {label:<{width}}  {escapes:>7}  {decided:>7}  {total:>7}")
    return lines


def escape_lines(answer: Answer) -> list[str]:
    """Each escape naming the guard that was there and the sha the defect entered at."""
    lines = ["escapes: the guard a row names, and the sha it already existed at:"]
    ordered = sorted(answer.escaped, key=lambda row: (row.guard.label if row.guard else "", row.id))
    for one in ordered:
        guard = one.guard.label if one.guard else "?"
        lines.append(f"  {one.id} · entered {one.entered} · {guard} existed there")
    if not answer.escaped:
        lines.append("  none — a reading about the decidable rows, not about the ledger")
    return lines


def denominators(answer: Answer) -> list[str]:
    """The three denominators, each a sentence: what was counted, what was set aside, and why."""
    return [
        f"defects observed: {answer.observed} = {len(answer.defects)} reds opened in the window + "
        f"{answer.findings_live} live review finding(s) with no reds row",
        f"review findings in the window: {answer.findings_in_window} "
        f"({answer.findings_linked} already a reds row, {answer.findings_set_aside} on a "
        f"backfilled or addressed review; {answer.findings_undated} finding(s) on reviews with no "
        "`at` date cannot be placed in any window)",
        f"gates landed in the window: {len(answer.gates_in_window)} of {answer.gates_existed} "
        f"catalogue gates that existed at {answer.sha or '?'} (kind make/ci, landing sha an "
        f"ancestor of {answer.sha or '?'}, commit date in the window)",
    ]


def gap_lines(answer: Answer) -> list[str]:
    """What the data cannot decide, and which rows are not escapes because the guard came later."""
    total = sum(answer.gaps.values())
    lines = [f"where the data cannot decide: {total} of {len(answer.defects)} reds rows"]
    for reason, count in sorted(answer.gaps.items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"  {count:>3}  {reason}")
    no_guard = sum(1 for one in answer.defects if one.guard is None)
    if no_guard:
        lines.append(f"  ({no_guard} of the {total} name no reporting guard at all)")
    later = [one for one in answer.decided if not one.escape]
    if later:
        lines.append("not escapes: the guard the row names was absent at the sha it entered:")
        for one in sorted(later, key=lambda row: row.id):
            guard = one.guard.label if one.guard else "?"
            lines.append(f"  {one.id} · entered {one.entered} · {guard} absent there")
    return lines


def render(answer: Answer) -> str:
    """The page: the line, window and criterion, then classes, denominators and gaps."""
    lines = [rate_line(answer), window_line(answer), criterion_line(), ""]
    lines += classes_table(answer)
    lines += ["", *escape_lines(answer), ""]
    lines += denominators(answer)
    lines += ["", *gap_lines(answer)]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    """Print the reading, or refuse with exit 2 when the ledgers cannot support one."""
    root = ROOT
    since = ""
    until = ""
    rest: list[str] = []
    index = 0
    while index < len(argv):
        word = argv[index]
        if word in {"--root", "--since", "--until"} and index + 1 < len(argv):
            value = argv[index + 1]
            if word == "--root":
                root = Path(value)
            elif word == "--since":
                since = value
            else:
                until = value
            index += 2
            continue
        if "=" in word and word.split("=", 1)[0] in {"--root", "--since", "--until"}:
            key, value = word.split("=", 1)
            if key == "--root":
                root = Path(value)
            elif key == "--since":
                since = value
            else:
                until = value
            index += 1
            continue
        rest.append(word)
        index += 1
    for flag, value in (("--since", since), ("--until", until)):
        if value and not DATE.match(value):
            print(
                f"escapes: {flag} {value!r} is not a YYYY-MM-DD date, so no window can be stated —"
                " nothing measured",
                file=sys.stderr,
            )
            return 2
    if since and until and since > until:
        print(
            f"escapes: --since {since} is after --until {until}: an empty window asked for by hand,"
            " not a finding — nothing measured",
            file=sys.stderr,
        )
        return 2
    if rest:
        print(
            f"escapes: no such argument {rest} — nothing measured\n"
            "usage: escapes.py [--root DIR] [--since DATE] [--until DATE]   (DATE is YYYY-MM-DD)",
            file=sys.stderr,
        )
        return 2
    answer = read(root, since, until)
    if answer is None:
        print(
            "escapes: NOT MEASURED — no readable evidence/reds.jsonl + evidence/reviews.jsonl under"
            f" {root}. An unreadable ledger is not `0 of 0`: nothing was read, nothing is claimed",
            file=sys.stderr,
        )
        return 2
    print(render(answer))
    if not answer.measured():
        # The page printed is the answer: the denominator is why the number is absent. Exit 2 so no
        # caller can read a ledger with nothing decidable as `0 escapes`.
        print(
            f"escapes: MEASURED NOTHING — {len(answer.defects)} defect(s) in the window, "
            f"{len(answer.decided)} decidable, so there is no escape number to print. "
            "`0 of 0` is not `0 escapes`",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
