"""Every documented command must actually run, once, and say what the doc promised.

Six commands failed on their own documented invocation in one night and cost lanes between two
commands and twenty minutes each — `make reel` on a fresh clone, `make sabotage` dropping `ARGS`,
`make lanes --release` releasing another lane's claim, `make friction` mangling a quoted `OBS`,
`make who`/`make brief` that never existed, `observe sql` exiting 0 on an unmeasured lake. Every
one would have been caught by **running the example once**.

    N examples, M ran, K skipped (why), U unrunnable (missing target/script), J disagreed

The five rules that make it honest:

* **The static layer runs first and costs nothing.** `make brief` names a target that never
  existed; the safety rule would file it as `skipped (not read-only)` and bury the class that cost
  the most, so target and program existence are checked before the safety rule is asked anything.
* **The safety rule is a data list, not judgement** — `RUNNABLE`/`FORBIDDEN` below. An example
  that cannot be shown read-only is skipped **and the token that refused it is printed**: a skip
  nobody can expand is the same disease as a count nobody can parse.
* **`make` does not preserve a child's exit code.** It returns 2 for any failed recipe, so
  `make mttc` printing `exit 3` arrives at a caller as 2. That is `make-masked`, its own count.
  A printed code is quoted only when it is the block's **one** distinct value and that value is
  nonzero: `make verdict`'s block is a table of *other* gates, so quoting its first `exit N`
  named a sibling — the code moved from 0 to 1 when a lane crossed a size budget while the row
  meant the same thing. Two codes => `make returned 2; the block prints 2 distinct codes, so none
  is quoted`.
* **A report, not a gate.** Exit 0 once anything was measured, 3 when nothing was; `--fail` is
  the whole difference.
* **`--json PATH` writes the same run as data, not a second run.** Two runs of this sweep on one
  tree gave 3 disagreed in 49 s and then 1 in 15 s, so a number quoted from its stdout is an
  artefact with a sha and a date — and `make report` used to transcribe exactly that line. The
  document carries the counts, the cost, and the tree it measured (`sha`, `at` from git, never
  the clock, so a re-capture that measured nothing new cannot move the committed page). The text
  output is unchanged, byte for byte, with or without the flag.

    uv run python scripts/check_examples.py            # the table
    uv run python scripts/check_examples.py --no-run   # the static layer only, zero children
    uv run python scripts/check_examples.py --json PATH   # ... and the same run as data

It never runs a write: `make friction` files a record in a shared, INSERT-only inbox and
`make concepts ARGS=--write` rewrites a tracked file, so both are refused by name. `make reel` runs
only because `scripts/edition_reel/reel.py:249` raises on a fresh clone; a citation is the
admission rule for `RUNS_THEN_FAILS`, never my judgement.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    # Read as a script *and* imported by a test: `harness.core` must resolve either way.
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT

TIMEOUT = -1

#: Where the commands a person reads live. `docs/archive/` is absent on purpose: an archived page
#: describes a tree nobody has, so its failures are not findings.
DOC_GLOB = "docs/**/*.md"
DOC_SKIP = ("docs/archive/",)
#: The tool page the project's own `AGENTS.md` points at for tools and private feedback.
TOOL_PAGES = ("harness/README.md",)
#: The three live harness pages a lane is told to read before it types anything. `HEAD.md` is
#: gitignored, so a fresh clone sweeps the ones present and the count says which it missed.
#: The root `README.md` is deliberately absent: its recipes are heredocs and `docker compose`
#: lines, so sweeping it would demand a heredoc parser to produce rows that are all refused.
LIVE_HARNESS = (
    "harness-local/agent-workflow/briefs/HEAD.md",
    "harness-local/agent-workflow/briefs/STANDARD.md",
    "harness-local/agent-workflow/briefs/TEMPLATE.md",
)

# --- the safety rule: one list, data only ----------------------------------------------------

#: Read-only commands this sweep may run. Everything else is refused, even when it looks safe.
RUNNABLE: tuple[re.Pattern[str], ...] = (
    re.compile(r"^make (?:find|explain|verdict|lanes|mttc|concepts|visibility-report)\b"),
    re.compile(r"^make cost\b.*--cap\b"),
    re.compile(r"^(?:uv run python )?(?:harness/bin/)?observe (?:report|show|sql|resume|brief)\b"),
    re.compile(r"^(?:uv run python )?scripts/(?:check_\w+|static_delta)\.py\b"),
    re.compile(r"^(?:uv run )?harness/bin/harness\.py check\b"),
    re.compile(r"^(?:uv run python )?scripts/page_hashes\.py\b.*--check\b"),
)

#: The word that refuses an example, and why. `run` is scoped to the subcommand: the docs' most
#: common prefix is `uv run python …`, so a bare `run` token would refuse almost everything.
FORBIDDEN: tuple[tuple[str, str], ...] = (
    (r"--write\b", "writes: --write"),
    (r"--record\b", "writes: --record"),
    (r"--accept\b", "writes: --accept"),
    (r"--apply\b", "writes: --apply"),
    (r"\bclaim\b", "writes: claim"),
    (r"\bingest\b", "writes: ingest"),
    (r"\bobserve run\b", "writes: observe run"),
    (r"\bwarm\b", "writes: warm"),
    (r"\bmount\b", "writes: mount"),
    (r"\bdocker\b", "writes: docker"),
    (r"\bbrew\b", "writes: brew"),
    (r"\bsabotage\b", "writes: sabotage"),
    (r"\bfriction\b", "writes: the shared inbox is INSERT-only"),
    (r"^(?:uv run python )?scripts/check_examples\.py\b", "the sweep must never run itself"),
    (r"[>|]", "unsafe: a redirect or a pipe"),
)

#: Admitted *because* a citation shows the raise precedes any content write. Without a citation
#: the example is skipped (writes) — the admission rule is evidence, never a judgement call.
RUNS_THEN_FAILS: dict[str, str] = {
    "make reel": (
        "scripts/edition_reel/reel.py:249 raises `no days to reel` (`--days` is optional, :458); "
        "the only write before it is out.mkdir at :229 on the gitignored scratch "
        "harness-local/evidence/edition-reel/latest, and no bundle is written"
    ),
}

#: Placeholders the docs use as readably as a literal. Substituted, never dropped; anything left
#: holding `<…>`, `[…]`, `…` or `$VAR` is `skipped (placeholder: <token>)`.
FILLERS: dict[str, str] = {
    "$OBS": "harness/bin/observe",
    "<gate>": "verify-fast",
    "<gate-id>": "verify-fast",
    "<id>": "verify-fast",
    "<thing>": "volume",
    "<term>": "volume",
    "<lane>": "examples",
    "<name>": "examples",
    "<file>": "scripts/lanes.py",
    "<path>": "scripts/check_examples.py",
    "<MB>": "2000",
    "<snapshot>": "2026-12-01",
}
PLACEHOLDER = re.compile(r"<[^<>\s]+>|…|\[[^\]\s]*\]|\$\{?[A-Za-z_][A-Za-z0-9_]*\}?")

#: The codes a documented invocation promises, and where that promise is written. The default is
#: `{0}`; an entry exists **only** where a page names the nonzero code, so no row can be turned
#: green by widening this table.
EXPECTED: tuple[tuple[str, frozenset[int], str], ...] = (
    (r"^make mttc\b", frozenset({0, 1, 2, 3}), "docs/testing-visibility.md:84 — 0/3/2/1"),
    (r"^make find\b", frozenset({0, 2}), "Makefile — bare form prints usage and exits 2"),
    (r"^make cost\b", frozenset({0, 1, 2}), "Makefile — 1 some files unknown, 2 measured nothing"),
    (r"^make lanes\b", frozenset({0, 1, 2}), "Makefile — 0 free, 1 held, 2 usage"),
    (r"^make explain\b", frozenset({0, 1, 2, 3}), "scripts/explain_gates.py:744 EXIT_CODES"),
    (
        r"^make verdict\b",
        frozenset({0, 1, 2}),
        "docs/testing-visibility.md:242 — 0 SAFE, 1 NOT, 2 UNKNOWN",
    ),
    (r"^make concepts\b", frozenset({0, 1}), "scripts/concepts.py — 1 the index is stale"),
    (
        r"^(?:uv run python )?(?:harness/bin/)?observe\b",
        frozenset({0, 1, 2}),
        "docs/testing-visibility.md:18 — 0 green, 1 failed, 2 no evidence",
    ),
    (
        r"^(?:uv run python )?scripts/(?:check_\w+|static_delta|page_hashes)\.py\b",
        frozenset({0, 1, 2}),
        "scripts/check_sizes.py — 1 a finding, 2 usage",
    ),
    (
        r"^(?:uv run )?harness/bin/harness\.py check\b",
        frozenset({0, 1, 2}),
        "harness/README.md — check is advisory; --fail-on-seam makes a seam finding exit 1",
    ),
)
DEFAULT_PROMISE = (frozenset({0}), "default: 0 unless a page names another code")

MAKE_CALL = re.compile(r"^make\s+(?:-\S+\s+)*([A-Za-z0-9_.-]+)")
FENCE = re.compile(r"^```(?:sh|bash|shell)\s*$\n(.*?)^```", re.S | re.M)
KIT_LINE = re.compile(r"^- (.+?) → `(make [a-z][a-z0-9-]*[^`]*)`")
PROGRAMS = {"make", "uv", "npm", "node", "python", "python3", "sh", "bash"}


@dataclass(frozen=True, slots=True)
class Example:
    """One command a person can read, the codes it promises, and where both came from."""

    source: str
    command: str
    promise: frozenset[int]
    promise_why: str


@dataclass(frozen=True, slots=True)
class Row:
    """One example, what happened when it ran, and the verdict that follows."""

    example: Example
    verdict: str
    measured: int | None = None
    detail: str = ""


Runner = Callable[[str], tuple[int, str]]


# --- extraction: one function per shape a person reads --------------------------------------


def gates() -> dict[str, Any]:
    """`explain_gates.GATES` by id, or empty when the catalogue cannot be imported."""
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import explain_gates  # pyrefly: ignore[missing-import]

        return {gate.id: gate for gate in explain_gates.GATES}
    except Exception:  # pragma: no cover - the catalogue is present in this tree
        return {}


def promise_of(command: str) -> tuple[frozenset[int], str]:
    """The codes `command` promises, and the page that promises them."""
    call = MAKE_CALL.match(command)
    gate = gates().get(call.group(1)) if call else None
    if gate is not None and gate.exits:
        codes = {int(code) for code, _ in gate.exits if code.isdigit()} | {0}
        return frozenset(codes), f"scripts/explain_gates.py — gate `{gate.id}` declares exits="
    for pattern, codes, why in EXPECTED:
        if re.search(pattern, command):
            return codes, why
    return DEFAULT_PROMISE


def _example(location: str, command: str) -> Example:
    promise, why = promise_of(command)
    return Example(source=location, command=command, promise=promise, promise_why=why)


def _code_only(line: str) -> str:
    """The command without its trailing prose comment; `#` starts one only after whitespace."""
    return re.sub(r"\s+#\s.*$", "", line).strip()


def docs_examples(text: str, name: str) -> list[Example]:
    """Every command line in a page's fenced `sh` blocks, continuations joined.

    A line ending in `\\` is one command with the next: the docs write
    `uv run python scripts/cost.py \\` / `    --cap 2000`, and reading that as two rows would
    produce two false disagreements.
    """
    found: list[Example] = []
    for block in FENCE.finditer(text):
        first = text[: block.start()].count("\n") + 2
        lines = block.group(1).split("\n")
        index = 0
        while index < len(lines):
            started = first + index
            command = _code_only(lines[index])
            index += 1
            if not command:
                continue
            while command.endswith("\\") and index < len(lines):
                command = command[:-1].rstrip() + " " + _code_only(lines[index])
                index += 1
            found.append(_example(f"{name}:{started}", command))
    return found


def kit_examples(text: str, name: str) -> list[Example]:
    """The `HEAD.md` five-command kit — the same shape `test_tool_inventory.py` reads."""
    return [
        _example(f"{name}:{number}", match.group(2))
        for number, line in enumerate(text.split("\n"), start=1)
        if (match := KIT_LINE.match(line))
    ]


def explain_examples() -> list[Example]:
    """Every `make explain` gate's `reproduce` — a literal command with a declared exit table."""
    return [
        Example(
            source=f"explain_gates.py:gate={gate.id}",
            command=gate.reproduce,
            promise=frozenset({int(code) for code, _ in gate.exits if code.isdigit()} | {0}),
            promise_why=f"gate `{gate.id}` exits=",
        )
        for gate in sorted(gates().values(), key=lambda gate: gate.id)
    ]


def extract(root: Path = ROOT) -> list[Example]:
    """Every example in every source, in source order."""
    found: list[Example] = []
    for path in sorted(root.glob(DOC_GLOB)):
        relative = path.relative_to(root).as_posix()
        if not any(relative.startswith(skip) for skip in DOC_SKIP):
            found += docs_examples(path.read_text(encoding="utf-8"), relative)
    for name in TOOL_PAGES + LIVE_HARNESS:
        if (path := root / name).exists():
            # Both shapes: a page holds fenced commands *and* the kit's `- question → `make x``
            # lines. They are disjoint, so reading both never counts one command twice.
            text = path.read_text(encoding="utf-8")
            found += docs_examples(text, name) + kit_examples(text, name)
    return found + explain_examples()


# --- the static layer: it runs nothing, and it catches what the safety rule would bury ------


def targets(root: Path | None = None) -> set[str]:
    """Every Makefile target with at least one recipe — make's own grammar."""
    return _targets(str((root or ROOT).resolve()))


@lru_cache(maxsize=4)
def _targets(base_key: str) -> set[str]:
    found: set[str] = set()
    current: str | None = None
    for line in (Path(base_key) / "Makefile").read_text(encoding="utf-8").splitlines():
        if line.startswith("\t"):
            if current:
                found.add(current)
            continue
        if current and re.match(r"^(?:ifeq|ifneq|ifdef|ifndef|else|endif)\b|^\s*(?:#|$)", line):
            continue
        current = None
        if match := re.match(r"^([A-Za-z0-9_.-]+)\s*:\s*", line):
            current = match.group(1)
    return found - {".PHONY"}


def unrunnable(example: Example, root: Path | None = None) -> str | None:
    """`missing target`: a make target the doc names that the Makefile does not have.

    Before the safety rule on purpose: `make brief` is not read-only, so the safety rule would
    file it as `skipped (not read-only)` and bury the class that cost the most tonight.
    """
    call = MAKE_CALL.match(example.command)
    if call and call.group(1) not in targets(root):
        return "missing target"
    return None


def missing_program(example: Example, root: Path | None = None) -> str | None:
    """`missing script`: the program the doc says to run is not here.

    Only the **invoked program** counts. `docs/lanes.md` illustrates a claim with an invented
    `scripts/x.py` inside `CLAIM="…"`, and reading an argument as a citation turned a sound
    example into a finding.
    """
    try:
        argv = shlex.split(example.command)
    except ValueError:
        return None
    if not argv:
        return None
    program = argv[0]
    if program in PROGRAMS and program not in {"uv", "python", "python3"}:
        return None
    if program in {"uv", "python", "python3"}:
        rest = [word for word in argv[1:] if word not in {"run", "python", "python3"}]
        if not rest:
            return None
        program = rest[0]
    runs_a_file = "/" in program and program.endswith((".py", ".sh"))
    if runs_a_file and not (root or ROOT).joinpath(program).exists():
        return "missing script"
    return None


# --- the safety rule, as data ----------------------------------------------------------------


def refusal(command: str) -> str | None:
    """The reason this command is not run, or `None`. Refusals are named, never silent."""
    for pattern, why in FORBIDDEN:
        if re.search(pattern, command):
            return why
    if command in RUNS_THEN_FAILS or any(pattern.search(command) for pattern in RUNNABLE):
        return None
    return "not read-only"


def filled(example: Example) -> tuple[Example, str | None]:
    """The example with fillers substituted and its promise recomputed, plus any leftover token."""
    command = example.command
    for token, value in FILLERS.items():
        command = command.replace(token, value)
    promise, why = promise_of(command)
    example = replace(example, command=command, promise=promise, promise_why=why)
    left = PLACEHOLDER.search(command)
    return (example, left.group(0)) if left else (example, None)


# --- classify, then report --------------------------------------------------------------------


def _verdict(example: Example, measured: int, output: str) -> tuple[str, str]:
    """The verdict for a command that ran, and any detail worth printing beside it."""
    if measured == TIMEOUT:
        return "timeout", "killed at the per-example cap"
    # Before the promise check: a code `make` flattens is a finding even when 2 is *also* a
    # documented code for another condition — which is exactly the `make mttc` trap.
    if measured == 2 and MAKE_CALL.match(example.command):
        # Every printed code, never the first: `make verdict`'s block is a table of *other*
        # gates, so its first `exit N` is a sibling's — it moved from 0 to 1 when a lane crossed
        # a size budget, and the row it described never changed.
        printed = {int(code) for code in re.findall(r"\bexit (\d+)\b", output)}
        # A code `make` swallowed cannot be 0 (a failed recipe) nor 2 (`make`'s own flattening),
        # and it is named only when it is the block's one distinct value and the page promised it.
        if (
            len(printed) == 1
            and (code := next(iter(printed))) not in {0, 2}
            and code in example.promise
        ):
            return "make-masked", f"the tool printed exit {code}; make returned 2"
        if printed - {2}:
            count, plural = len(printed), "" if len(printed) == 1 else "s"
            return "make-masked", (
                f"make returned 2; the block prints {count} distinct code{plural}, "
                "so none is quoted"
            )
    if measured in example.promise:
        return "ok", ""
    return "disagreed", f"promised {sorted(example.promise)} ({example.promise_why})"


def _eligible(example: Example, root: Path | None) -> tuple[Example, str | None]:
    """The example ready to run, or the row that says why it is not. One owner of the order.

    Target, then placeholder, then program, then safety. A placeholder is checked before
    `missing_program` because `harness/tests/test_a.py…` is a truncated path, not a missing
    file, and reading it as one turned a sound example into a finding.
    """
    example, placeholder = filled(example)
    absent = unrunnable(example, root) or (None if placeholder else missing_program(example, root))
    if absent:
        return example, absent
    if placeholder:
        return example, f"skipped (placeholder: {placeholder})"
    reason = refusal(example.command)
    return example, f"skipped ({reason})" if reason else None


def _row(example: Example, blocked: str | None) -> Row:
    """One row for a blocked example, or `None`-blocked meaning it is eligible to run."""
    if blocked in UNRUNNABLE:
        return Row(example, blocked or "", detail="the docs name it; the tree does not have it")
    return Row(example, blocked or "exists")


def classify_all(examples: list[Example], *, runner: Runner, root: Path | None = None) -> list[Row]:
    """Static first, then the safety rule, then one bounded run. One row per example."""
    rows: list[Row] = []
    for example in examples:
        example, blocked = _eligible(example, root)
        if blocked:
            rows.append(_row(example, blocked))
            continue
        measured, output = runner(example.command)
        verdict, detail = _verdict(example, measured, output)
        rows.append(Row(example, verdict, None if measured == TIMEOUT else measured, detail))
    return rows


RAN = {"ok", "disagreed", "make-masked", "timeout"}
DISAGREED = {"disagreed", "make-masked"}
UNRUNNABLE = {"missing target", "missing script"}
FOUND = DISAGREED | UNRUNNABLE


def _is_skip(verdict: str) -> bool:
    """A skip carries its reason in the verdict, so it is a predicate, not a member of a set."""
    return verdict.startswith("skipped (")


def _skips(rows: list[Row]) -> list[tuple[str, int]]:
    """Skip reasons with counts, first-seen order: a skip nobody can expand is useless."""
    counts: dict[str, int] = {}
    for row in rows:
        if _is_skip(row.verdict):
            reason = row.verdict[len("skipped (") : -1]
            counts[reason] = counts.get(reason, 0) + 1
    return list(counts.items())


def summary(rows: list[Row]) -> str:
    """The one line: `N examples, M ran, K skipped (why), U unrunnable, J disagreed`."""
    counts = tally(rows)
    masked = counts["make-masked"]
    why = ", ".join(f"{many} {reason}" for reason, many in _skips(rows)) or "none"
    return (
        f"{counts['examples']} examples, {counts['ran']} ran, {counts['skipped']} skipped ("
        f"{why}), {counts['unrunnable']} unrunnable, {counts['disagreed']} disagreed "
        f"(of which {masked} are make-masked)"
    )


def tally(rows: list[Row]) -> dict[str, int]:
    """The counts, in one place: the summary line and `--json` may not disagree about a run."""
    return {
        "examples": len(rows),
        "ran": sum(row.verdict in RAN for row in rows),
        "skipped": sum(_is_skip(row.verdict) for row in rows),
        "unrunnable": sum(row.verdict in UNRUNNABLE for row in rows),
        "disagreed": sum(row.verdict in DISAGREED for row in rows),
        "make-masked": sum(row.verdict == "make-masked" for row in rows),
    }


def record(rows: list[Row], *, root: Path, seconds: float) -> dict[str, Any]:
    """One run as data: the counts above, the tree it measured, and what it cost.

    `at` and `sha` are the tree's, from git, never the clock: the file is committed beside the page,
    and a re-capture that measured nothing new must not move the page or redden `--check`. A
    count that moved between two runs of this tool is an artefact with a sha and a date — which is
    what this document is for — not a property of the tree.
    """
    sha, at = _tree(root)
    return {**tally(rows), "seconds": round(seconds, 1), "at": at, "sha": sha}


def text(stream: str | bytes) -> str:
    """A child's stdout as text: `proc.run` types it `str | bytes`, `text=True` makes it str."""
    return stream if isinstance(stream, str) else stream.decode("utf-8", "replace")


def _tree(root: Path) -> tuple[str, str]:
    """Short sha and commit date of the tree `root` is in, or `unknown` when it has no git."""
    out = [
        text(proc.run(["git", *argv], cwd=root).stdout).strip()
        for argv in (["rev-parse", "--short", "HEAD"], ["log", "-1", "--format=%cs"])
    ]
    return out[0] or "unknown", out[1] or "unknown"


def _write_json(path: Path, document: dict[str, Any]) -> str:
    """Write the document, or say why it could not: `""` means it is on disk."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    except OSError as error:
        return f"json: {path}: {error}"
    return ""


def exit_code(rows: list[Row], *, fail: bool = False) -> int:
    """0 once anything was measured, 3 when nothing was; `--fail` adds the findings."""
    if not any(row.verdict in RAN for row in rows):
        return 3
    return 1 if fail and any(row.verdict in FOUND for row in rows) else 0


def render(rows: list[Row]) -> str:
    """`source · command · exit · promised · verdict`, aligned, one row per line."""
    width = min(max((len(row.example.command) for row in rows), default=8), 72)
    lines = [f"{'source':<46} {'command':<{width}} {'exit':>4}  {'promised':<10} verdict"]
    for row in rows:
        where = (
            row.example.source if len(row.example.source) <= 46 else "…" + row.example.source[-45:]
        )
        command = row.example.command
        command = command if len(command) <= width else command[: width - 1] + "…"
        exit_field = "-" if row.measured is None else str(row.measured)
        promised = ",".join(str(code) for code in sorted(row.example.promise))
        detail = f" — {row.detail}" if row.detail and row.verdict != "ok" else ""
        lines.append(
            f"{where:<46} {command:<{width}} {exit_field:>4}  {promised:<10} {row.verdict}{detail}"
        )
    return "\n".join(lines)


# --- running one example, bounded and isolated --------------------------------------------------


def isolated_env(root: Path) -> tuple[dict[str, str], Path]:
    """A child environment whose lake is a scratch file, never the shared one.

    `lake.py:108` puts the lake at `run_root().parent / "visibility.duckdb"`, so pointing
    `TDT_VISIBILITY_HOME` at `<scratch>/runs` is the only way to keep a sweep off the lake every
    lane reads. Pointing it at a bare scratch dir reads `<parent>/visibility.duckdb` — the shared
    file. That near-miss is why this line exists.
    """
    scratch = Path(tempfile.mkdtemp(prefix="check-examples-"))
    runs = scratch / "runs"
    runs.mkdir()
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(runs)
    # The docs' fresh-checkout story opens with `$OBS ingest`, which is a write and therefore
    # skipped. Give the children the state that line leaves behind — an empty lake *with a
    # schema* — or a dependent example reports a lake that is absent, not empty, as a failure.
    proc.run(
        [sys.executable, str(root / "harness" / "bin" / "observe"), "ingest"],
        cwd=root,
        env=env,
        timeout=180,
    )
    return env, scratch


def run_bounded(
    command: str, *, root: Path, timeout: float, env: dict[str, str]
) -> tuple[int, str]:
    """Run one example as an argv list (never through a shell), bounded, and never raising."""
    try:
        argv = shlex.split(command)
    except ValueError:
        return (127, "unparseable command")
    try:
        done = proc.run(argv, cwd=root, env=env, timeout=timeout)
    except OSError as error:
        return (127, str(error))
    if done.timed_out:
        return (TIMEOUT, "")
    return (done.code, done.output)


def _static_only(examples: list[Example], root: Path) -> list[Row]:
    """`--no-run`: the same eligibility, everything eligible named not attempted.

    `exists` is deliberately not in `RAN`, so a static-only sweep exits 3: it measured nothing.
    """
    rows: list[Row] = []
    for example in examples:
        example, blocked = _eligible(example, root)
        rows.append(_row(example, blocked))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the commands the docs tell a person to run, and say what the docs promise."
    )
    parser.add_argument("--root", default=str(ROOT), help="the tree to sweep")
    parser.add_argument("--timeout", type=float, default=60.0, help="per-example cap, seconds")
    parser.add_argument("--only", metavar="SUBSTRING", help="sweep matching sources only")
    parser.add_argument(
        "--no-run", action="store_true", help="the static layer only, zero children"
    )
    parser.add_argument("--fail", action="store_true", help="exit 1 on a finding (the gate)")
    parser.add_argument(
        "--json",
        metavar="PATH",
        default="",
        help="also write this run as JSON — counts, the tree's sha and date, seconds — for"
        " `make report`",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    started = time.perf_counter()
    examples = extract(root)
    if args.only:
        examples = [example for example in examples if args.only in example.source]
    if args.no_run:
        rows = _static_only(examples, root)
    else:
        env, scratch = isolated_env(root)
        try:
            runner = partial(run_bounded, root=root, timeout=args.timeout, env=env)
            rows = classify_all(examples, runner=runner, root=root)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
    print(render(rows))
    print()
    elapsed = time.perf_counter() - started
    print(f"{summary(rows)}  [{elapsed:.1f} s]")
    if args.json:
        refused = _write_json(Path(args.json), record(rows, root=root, seconds=elapsed))
        if refused:
            print(refused, file=sys.stderr)
            return 2
    return exit_code(rows, fail=args.fail)


if __name__ == "__main__":
    sys.exit(main())
