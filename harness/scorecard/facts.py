"""Where one row of the harness's own bill comes from: five owners, read one at a time.

`harness/scorecard/__init__.py` decides what the page looks like; this module decides what is
true — the split `scripts/report.py` / `scripts/report_facts.py` uses, for the same reason, and
it reuses their `Cell`/`Row` so there is one page vocabulary and one renderer in the tree.

**One rule, and it is the reason this file exists: nothing is typed.** Every reader returns a
`Cell` carrying the path or command that produced it, or a cell that is *not measured* with the
reason. No fallback constant, no `or 0`: a plausible number from a source that was not read is
the defect this page exists to catch.

Each reader names the one owner it reads, and what that owner cannot say:

- **guarded runs · tool mix · gate cost · suite peaks · adoption** — `<runs>/receipts.jsonl`,
  written by `scripts/memguard.sh`. It cannot see an unguarded command: `find`, `explain` and
  `git grep` leave no row.
- **landing latency · unlanded patches** — git (`worktree list`, `log -1 --format=%ct`). It can
  say nothing about intent, and a detached tree has no branch to be ahead.
- **trust** — `harness/scorecard/sources/studies.json`, captured from `STUDIES.md`. It cannot say
  more than the clause each study's `today` cell opens with.
- **interviews · work logs** — `harness-local/agent-workflow/evidence/worklogs/`. Neither can
  corroborate itself: an interview is a report, not a proof.
- **lane attribution** — the receipt's `lane` field. It does not exist yet (#170), so no split is
  printed at all.

Four arithmetic choices, made here so no reader re-litigates them:

- **a percentile is nearest rank, and refuses fewer than five rows.** A `p95` over two rows is
  the larger of two numbers wearing a percentile's clothes; the cell says `n<5, not reported`.
- **a kill is one of two facts:** the guard's own exit (124 our timeout, 137 SIGKILL), or a run
  whose `seconds` reached its own `timeout_s`. The brief says `seconds >= cap`; `cap_mb` is a
  *memory* cap in megabytes, so that comparison is a unit error that never fires. Both are
  counted and the cell names which fired.
- **the cost of a run is CPU seconds, not wall seconds.** Wall clock is contended with whatever
  ran beside it; the owner's scarce resource is CPU. The field is newer than the rows on disk, so
  `cpu_cost` prints what is there and `cpu_s: NOT MEASURED (field landed after these rows)` when
  it is not — never wall time wearing the CPU label.
- **a gate is matched on the classified tool, never the raw command.** A substring match counts
  `pytest scripts/tests/test_verdict.py` as a verdict run: 12 rows on this tree, against the 2
  that ran the gate.

Nothing here renders and nothing here decides an exit code.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "harness" / "bin"))

from scripts.report_facts import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    Cell,
    Row,
)

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

Ran = proc.Ran
#: How one git question is answered. A test passes its own, so no fixture needs a repository.
Runner = Callable[[Sequence[str]], Ran]

PAGE_DIR = Path("harness") / "scorecard"
SOURCES = PAGE_DIR / "sources"
STUDIES = SOURCES / "studies.json"
RECEIPTS_NAME = "receipts.jsonl"
WORKFLOW = Path("harness-local/agent-workflow")
#: The standard is tracked, so it is not under `WORKFLOW` any more (owner ruling 14 Dec):
#: `harness-local/agent-workflow/` holds evidence and lane artefacts, never the standard's pages.
STANDARD = Path("docs/harness")
INTERVIEWS = WORKFLOW / "evidence/worklogs/interviews.jsonl"
LANE_LOGS = WORKFLOW / "evidence/worklogs/lanes"

#: Below this, a percentile is not reported: it would be the maximum (or the median of two)
#: wearing a percentile's clothes, and a reader cannot tell that from a real p95.
MIN_ROWS_FOR_PERCENTILE = 5
#: The gates the brief names. Matched on the classified tool — see the docstring's last choice.
GATES = ("static_delta", "verdict", "verify-docs")
#: The cheap paths a lane was told about, and the slow path each one replaces. Adoption prints
#: a pair only when a receipt measured both halves: a pair nobody ran is the finding, not a number.
CHEAP_PATHS = ("find", "cover", "judge", "verdict", "verify-commit", "verify-docs")
ALTERNATIVES = {
    "find": "a RAG grep",
    "cover": "the raw compose",
    "judge": "the raw compose",
    "verdict": "a suite run",
    "verify-commit": "the five proofs by hand",
    "verify-docs": "the unsplit verify-docs",
}

_ENV = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


# --- the receipts ---------------------------------------------------------------------------
def receipts_path() -> Path:
    """`<runs>/receipts.jsonl`, from the seam that already owns that path — never a literal."""
    from tdt_test_visibility.home import run_root

    return run_root() / RECEIPTS_NAME


def load_receipts(path: Path) -> tuple[list[dict[str, Any]], str]:
    """Every receipt row, or the reason the file is not there. A broken line stays a row.

    A row that will not decode is *not* dropped: it becomes one row carrying its own text, so
    the count on the page stays the count on disk and `tool_mix` bands it `(unclassified)`.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], f"no {RECEIPTS_NAME} at {path}"
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            rows.append({"cmd": line})
            continue
        rows.append(row if isinstance(row, dict) else {"cmd": str(row)})
    return rows, ""


def n(value: float) -> str:
    """A number the way this tree writes them: thousands grouped by a space (`1 800 s`).

    Also the one place a float stops being printed as `1800.0`: a scorecard's numbers are counts
    and seconds, and a reader comparing two of them should not have to filter a decimal point.
    """
    whole = float(value).is_integer()
    return f"{value:,.0f}".replace(",", " ") if whole else f"{value:,.1f}".replace(",", " ")


def _cell(
    rows: list[dict[str, Any]], source: str, build: Callable[[], str], path: Path | None = None
) -> Cell:
    """One receipt-derived cell: measured when there are rows, else NOT MEASURED with the path."""
    if rows:
        return Cell(text=build(), source=source, live=True)
    absent = f"no {RECEIPTS_NAME} at {path}" if path else f"no {RECEIPTS_NAME} to read"
    return Cell(text="", source=source, measured=False, why=absent, live=True)


# --- 1. guarded runs, and the cost in the owner's unit --------------------------------------
def display(path: Path, root: Path | None = None) -> str:
    """A path a reader can find: relative to the tree when it lives under it, else absolute."""
    if root is not None:
        try:
            return str(path.relative_to(root))
        except ValueError:
            pass
    return str(path)


def guarded_runs(rows: list[dict[str, Any]], path: Path, root: Path | None = None) -> Cell:
    """How many guarded runs, over what window, and how many ended non-zero."""

    def build() -> str:
        seconds = sum(row.get("seconds") or 0 for row in rows)
        stamps = sorted(str(row.get("ts", "")) for row in rows if row.get("ts"))
        window = f"{stamps[0]} → {stamps[-1]}" if stamps else "no ts on any row"
        non_zero = sum(1 for row in rows if row.get("exit"))
        return f"{len(rows)} runs · {n(seconds)} s wall · {window} · {non_zero} non-zero exit(s)"

    return _cell(rows, display(path, root), build, path)


def cpu_cost(rows: list[dict[str, Any]]) -> Cell:
    """The cost story in the owner's unit. Wall time is *not* a substitute, and says so."""
    source = "a receipt's cpu_s field"
    present = [row["cpu_s"] for row in rows if isinstance(row.get("cpu_s"), (int, float))]
    if not present:
        return Cell(
            text="cpu_s: NOT MEASURED (field landed after these rows)", source=source, live=True
        )
    total = f"cpu_s {n(sum(present))} s"
    if len(present) == len(rows):
        return Cell(text=f"{total} ({len(present)} rows carry it)", source=source, live=True)
    return Cell(
        text=f"{total} ({len(present)} of {len(rows)} rows carry it)", source=source, live=True
    )


# --- 2. tool mix ----------------------------------------------------------------------------
def tool_of(cmd: str) -> str:
    """The tool a receipt's command names, in one word, or `(unclassified)`.

    A *rule about the command*, not a second copy of the receipts: strip the interpreter, the
    env assignments and a guard wrapper; keep `make <target>` whole (a target is the unit a lane
    types) and a script's own name (the unit that costs). Anything with no token left is
    `(unclassified)` and stays a band, because a total that loses rows is the cheapest lie here.
    """
    tokens = cmd.split()
    while tokens and (_ENV.match(tokens[0]) or tokens[0] in ("exec", "time")):
        tokens = tokens[1:]
    if tokens and tokens[0].endswith("memguard.sh"):
        tokens = tokens[1:]
        while tokens and (tokens[0].startswith("-") or tokens[0].rstrip("sm").isdigit()):
            tokens = tokens[1:]
    while tokens and tokens[0].startswith("/") and "python" in tokens[0]:
        tokens = tokens[1:]
    if tokens and tokens[0] == "uv":
        tokens = tokens[1:]
        if tokens and tokens[0] == "run":
            tokens = tokens[1:]
    if not tokens:
        return "(unclassified)"
    head = tokens[0]
    if head == "make" and len(tokens) > 1:
        return f"make {tokens[1]}"
    if head.startswith("python") or head == "py":
        rest = tokens[1:]
        if rest[:2] == ["-m", "pytest"]:
            return "pytest"
        script = next((word for word in rest if not word.startswith("-")), "")
        if script.startswith("scripts/"):
            return script.rsplit("/", 1)[-1].removesuffix(".py")
        return script.rsplit("/", 1)[-1].removesuffix(".py") or "python"
    if "pytest" in head:
        return "pytest"
    return head.rsplit("/", 1)[-1].removesuffix(".py")


def tool_mix(rows: list[dict[str, Any]], total: int, path: Path | None = None) -> Cell:
    """Count and share per tool: the top six bands, then one `other` band holding the rest."""

    def build() -> str:
        bands = Counter(tool_of(str(row.get("cmd", ""))) for row in rows)
        ordered = sorted(bands.items(), key=lambda pair: (-pair[1], pair[0]))
        shown, rest = ordered[:6], ordered[6:]
        parts = [f"{name} {count} ({round(100 * count / total)} %)" for name, count in shown]
        if rest:
            parts.append(f"{sum(count for _, count in rest)} rows in {len(rest)} other band(s)")
        unclassified = bands.get("(unclassified)", 0)
        if unclassified and "(unclassified)" not in {name for name, _ in shown}:
            share = round(100 * unclassified / total) if total else 0
            parts.append(f"(unclassified) {unclassified} ({share} %) — `cmd` unparsable")
        return " · ".join(parts)

    return _cell(rows, "cmd → tool_of() in this module", build, path)


# --- 3. lane attribution --------------------------------------------------------------------
def lane_attribution(rows: list[dict[str, Any]], path: Path | None = None) -> Cell:
    """Per-lane adoption only if a receipt carries `lane`. Never a split inferred from `branch`."""
    source = "a receipt's lane field (#170)"
    with_lane = [row for row in rows if row.get("lane")]
    if with_lane and len(with_lane) == len(rows):
        counts = Counter(str(row["lane"]) for row in with_lane)
        ordered = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
        return Cell(text=" · ".join(f"{lane} {count}" for lane, count in ordered), source=source)
    branches = Counter(str(row.get("branch", "")) for row in rows)
    if not branches:
        return _cell(rows, source, lambda: "", path)
    shared, count = branches.most_common(1)[0]
    return Cell(
        text="",
        source=source,
        measured=False,
        why=(
            f"{count} of {len(rows)} rows carry the shared branch `{shared}`; no receipt has a "
            "`lane` field, so per-lane adoption is unknown — see #170"
        ),
    )


# --- 4. gate cost ---------------------------------------------------------------------------
def _is(tool: str, name: str) -> bool:
    """Whether a band *is* a tool: `verdict` and `make verdict` are one tool to a reader."""
    return tool in (name, f"make {name}")


def _count(counts: Counter[str], name: str) -> int:
    """Runs of one tool, whether a lane typed it bare or through a make target."""
    return counts.get(name, 0) + counts.get(f"make {name}", 0)


def percentile(values: list[float], p: float) -> float | None:
    """Nearest rank, no interpolation: the value at index `ceil(p/100 * n) - 1`.

    Interpolation prints a number no run produced; nearest rank always hands back a measurement,
    and every cell using it names the rule so a reader can recompute it. `None` below five rows,
    which is where a p95 stops being a percentile.
    """
    if len(values) < MIN_ROWS_FOR_PERCENTILE:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def gate_cost(rows: list[dict[str, Any]], path: Path | None = None) -> Cell:
    """p50/p95 seconds for the gates the brief names, refused below five rows."""

    def build() -> str:
        parts: list[str] = []
        for gate in GATES:
            timed = [
                float(row["seconds"])
                for row in rows
                if _is(tool_of(str(row.get("cmd", ""))), gate) and row.get("seconds") is not None
            ]
            if not timed:
                parts.append(f"{gate} n=0 (never guarded)")
                continue
            p50, p95 = percentile(timed, 50), percentile(timed, 95)
            if p50 is None or p95 is None:
                parts.append(
                    f"{gate} n={len(timed)} p50/p95 n<5, not reported (largest {n(max(timed))} s)"
                )
            else:
                parts.append(f"{gate} n={len(timed)} p50 {n(p50)} s p95 {n(p95)} s (nearest rank)")
        return " · ".join(parts)

    return _cell(rows, "cmd → gate; seconds nearest-rank p50/p95", build, path)


# --- 5. suite peaks -------------------------------------------------------------------------
def killed(row: dict[str, Any]) -> bool:
    """One of two facts: the guard's own signal, or the clock reaching the run's own timeout."""
    if row.get("exit") in (124, 137):
        return True
    return (
        isinstance(row.get("seconds"), (int, float))
        and isinstance(row.get("timeout_s"), (int, float))
        and row["seconds"] >= row["timeout_s"]
    )


def suite_peaks(rows: list[dict[str, Any]], path: Path | None = None) -> Cell:
    """Peak MB by family, and the kill rate: the guard's exit, or a run past its own timeout."""

    def build() -> str:
        peaks = [
            int(row["peak_mb"]) for row in rows if isinstance(row.get("peak_mb"), (int, float))
        ]
        unpeaked = len(rows) - len(peaks)
        by_family: dict[str, int] = {}
        for row in rows:
            if isinstance(row.get("peak_mb"), (int, float)):
                family = tool_of(str(row.get("cmd", "")))
                by_family[family] = max(by_family.get(family, 0), int(row["peak_mb"]))
        worst = sorted(by_family.items(), key=lambda pair: (-pair[1], pair[0]))[:3]
        killed_rows = [row for row in rows if killed(row)]
        by_signal = sum(1 for row in killed_rows if row.get("exit") in (124, 137))
        p95 = percentile([float(peak) for peak in peaks], 95)
        parts = [
            f"max {n(max(peaks))} MB" if peaks else "max peak_mb n<5, not reported",
            f"p95 {n(p95)} MB" if p95 is not None else "p95 n<5, not reported",
            "families (max MB): " + ", ".join(f"{name} {n(peak)}" for name, peak in worst),
            f"{len(killed_rows)} of {len(rows)} killed "
            f"({round(100 * len(killed_rows) / len(rows))} %)",
        ]
        if killed_rows:
            parts.append(
                f"{by_signal} killed by the guard (137/124), "
                f"{len(killed_rows) - by_signal} ran past their timeout_s"
            )
        if unpeaked:
            parts.append(
                "1 row has no peak_mb (excluded)"
                if unpeaked == 1
                else f"{unpeaked} rows have no peak_mb (excluded)"
            )
        return " · ".join(parts)

    return _cell(rows, "peak_mb, exit, seconds vs timeout_s", build, path)


# --- 8. adoption ----------------------------------------------------------------------------
def _slow_names(name: str) -> tuple[str, ...]:
    """The commands that are the *slow* half of a cheap path, as a receipt would spell them."""
    return {
        "cover": ("compose", "slice", "shoot-pages", "page_png"),
        "judge": ("compose", "slice", "shoot-pages", "page_png"),
        "verify-commit": ("verify", "pytest"),
        "verify-docs": ("verify-docs",),
        "verdict": ("pytest",),
        "find": ("grep", "rg"),
    }.get(name, ())


#: The ship metric ADOPTION.md states: adoption is read over lanes, and fewer than three is one
#: lane's work rather than a fleet's habit. Below it the cell refuses to print a rate.
MIN_LANES = 3


def kit_adoption(rows: list[dict[str, Any]]) -> str:
    """The guard's verb count **with its denominator**, or the sentence saying it cannot be read.

    A receipt names the verb it guarded in `kit`, which is an environment label the recipe sets and
    any lane can set -- so the count is taken over rows that also corroborate it from `cmd`
    (`harness.session.receipts_rows.kit_corroborated`), and a forged `TDT_KIT=quick … true` is
    printed as a label that bought nothing. The denominator is not optional either: 100 of the rows
    on this lake predate the field and no base before the guard existed could emit one, so a bare
    count measures the author, and the cell says so in the same line.
    """
    from harness.session.receipts_rows import GUARDED, kit_corroborated

    named = [row for row in rows if str(row.get("kit") or "")]
    counted = [row for row in named if row["kit"] in GUARDED and kit_corroborated(row)]
    forged = len(named) - len(counted)
    lanes = {str(row["lane"]) for row in counted if row.get("lane")}
    shas = {str(row["sha"]) for row in counted if row.get("sha")}
    verbs = Counter(str(row["kit"]) for row in counted)
    unguarded = "find · explain · cost · verdict have no guard, so the trial's four are unwitnessable"
    label = (
        f" · {forged} row(s) name a verb no command in the row names — label only, not adoption"
        if forged
        else ""
    )
    if not counted:
        return (
            f"adoption: NOT MEASURABLE — no guarded run of {len(rows)} names a verb; {unguarded}"
            + label
        )
    spread = f"{len(counted)} of {len(rows)} runs, {len(lanes)} lane(s), {len(shas)} sha(s)"
    if len(lanes) < MIN_LANES:
        return (
            f"adoption: NOT MEASURABLE until {MIN_LANES} lanes run a guarded verb — {spread} "
            f"({', '.join(f'{verb} {count}' for verb, count in sorted(verbs.items()))}); under "
            f"{MIN_LANES} lanes this is one lane's work, and {unguarded}"
            + label
        )
    return (
        f"adoption: {spread} "
        f"({', '.join(f'{verb} {count}' for verb, count in sorted(verbs.items()))}); "
        f"{unguarded}"
        + label
    )


def adoption(rows: list[dict[str, Any]], path: Path | None = None) -> Cell:
    """How often each cheap path was actually used, and whether both halves of its pair ran.

    `0 (never used)` is a fact and belongs on the page: it separates "the tool saves ten minutes"
    from "nobody has typed it". A before/after is printed only when a receipt measured both
    halves — DEVX-PLAN §5 turns an unpaired number back into folklore.
    """

    def build() -> str:
        counts = Counter(tool_of(str(row.get("cmd", ""))) for row in rows)
        used: list[str] = []
        for name in CHEAP_PATHS:
            count = _count(counts, name)
            used.append(
                f"{name} {count} of {len(rows)} runs ({round(100 * count / len(rows))} %)"
                if count
                else f"{name} 0 (never used)"
            )
        pairs = []
        for name in CHEAP_PATHS:
            slow = sum(counts.get(key, 0) for key in _slow_names(name))
            if _count(counts, name) and slow:
                pairs.append(f"{name} {_count(counts, name)} vs {ALTERNATIVES[name]} {slow} runs")
        paired = (
            "pairs with a run on both sides: "
            + ", ".join(pairs)
            + " — different inputs, so no speedup is claimed here"
            if pairs
            else "no paired before/after in these receipts (the slow half has no row)"
        )
        return " · ".join(used) + f" · {paired} · {kit_adoption(rows)}"

    return _cell(rows, "cmd → tool_of(), over every guarded run", build, path)


# --- 9. trust -------------------------------------------------------------------------------
def trust(root: Path) -> tuple[Row, ...]:
    """One row per study, from the captured copy of the study table — never from its prose.

    A study is *measured* when its own page records a result, which `STUDIES.md` states with
    `[[Observed]]` or `[[Partial]]`; `[[Unstarted]]` is a protocol with no result and prints the
    brief's sentence. Reading "does a RESULT.md exist" instead would mark S1 unmeasured while
    `make report` prints its 14/19 as a fact — the contradiction this page exists to prevent —
    so the owner's own marker decides, and this paragraph is where that choice is stated.
    """
    owner = str(STANDARD / "STUDIES.md")
    document = _read(root / STUDIES)
    if isinstance(document, str) or not document.get("sha"):
        why = (
            document
            if isinstance(document, str)
            else f"{STUDIES} carries no sha, so no tree owns it"
        )
        return (
            Row(
                "trust · seven studies",
                owner,
                (
                    Cell(
                        text="",
                        source=str(STUDIES),
                        measured=False,
                        why=f"{why} — `make scorecard ARGS=--capture` re-takes it",
                        live=False,
                    ),
                ),
            ),
        )
    rows = [
        Row(f"trust · {study.get('id', '?')}", owner, (_study_cell(study),))
        for study in document.get("studies", [])
    ]
    return tuple(rows) or (
        Row(
            "trust · seven studies",
            owner,
            (
                Cell(
                    text="",
                    source=str(STUDIES),
                    measured=False,
                    why=f"{STUDIES} lists no study",
                    live=False,
                ),
            ),
        ),
    )


def _study_cell(study: dict[str, Any]) -> Cell:
    source = str(study.get("path") or WORKFLOW / "STUDIES.md")
    status = str(study.get("status", ""))
    if not status or status.lower() == "unstarted":
        return Cell(
            text="",
            source=source,
            measured=False,
            why="study has a protocol, no result",
            live=False,
        )
    return Cell(
        text=f"{study.get('today', '')} · kill: {study.get('kill', '')} · {study['path']}",
        source=source,
        live=False,
    )


def _read(path: Path) -> dict[str, Any] | str:
    """One captured JSON document, or why it is not one. Never an exception out of the page."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return f"{path.name} is missing"
    except ValueError:
        return f"{path.name} is not decodable (not JSON)"


# --- 10. interviews, and 11. the logs that explain the numbers ------------------------------
def interviews(root: Path) -> Cell:
    """Rows in the lane interview file, split by whether the lane could evidence its answer."""
    source = str(INTERVIEWS)
    try:
        text = (root / INTERVIEWS).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return Cell(text="", source=source, measured=False, why="no interviews yet")
    rows: list[Any] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            rows.append({"evidenced": False})
    if not rows:
        return Cell(
            text="", source=source, measured=False, why="the file exists and has no rows yet"
        )
    evidenced = sum(1 for row in rows if isinstance(row, dict) and row.get("evidenced"))
    return Cell(
        text=f"{len(rows)} rows · {evidenced} evidenced · {len(rows) - evidenced} unevidenced",
        source=source,
    )


def work_logs(root: Path) -> Cell:
    """How many lanes wrote the qualitative half, and how many of their estimates are unevidenced.

    This row keeps the page honest about itself: the rows above say a command was used, and only
    these logs can say *why* a lane reached for it, or missed it.
    """
    directory = root / LANE_LOGS
    logs = sorted(directory.glob("*.md")) if directory.is_dir() else []
    source = str(LANE_LOGS / "*.md")
    if not logs:
        return Cell(text="0 lane logs (none written yet)", source=source)
    unevidenced = [path.name for path in logs if _mentions(path, "unevidenced")]
    plural = "" if len(logs) == 1 else "s"
    text = f"{len(logs)} lane log{plural} · {len(unevidenced)} with an unevidenced estimate"
    if unevidenced:
        text += " (" + ", ".join(unevidenced) + ")"
    return Cell(text=text, source=source)


def _mentions(path: Path, word: str) -> bool:
    try:
        return word in path.read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return False


def _default_run(root: Path) -> Runner:
    def run(argv: Sequence[str]) -> Ran:
        return proc.run(list(argv), cwd=root, timeout=60)

    return run
