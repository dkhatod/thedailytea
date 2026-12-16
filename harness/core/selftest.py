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

Exit codes are the same three the rest of the toolkit uses: **0** all green, **1** any failure,
**2** dirty tree (the gate cannot vouch for a tree it did not measure).

It runs **instruments only** — no tests, no composes, no renders — because a suite inside selftest
would recreate the slowness it exists to avoid. Each row gets a private `VISIBILITY_HOME` under
`$TMPDIR` — the one name `home.HOME_ENV` is read by, never a second spelling of it — so a row's
`setup` provisions its input in a lake of its own and never writes the tree.

**What the scan calls a command** — written down because an unwritten scope *is* the blind spot.
A blind review found four gates that landed the same night as this file and were structurally
invisible to it: the scan read `harness/*/*.py` and nothing else.

* `harness/<dir>/**.py` — every file except `harness/tests/` (that runs tests, not gates) and
  `__pycache__`. The marker (`if __name__ == "__main__"` or an `argparse` import) makes it a
  command.
* `scripts/**.py` — **only** a file a real recipe line in the root `Makefile` runs, at any depth
  under `scripts/`. `scripts/` holds 226 Python files and 83 with an `argparse` import; most are
  libraries and called steps, and a row per library would be a register nobody reads. A file a
  person can type (`make <target>` → that recipe → that script) is a command; a file nobody can type
  is a step. Depth matters: a flat scan left `make reel-loop`'s `scripts/edition_reel/loop.py`
  unregistered and silent (2026-12-15).
* Matching is on **recipe** lines, never on file text. A path named in a comment is not a command:
  `scripts/validate_catalog.py` is named in a recipe *comment* and has never existed, and
  `scripts/who.py` is named in the note that retired it. Both would scan as live.
* Deliberately skipped: `backend/`, `frontend/`, `plugins/` (their own seams judge them),
  `scripts/tests/`, `harness/tests/`, and every `scripts/*.py` no recipe runs. **The one blind spot
  this scope leaves:** a gate that lands with no `make` target cannot be seen here, because it has
  no `command` to put in a row. Give the gate a target and it becomes visible.

**Four ways a discovered entry point can be accounted for**, in precedence order: an
`[[instrument]]` row (ran and judged), a `[[registered]]` row (named, with why it is not judged), an
`[[excluded]]` glob row (a *family* justified once — the twelve doc lints judged by `verify-docs`
are one reason, not twelve copies of it), or `UNREGISTERED (new)`, a red. An excluded row is
**printed with its matched paths on every page**, so a new file in a family is visible without being
a red: the defect was invisibility, not the absence of a verdict.

**The registry is validated against the tree** (`validate_registry`) — `entry` must be a file that
exists, and `command` must name a target in the `Makefile` or a module that imports. A row for a
tool that is not on this tree is a `PHANTOM` red naming the absent target and the fix
(`[[unlanded]]`), because that is exactly how `who` sat in the registry for a day describing a
script deleted in an audit.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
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

from harness.core.registry import (  # pyrefly: ignore[missing-import]
    discover_entry_points,
    validate_registry,
)
from harness.core.selftest_page import (  # pyrefly: ignore[missing-import]
    Report,
    render,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "harness" / "selftest.toml"


def _lake_env() -> str:
    """The name every instrument reads its runs root from: the owner's `home.HOME_ENV`.

    A literal here was the whole defect (14 Dec): this file exported a second spelling — the
    `TDT_`-prefixed one the app rejects as a deployment typo — while the reader read the first, and
    the gate went green while writing every row's lake into the SHARED runs dir; six empty
    `$TMPDIR/selftest-*/lake` dirs were the only evidence. Importing the constant makes the two
    spellings one fact; `harness/bin` is appended, never prepended, so no module there can shadow a
    stdlib or third-party name in this process.
    """
    sys.path.append(str(ROOT / "harness" / "bin"))
    from tdt_test_visibility.home import HOME_ENV  # pyrefly: ignore[missing-import]

    return HOME_ENV


#: The env var a row's lake is handed over in. One owner: `harness/bin/tdt_test_visibility/home.py`.
LAKE_ENV = _lake_env()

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
#: `make` writes its own failure line last (`make: *** [x] Error 2`); the tool's reason is above it.
MAKE_NOISE = re.compile(r"^make(?:\[\d+\])?: (?:\*\*\*|Entering|Leaving)")
ABSENCE = ("not measured", "measured nothing", "no report", "nothing to", "refus", "no row")


class ConfigError(ValueError):
    """A manifest that cannot be run. Never defaulted: a missing field silently becomes a bug."""


class SearchUnavailable(RuntimeError):
    """No search tool on this machine: the invoker question is *unmeasured*, not answered."""


#: The tools that can answer "does anything on this tree name this token?", best first.
#: `rg` is fast and absent on the owner's machine (and in CI's slim images); `grep -rF` is POSIX.
#: A tool that is not installed is **named as an absence** (§76), never raised as a crash.
SEARCH_TOOLS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("rg", ("-F", "-l", "--no-messages")),
    ("grep", ("-rF", "-l", "-s", "--null")),
)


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
        """What `rg` looks for: the token an invoker must name.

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
    """A gate the standard names but this tree does not carry. Printed every run, never silent.

    Two things live here and they print the same way (`NOT ON THIS TREE`): a gate that has not
    landed yet, and one that landed and was then **retired** with a reason. `who` is the second
    kind — a row describing a script an audit deleted, kept in `[[instrument]]` for a day.
    """

    name: str
    where: str


@dataclass(frozen=True)
class Excluded:
    """A family of entry points justified once, by glob, and printed by name on every page."""

    glob: str
    why: str


@dataclass(frozen=True)
class Manifest:
    rows: tuple[Row, ...]
    registered: tuple[Named, ...] = ()
    unlanded: tuple[Unlanded, ...] = ()
    excluded: tuple[Excluded, ...] = ()

    @property
    def entries(self) -> frozenset[str]:
        return frozenset([r.entry for r in self.rows] + [n.entry for n in self.registered])

    def excluded_paths(self, discovered: Sequence[str]) -> tuple[str, ...]:
        """Every discovered entry point an `[[excluded]]` glob accounts for."""
        return tuple(
            path for path in discovered if any(Path(path).match(ex.glob) for ex in self.excluded)
        )


def _need(table: Any, key: str, where: str) -> Any:
    """A required field, or a ConfigError. Never a `TypeError` on a shape nobody expected.

    `key not in table` on an `int` raises `TypeError: argument of type 'int' is not iterable` — a
    traceback out of a *config* defect, which is the one answer this gate must never give (a
    traceback is a crash, and a crash reads like a broken gate rather than a broken manifest).
    """
    if not isinstance(table, dict):
        raise ConfigError(f"{where} must be a table, not {type(table).__name__} ({table!r})")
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
    if not isinstance(raw, dict):
        raise ConfigError("the manifest must be a table of `[[instrument]]` rows")
    for section in ("instrument", "registered", "unlanded", "excluded"):
        value = raw.get(section, [])
        if not isinstance(value, list):
            raise ConfigError(
                f"'{section}' must be a list of tables (`[[{section}]]`),"
                f" not {type(value).__name__}"
            )
        for index, item in enumerate(value):
            if not isinstance(item, dict):
                raise ConfigError(f"{section}[{index}] must be a table, not {type(item).__name__}")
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
    excluded = tuple(
        Excluded(
            glob=str(_need(item, "glob", f"excluded[{i}]")),
            why=str(_need(item, "why", f"excluded[{i}]")),
        )
        for i, item in enumerate(raw.get("excluded", []))
    )
    if len(excluded) > 1:
        dupes = {e.glob for e in excluded if [x.glob for x in excluded].count(e.glob) > 1}
        if dupes:
            raise ConfigError(f"duplicate [[excluded]] glob in {sorted(dupes)}")
    names = [r.name for r in rows]
    if not rows:
        raise ConfigError(
            "the manifest has no [[instrument]] rows: a green over an empty instrument set is not"
            " a measurement, and `make selftest` would print `0 instruments · all green`"
        )
    if len(set(names)) != len(names):
        raise ConfigError(f"duplicate instrument name in {sorted(names)}")
    return Manifest(rows=tuple(rows), registered=registered, unlanded=unlanded, excluded=excluded)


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
    reds: list[str] = field(default_factory=list)
    #: Checks that did not run because this machine lacks what they need. Never reds: a missing
    #: tool is not a fact about the tree (§47). They still reach the exit code, because a gate
    #: that did not look cannot vouch for what it did not look at.
    unmeasured: list[str] = field(default_factory=list)

    @property
    def green(self) -> bool:
        return not self.reds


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


def _search_tool() -> tuple[str, tuple[str, ...]]:
    """The command and flags of the first search tool installed here, or `SearchUnavailable`.

    `shutil.which` rather than catching `FileNotFoundError`: the absence is decided *before* the
    call, so the same fact (the tool is missing) cannot arrive as an exception in one place and
    as a `None` in another.
    """
    for tool, flags in SEARCH_TOOLS:
        command = shutil.which(tool)
        if command:
            return command, flags
    raise SearchUnavailable(f"neither {SEARCH_TOOLS[0][0]} nor {SEARCH_TOOLS[1][0]} is available")


def _grep(needle: str, root: Path) -> str | None:
    """The first search path that names the token: an invoker, or nothing at all.

    Raises `SearchUnavailable` when a path exists but no search tool is installed. Until 15 Dec
    this ran a bare `rg`, so a machine without ripgrep got `FileNotFoundError: [Errno 2] ...
    'rg'` out of the gate that guards the gates — exit 2, no row, no verdicts (§76's probe).
    """
    for candidate in SEARCH_PATHS:
        target = root / candidate
        if not target.exists():
            continue
        command, flags = _search_tool()
        found = subprocess.run(
            (command, *flags, needle, str(target)), capture_output=True, text=True
        )
        if found.returncode == 0 and found.stdout.strip():
            return candidate.rstrip("/")
    return None


def run_row(row: Row, root: Path, remaining: float) -> Outcome:
    """Answer, refuse, and find the invoker. `remaining` is what is left of the 90 s budget.

    Each input gets its **own** lake: `setup` provisions the row's answer, and a lake that leaked
    into the refusal would let the valid fixture answer the invalid question — the gate reported
    `refuse ✗ exit 0` the first time it ran, and the bug was this file, not the instrument.

    The lake is handed over under `home.HOME_ENV`, the one name every reader reads. This line used a
    second spelling that agreed with the fixtures and with nothing else, so every row answered,
    every row refused, and every run landed in the shared lake instead of the lake below.
    `test_visibility_home.py` names that retired spelling and proves it is refused.
    """
    outcome = Outcome(row=row)
    for spec, kind in ((row.valid, "answer"), (row.invalid, "refuse")):
        if spec.triggered:
            continue
        cap = max(0.1, min(row.timeout, remaining - outcome.seconds))
        env = {
            **os.environ,
            LAKE_ENV: str(_lake(f"{row.name}-{kind}")),
            "SELFTEST": "1",
            "PYTHONPATH": str(root),
        }
        env.pop("MEMGUARD_LANE", None)
        # A row must not inherit this tool's own arguments. Make exports a command-line variable
        # (`ARGS=--only x`) to every sub-make, so a row whose recipe passes `$(ARGS)` got the flag
        # meant for the page and answered `unrecognized arguments` — measured at f2a39abf6 as
        # `make selftest ARGS="--only tip-audit"` red before `--full` existed, so this is a repair,
        # not a workaround for one flag. Real MAKEFLAGS (`-j2`, `n`) are kept.
        env.pop("ARGS", None)
        env["MAKEFLAGS"] = " ".join(
            word for word in env.get("MAKEFLAGS", "").split() if not word.startswith("ARGS=")
        )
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
            outcome.invoked = _grep(row.needle, root)
        except SearchUnavailable as absent:
            # Not a red about the tree and not a skip: the *check* did not run, and it says so in
            # its own class, so the page cannot read it as `answer ✗`.
            outcome.unmeasured.append(str(absent))
        else:
            if outcome.invoked is None:
                outcome.reds.append(
                    f"no invoker: '{row.needle}' is in none of {', '.join(SEARCH_PATHS)}"
                )
    return outcome


# --- registration: the scan is `harness/core/registry.py` --------------------------------------
# Which files on this tree count as commands, and whether a manifest row still describes one that
# exists, moved to its own module when the widening to `scripts/` took this one past its budget.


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
    discovered = discover_entry_points(root)
    excluded_matched = manifest.excluded_paths(discovered)
    unregistered = tuple(
        path for path in discovered if path not in manifest.entries and path not in excluded_matched
    )
    outcomes: list[Outcome] = []
    started = time.monotonic()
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
        outcomes.append(run_row(row, root, remaining))
    return Report(
        manifest,
        outcomes,
        unregistered,
        seconds=time.monotonic() - started,
        note=note,
        phantom=validate_registry(
            manifest.rows,
            [r.entry for r in manifest.registered],
            manifest.excluded,
            [(u.name, u.where) for u in manifest.unlanded],
            root,
        ),
        excluded_matched=excluded_matched,
    )


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Does the instrument set still answer and refuse?")
    parser.add_argument("--manifest", default=str(MANIFEST), help="the registry to run")
    parser.add_argument("--root", default=str(ROOT), help="the tree the commands run in")
    parser.add_argument("--only", default=None, help="one row by name, for a builder's own check")
    parser.add_argument(
        "--full",
        action="store_true",
        help="every row and every manual reason; the page as it printed before",
    )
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
    print(render(report, brief=not args.full))
    return report.exit_code()


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    sys.exit(main(sys.argv[1:]))
