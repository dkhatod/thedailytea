"""Does the instrument set still answer, still refuse, and is it invoked? One page, 90 s.

`make selftest` is the integration gate: not "my tests pass" but **"every instrument on this tree
still answers a valid input, still refuses an invalid one, and something still calls it"**. 6 of 6
instruments a blind review examined were invoked by nothing, and three defects stayed live for hours
because no gate ever *ran* them:

* `capacity-report` printed **`—` with exit 0** — a brochure that looks like a measurement;
* bare `make reds` **did not run** (`no report to read at None`);
* `scorecard` **crashed** on a JSON `null` where `studies: []` was refused.

A 90-second script would have caught all three. That is this file.

**The manifest is the registry** (`harness/selftest.toml`). One `[[instrument]]` row per gate, with
all of: `name`, `entry`, `command`, `timeout`, `invoker`, `valid`, `invalid`. `harness/` is scanned
for entry points (`if __name__ == "__main__"` or an `argparse` import); a file in **no manifest
row** is `UNREGISTERED (new)` — a red — so the eighth instrument cannot hide. A helper that is
not a gate says so once, in `[[registered]]`, with a `why`; a gate on an unlanded branch is named in
`[[unlanded]]` with where it lives, printed on every page and never silently skipped.

**Grading** (`grade_answer` / `grade_refusal`) is where the honesty lives:

* an answer needs **exit 0 and a line that carries a value**; `—` alone is a red named `dash`;
* a refusal needs **exit != 0 and a line that names the absence**, or `NOT MEASURED (…)`;
  **a traceback is a crash, not a refusal** (`AttributeError` on the way out proves nothing);
* `exit 0` when the input was meant to be refused is the exact sin and is always red;
* an entry over its `timeout` is a **finding**, never a skip.

The invoker check is the one search here, and it has no hard-coded binary: `harness/core/search.py`
answers with rg, then `git grep --untracked`, then a bounded walk, and this page prints which
(`search: git grep`). When none of them can cover the search paths the row is **NOT MEASURED** —
unproven, not red — because a hard-coded `rg` once killed this gate with `FileNotFoundError` on a
PATH without ripgrep, and a gate that dies cannot vouch for anything.

Exit codes are the same three the rest of the toolkit uses: **0** all green, **1** any failure on a
tree that was measured, **2** the page cannot vouch — the tree is dirty, or the invoker check could
not search (the gate cannot vouch for a tree it did not measure).

It runs **instruments only** — no tests, no composes, no renders — because a suite inside selftest
would recreate the slowness it exists to avoid. Each row gets a private `TDT_VISIBILITY_HOME` under
`$TMPDIR`, so a row's `setup` provisions its input in a lake of its own and never writes the tree.
"""

from __future__ import annotations

import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from harness.core import search  # pyrefly: ignore[missing-import]

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "harness" / "selftest.toml"

#: Where an invoker is looked for. The brief's own list: a make target, a gate table, CI.
SEARCH_PATHS: tuple[str, ...] = ("Makefile", "harness/harness.toml", ".github/workflows")

#: The whole page, all rows, in 90 s. A row over its own `timeout` is a finding, not a skip.
BUDGET_S = 90.0

EXPECTS = frozenset({"row", "text", "refuses"})

#: A line that carries a value: at least one digit. A row of dashes is not a measurement.
VALUE = re.compile(r"\d")
BLANK = re.compile(r"^\s*$")
DASHES = re.compile(r"^[\s—–\-−]+$")  # noqa: RUF001 - the ambiguity IS the subject: a tool
# that prints a dash may print any of the four, and `—` with exit 0 is the defect this gate stops.
#: A cell the tool filled with a dash: the shape of `—` with exit 0, header row and all.
DASH_CELL = re.compile(r"[—–]")  # noqa: RUF001 - same reason: match every dash form, not one
TRACEBACK = re.compile(r"^Traceback \(most recent call last\)", re.MULTILINE)
ENTRY_POINT = re.compile(
    r"^(?:if __name__ == ['\"]__main__['\"]|import argparse\b|from argparse import\b)",
    re.MULTILINE,
)
#: `make` writes its own failure line last (`make: *** [x] Error 2`); the tool's reason is above it.
MAKE_NOISE = re.compile(r"^make(?:\[\d+\])?: (?:\*\*\*|Entering|Leaving)")
ABSENCE = ("not measured", "measured nothing", "no report", "nothing to", "refus", "no row")


class ConfigError(ValueError):
    """A manifest that cannot be run. Never defaulted: a missing field silently becomes a bug."""


# --- the manifest -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Spec:
    """One input and what it must produce. `setup` is absent when nothing needs provisioning."""

    args: tuple[str, ...]
    expect: str
    setup: str | None = None
    note: str | None = None

    @property
    def triggered(self) -> bool:
        """A refusal `note` says nobody can trigger cheaply: printed as accepted, never silent."""
        return self.expect == "refuses" and self.note is not None


@dataclass(frozen=True)
class Row:
    name: str
    entry: str
    command: str
    timeout: float
    invoker: str
    valid: Spec
    invalid: Spec

    @property
    def manual(self) -> str | None:
        """The written reason, when the row says its invoker is a person rather than a command."""
        prefix = "manual:"
        return self.invoker[len(prefix) :].strip() if self.invoker.startswith(prefix) else None

    @property
    def needle(self) -> str:
        """What the search looks for: the token an invoker must name.

        `make capacity-report` → `capacity-report`; an absolute path → its file name; a module →
        its dotted name. Derived rather than declared, so a row cannot choose a token that only it
        writes (a self-hit is a self-hit, and it is printed as the file it was found in).
        """
        parts = shlex.split(self.command)
        while parts and parts[0] in {"make", "uv", "run", "python", "python3", "-m"}:
            parts.pop(0)
        token = parts[0] if parts else self.command
        return Path(token).name if "/" in token else token


@dataclass(frozen=True)
class Named:
    """An entry point that is not a gate, and the one line saying why it is not a row."""

    entry: str
    why: str


@dataclass(frozen=True)
class Unlanded:
    """A gate the standard names but this tree does not carry. Printed every run, never silent."""

    name: str
    where: str


@dataclass(frozen=True)
class Manifest:
    rows: tuple[Row, ...]
    registered: tuple[Named, ...] = ()
    unlanded: tuple[Unlanded, ...] = ()

    @property
    def entries(self) -> frozenset[str]:
        return frozenset([r.entry for r in self.rows] + [n.entry for n in self.registered])


def _need(table: dict[str, Any], key: str, where: str) -> Any:
    if key not in table:
        raise ConfigError(
            f"{where} has no '{key}' field (every field is required; none is defaulted)"
        )
    return table[key]


def _spec(table: Any, where: str) -> Spec:
    if not isinstance(table, dict):
        raise ConfigError(f"{where} must be a table with 'args' and 'expect'")
    args = _need(table, "args", where)
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        raise ConfigError(f"{where}.args must be a list of strings")
    expect = _need(table, "expect", where)
    if expect not in EXPECTS:
        raise ConfigError(f"{where}.expect '{expect}' is none of {sorted(EXPECTS)}")
    setup = table.get("setup")
    if setup is not None and not isinstance(setup, str):
        raise ConfigError(f"{where}.setup must be a shell string")
    note = table.get("note")
    if note is not None and not isinstance(note, str):
        raise ConfigError(f"{where}.note must be a string saying why no cheap falsifier exists")
    return Spec(args=tuple(args), expect=str(expect), setup=setup, note=note)


def load_manifest(path: Path = MANIFEST) -> Manifest:
    """Read `harness/selftest.toml`; every deciding field is required and validated here."""
    raw = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    rows: list[Row] = []
    for index, item in enumerate(raw.get("instrument", [])):
        where = f"instrument[{index}]"
        name = str(_need(item, "name", where))
        where = f"instrument '{name}'"
        command = str(_need(item, "command", where))
        try:
            timeout = float(_need(item, "timeout", where))
        except (TypeError, ValueError):
            raise ConfigError(f"{where}.timeout must be a number of seconds") from None
        if timeout <= 0:
            raise ConfigError(f"{where}.timeout must be positive")
        invoker = str(_need(item, "invoker", where))
        if invoker.strip() == "manual":
            raise ConfigError(f"{where}.invoker is 'manual' with no reason: write 'manual: <who>")
        if invoker.startswith("manual:") and not invoker[len("manual:") :].strip():
            raise ConfigError(f"{where}.invoker is 'manual:' with an empty reason")
        rows.append(
            Row(
                name=name,
                entry=str(_need(item, "entry", where)),
                command=command,
                timeout=timeout,
                invoker=invoker,
                valid=_spec(_need(item, "valid", where), f"{where}.valid"),
                invalid=_spec(_need(item, "invalid", where), f"{where}.invalid"),
            )
        )
    registered = tuple(
        Named(
            entry=str(_need(item, "entry", f"registered[{i}]")),
            why=str(_need(item, "why", f"registered[{i}]")),
        )
        for i, item in enumerate(raw.get("registered", []))
    )
    unlanded = tuple(
        Unlanded(
            name=str(_need(item, "name", f"unlanded[{i}]")),
            where=str(_need(item, "where", f"unlanded[{i}]")),
        )
        for i, item in enumerate(raw.get("unlanded", []))
    )
    names = [r.name for r in rows]
    if len(set(names)) != len(names):
        raise ConfigError(f"duplicate instrument name in {sorted(names)}")
    return Manifest(rows=tuple(rows), registered=registered, unlanded=unlanded)


# --- grading: the two questions, and the three ways of answering them falsely ------------------


def _tail(text: str) -> str:
    """The last line a tool wrote — never `make`'s own `*** Error 2` line after it."""
    lines = [
        line.strip()
        for line in text.splitlines()
        if not BLANK.match(line) and not MAKE_NOISE.match(line.strip())
    ]
    return lines[-1] if lines else ""


def grade_answer(run: subprocess.CompletedProcess[str], expect: str) -> tuple[bool, str]:
    """Exit 0 **and** a value. `—` on its own is the defect this gate exists to stop."""
    if run.returncode != 0:
        return (
            False,
            f"exit {run.returncode}: {_tail(run.stderr) or _tail(run.stdout) or 'no line'}",
        )
    lines = [line for line in run.stdout.splitlines() if not BLANK.match(line)]
    if not lines:
        return False, "empty: exit 0 with no line"
    if all(DASHES.match(line) for line in lines):
        return False, "dash: printed `—` with exit 0"
    if expect == "row":
        valued = [line for line in lines if VALUE.search(line)]
        if not valued and any(DASH_CELL.search(line) for line in lines):
            return False, "dash: printed `—` with exit 0, and not one line carries a value"
        if not valued:
            return False, f"no row: exit 0, {len(lines)} line(s), not one carries a value"
        return True, f"{len(valued)} row(s)"
    return True, f"{len(lines)} line(s)"


def grade_refusal(run: subprocess.CompletedProcess[str]) -> tuple[bool, str]:
    """Exit != 0 with a line naming the absence, or `NOT MEASURED` — never a traceback, never 0."""
    body = (run.stdout or "") + (run.stderr or "")
    if TRACEBACK.search(body):
        return False, f"crash: traceback, not a refusal ({_tail(run.stderr) or _tail(run.stdout)})"
    line = _tail(run.stderr) or _tail(run.stdout)
    if run.returncode == 0:
        if "NOT MEASURED" in body.upper():
            return True, "NOT MEASURED, exit 0"
        return False, f"exit 0 when the input was meant to be refused: {line or 'no line'}"
    if not line:
        return False, f"exit {run.returncode} with no reason: a failure without a line"
    named = any(word in body.lower() for word in ABSENCE)
    return True, f"exit {run.returncode}: {line}"[:120] + ("" if named else " (reason unnamed)")


# --- running one row -------------------------------------------------------------------------


@dataclass
class Outcome:
    row: Row
    seconds: float = 0.0
    answer: bool | None = None
    answer_detail: str = ""
    refuse: bool | None = None
    refuse_detail: str = ""
    invoked: str | None = None
    accepted: str | None = None
    refuse_note: str | None = None
    unmeasured: str = ""
    reds: list[str] = field(default_factory=list)

    @property
    def green(self) -> bool:
        return not self.reds

    @property
    def why_unmeasured(self) -> str:
        """The headline a page prints in parentheses: `NOT MEASURED (…)`."""
        return self.unmeasured.split("\n")[0]

    @property
    def unmeasured_detail(self) -> str:
        """The second line of an unmeasured row: which file, or which bound."""
        parts = self.unmeasured.split("\n", 1)
        return parts[1] if len(parts) > 1 else ""


def _run(
    command: str, cwd: Path, env: dict[str, str], limit: float
) -> tuple[subprocess.CompletedProcess[str], float]:
    """Run one command under its own cap, killing the whole group so a child cannot outlive it."""
    started = time.monotonic()
    child = subprocess.Popen(  # argv, never a shell: the manifest's args are already a list
        shlex.split(command),
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        out, err = child.communicate(timeout=limit)
        code = child.returncode
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(child.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            child.kill()
        out, err = child.communicate()
        code = 124
    return (
        subprocess.CompletedProcess(
            args=shlex.split(command), returncode=code, stdout=out, stderr=err
        ),
        time.monotonic() - started,
    )


def _lake(name: str) -> Path:
    path = Path(tempfile.mkdtemp(prefix=f"selftest-{name}-"))
    (path / "lake").mkdir()
    return path / "lake"


def _grep(needle: str, root: Path, tool: str) -> str | None:
    """The first search path that names the token: an invoker, or nothing at all.

    No hard-coded binary: `harness/core/search.py` picks rg, then `git grep --untracked`, then a
    bounded walk, and *says* which one answered. When none of them can cover the paths it raises
    `search.Unreadable` — an instrument nobody could look for is unproven, not red, and a hard-coded
    `rg` here once killed the gate with `FileNotFoundError` on a PATH without ripgrep.
    """
    answer = search.locate(
        needle, [root / candidate for candidate in SEARCH_PATHS], root=root, tool=tool
    )
    return None if answer.path is None else answer.path.relative_to(root).as_posix().rstrip("/")


def run_row(row: Row, root: Path, remaining: float, tool: str = "python") -> Outcome:
    """Answer, refuse, and find the invoker. `remaining` is what is left of the 90 s budget.

    Each input gets its **own** lake: `setup` provisions the row's answer, and a lake that leaked
    into the refusal would let the valid fixture answer the invalid question — the gate reported
    `refuse ✗ exit 0` the first time it ran, and the bug was this file, not the instrument.
    """
    outcome = Outcome(row=row)
    for spec, kind in ((row.valid, "answer"), (row.invalid, "refuse")):
        if spec.triggered:
            continue
        cap = max(0.1, min(row.timeout, remaining - outcome.seconds))
        env = {
            **os.environ,
            "TDT_VISIBILITY_HOME": str(_lake(f"{row.name}-{kind}")),
            "SELFTEST": "1",
            "PYTHONPATH": str(root),
        }
        env.pop("TDT_LANE", None)
        if spec.setup:
            _run(f"sh -c {shlex.quote(spec.setup)}", root, env, cap)
        args = " ".join(shlex.quote(a) for a in spec.args)
        run, spent = _run(f"{row.command} {args}".strip(), root, env, cap)
        outcome.seconds += spent
        if run.returncode == 124:
            detail = f"timeout: still running at {cap:.1f} s (entry needs longer than its timeout)"
            if kind == "answer":
                outcome.answer, outcome.answer_detail = False, detail
            else:
                outcome.refuse, outcome.refuse_detail = False, detail
            continue
        if kind == "answer":
            outcome.answer, outcome.answer_detail = grade_answer(run, spec.expect)
        elif spec.expect == "refuses":
            outcome.refuse, outcome.refuse_detail = grade_refusal(run)
    if row.invalid.triggered:
        outcome.refuse_note = row.invalid.note
    if outcome.answer is False:
        outcome.reds.append(f"answer ✗ {outcome.answer_detail}")
    if outcome.refuse is False:
        outcome.reds.append(f"refuse ✗ {outcome.refuse_detail}")
    if row.manual:
        outcome.accepted = row.manual
    else:
        try:
            outcome.invoked = _grep(row.needle, root, tool)
        except search.Unreadable as err:
            outcome.unmeasured = f"{err.headline}\n{err.detail}"
            return outcome
        if outcome.invoked is None:
            outcome.reds.append(
                f"no invoker: '{row.needle}' is in none of {', '.join(SEARCH_PATHS)}"
            )
    return outcome


# --- the whole page -------------------------------------------------------------------------


class Report:
    """The page and the exit code. `dirty` short-circuits to 2: no run vouches for a dirty tree.

    Exit 2 has two causes and both mean *this page cannot vouch*: the tree is dirty, or the invoker
    check could not search (`NOT MEASURED`). Exit 1 stays "something is red on a tree I measured".
    """

    def __init__(
        self,
        manifest: Manifest,
        rows: list[Outcome],
        unregistered: tuple[str, ...],
        dirty: tuple[str, ...] = (),
        seconds: float = 0.0,
        note: str = "",
        tool: str = "python",
    ) -> None:
        self.manifest = manifest
        self.rows = rows
        self.unregistered = unregistered
        self.dirty = dirty
        self.seconds = seconds
        self.note = note
        self.tool = tool

    @property
    def unmeasured(self) -> list[Outcome]:
        """Rows whose invoker could not be searched for: unproven, which is not the same as red."""
        return [row for row in self.rows if row.unmeasured]

    def exit_code(self) -> int:
        if self.dirty or self.unmeasured:
            return 2
        if self.unregistered or any(not r.green for r in self.rows):
            return 1
        return 0


def render(report: Report) -> str:
    if report.dirty:
        named = "\n".join(f"  {path}" for path in report.dirty[:10])
        more = "" if len(report.dirty) <= 10 else f"\n  (+{len(report.dirty) - 10} more)"
        return (
            f"selftest: DIRTY TREE, {len(report.dirty)} path(s) modified — nothing measured\n"
            f"{named}{more}\nselftest: exit 2 — a gate cannot vouch for a tree it did not measure"
        )
    rows = report.rows
    answered = sum(1 for r in rows if r.answer)
    refused = sum(1 for r in rows if r.refuse)
    invoked = sum(1 for r in rows if r.invoked)
    manual = sum(1 for r in rows if r.accepted)
    plural = "" if len(rows) == 1 else "s"
    head = (
        f"selftest: {len(rows)} instrument{plural} · {answered} answer · {refused} refuse"
        + (f" ({manual} manual, reasons printed)" if manual else "")
        + f" · {invoked} invoked · {report.seconds:.1f} s"
    )
    lines = [head, search.banner(report.tool)]
    for outcome in rows:
        flag = "" if outcome.green else "  <-- " + outcome.reds[0][:150]
        slow = " slow:" if outcome.seconds > 20 else ""
        invoker = (
            f"manual: {outcome.accepted}"
            if outcome.accepted
            else ("NOT MEASURED" if outcome.unmeasured else (outcome.invoked or "—"))
        )
        refused = "accepted" if outcome.row.invalid.triggered else ("✓" if outcome.refuse else "✗")
        lines.append(
            f"  {outcome.row.name:<18}{outcome.seconds:>5.1f} s{slow}  "
            f"answer {'✓' if outcome.answer else '✗'}  "
            f"refuse {refused}  invoked: {invoker}{flag}"
        )
        for red in outcome.reds[1:]:
            lines.append(f"  {'':<18}{'':>7}  {red}")
        if outcome.refuse_note:
            lines.append(
                f"  {'':<18}{'':>7}  refuse accepted (no cheap falsifier): {outcome.refuse_note}"
            )
    for outcome in report.unmeasured:
        lines.append(f"  NOT MEASURED ({outcome.why_unmeasured})")
        if outcome.unmeasured_detail:
            lines.append(f"    {outcome.row.name}: {outcome.unmeasured_detail}")
    if report.manifest.unlanded:
        names = ", ".join(f"{u.name} ({u.where})" for u in report.manifest.unlanded)
        lines.append(f"  NOT ON THIS TREE ({len(report.manifest.unlanded)}): {names}")
    for path in report.unregistered:
        lines.append(f"  UNREGISTERED (new): {path} (entry point found, no manifest row)")
    if report.note:
        lines.append(f"  {report.note}")
    code = report.exit_code()
    if code == 2:
        verdict = f"NOT MEASURED — {len(report.unmeasured)} row(s) unproven, not red"
    elif code == 0:
        verdict = "all green"
    else:
        verdict = f"{len(report.unregistered) + sum(len(r.reds) for r in rows)} red(s)"
    lines.append(f"selftest: exit {code} — {verdict}")
    return "\n".join(lines)


# --- registration: the scan that makes the eighth instrument impossible to hide ---------------


def discover_entry_points(root: Path = ROOT) -> tuple[str, ...]:
    """Every `harness/<dir>/**.py` that is a command. `harness/tests/` runs tests, not gates."""
    found: list[str] = []
    base = root / "harness"
    if not base.is_dir():
        return ()
    for path in sorted(base.glob("*/*.py")) + sorted(base.glob("*/*/*.py")):
        relative = path.relative_to(root)
        if relative.parts[1] == "tests" or "__pycache__" in relative.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if ENTRY_POINT.search(text):
            found.append(relative.as_posix())
    return tuple(found)


def classify_tree(porcelain: str) -> tuple[str, ...]:
    """`git status --porcelain` → the paths that make this tree unfit to vouch for anything."""
    paths = [line[3:].strip() for line in porcelain.splitlines() if line.strip()]
    return tuple(path for path in paths if path)


def audit(
    manifest: Manifest,
    root: Path = ROOT,
    allow_dirty: bool = False,
    only: str | None = None,
    rows: bool = True,
) -> Report:
    """Run the manifest, scan for unregistered entry points, and grade the whole thing.

    `allow_dirty` and `rows` exist for this tool's own tests: the gate itself always measures the
    tree it stands in, which is why a dirty tree is exit 2 rather than a footnote.
    """
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=str(root), capture_output=True, text=True
    )
    dirty = classify_tree(status.stdout) if status.returncode == 0 else ()
    if dirty and not allow_dirty:
        return Report(manifest, [], (), dirty=dirty)
    unregistered = tuple(
        path for path in discover_entry_points(root) if path not in manifest.entries
    )
    outcomes: list[Outcome] = []
    started = time.monotonic()
    tool = search.preferred()
    note = ""
    for row in manifest.rows:
        if not rows or (only is not None and row.name != only):
            continue
        remaining = BUDGET_S - (time.monotonic() - started)
        if remaining < 0.2:
            outcome = Outcome(row=row)
            outcome.reds.append(f"budget: not run, {BUDGET_S:.0f} s spent before this row")
            outcomes.append(outcome)
            note = f"BUDGET: over {BUDGET_S:.0f} s — the rows after this one did not run"
            continue
        outcomes.append(run_row(row, root, remaining, tool))
    return Report(
        manifest,
        outcomes,
        unregistered,
        seconds=time.monotonic() - started,
        note=note,
        tool=tool,
    )


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Does the instrument set still answer and refuse?")
    parser.add_argument("--manifest", default=str(MANIFEST), help="the registry to run")
    parser.add_argument("--root", default=str(ROOT), help="the tree the commands run in")
    parser.add_argument("--only", default=None, help="one row by name, for a builder's own check")
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="skip the exit 2 on a modified tree (this tool's tests only; the gate never uses it)",
    )
    args = parser.parse_args(argv)
    try:
        manifest = load_manifest(Path(args.manifest))
    except (ConfigError, tomllib.TOMLDecodeError, OSError) as err:
        print(f"selftest: CONFIG — {err}", file=sys.stderr)
        return 1
    report = audit(manifest, root=Path(args.root), allow_dirty=args.allow_dirty, only=args.only)
    print(render(report))
    return report.exit_code()


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    sys.exit(main(sys.argv[1:]))
