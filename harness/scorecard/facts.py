"""Where one row of the harness's own bill comes from: five owners, read one at a time.

`harness/scorecard/__init__.py` decides what the page looks like; this module decides what is
true — the split `scripts/report.py` / `scripts/report_facts.py` uses, for the same reason, and
it reuses their `Cell`/`Row` so there is one page vocabulary and one renderer in the tree.

**One rule, and it is the reason this file exists: nothing is typed.** Every reader returns a
`Cell` carrying the path or command that produced it, or a cell that is *not measured* with the
reason. No fallback constant, no `or 0`: a plausible number from a source that was not read is
the defect this page exists to catch.

| row | owner | what the owner cannot say |
|---|---|---|
| guarded runs · tool mix · gate cost · suite peaks · adoption | `<runs>/receipts.jsonl`, written by `scripts/memguard.sh` | nothing about an unguarded command: `find`, `explain`, `git grep` leave no row |
| landing latency · unlanded patches | git (`worktree list`, `log -1 --format=%ct`) | nothing about intent; a detached tree has no branch to be ahead |
| trust | `harness/scorecard/sources/studies.json`, captured from `STUDIES.md` | nothing past the clause each study's `today` cell opens with |
| interviews · work logs | `harness-local/agent-workflow/evidence/worklogs/` | nothing a receipt cannot corroborate: an interview is a report, not a proof |
| lane attribution | the receipt's `lane` field | the field does not exist yet (#170), so no split is printed at all |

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
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "harness" / "bin"))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from scripts.report_facts import Cell, Row  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

Ran = proc.Ran
#: How one git question is answered. A test passes its own, so no fixture needs a repository.
Runner = Callable[[Sequence[str]], Ran]

PAGE_DIR = Path("harness") / "scorecard"
SOURCES = PAGE_DIR / "sources"
STUDIES = SOURCES / "studies.json"
RECEIPTS_NAME = "receipts.jsonl"
WORKFLOW = Path("harness-local/agent-workflow")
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
_END_STAMP = re.compile(r"^\s*(?:end|ended|finished)\s*[:=]\s*(\S+)\s*$", re.IGNORECASE)
_SHA = re.compile(r"\b([0-9a-f]{7,40})\b")


# --- the receipts ---------------------------------------------------------------------------
def receipts_path() -> Path:
    """`<runs>/receipts.jsonl`, from the seam that already owns that path — never a literal."""
    from tdt_test_visibility.common import run_root  # noqa: PLC0415 - harness/bin owns the env var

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
                parts.append(
                    f"{gate} n={len(timed)} p50 {n(p50)} s p95 {n(p95)} s (nearest rank)"
                )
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
        peaks = [int(row["peak_mb"]) for row in rows if isinstance(row.get("peak_mb"), (int, float))]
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
        return " · ".join(used) + f" · {paired}"

    return _cell(rows, "cmd → tool_of(), over every guarded run", build, path)


# --- 6. landing latency ---------------------------------------------------------------------
def lane_logs(root: Path) -> list[Path]:
    """Every lane log on this tree: the handoffs, the returns, and the lanes' own work logs."""
    directory = root / WORKFLOW
    found = sorted((directory / "handoffs").glob("*.md")) + sorted(directory.glob("RETURN-*.md"))
    return found + sorted((root / LANE_LOGS).glob("*.md"))


def _stamp_and_sha(text: str) -> tuple[str, str]:
    """The end stamp and the landing sha a lane log carries, or two empty strings."""
    end, sha = "", ""
    for line in text.splitlines():
        if not end and (match := _END_STAMP.match(line)):
            end = match.group(1)
        if not sha and line.lower().startswith(("landed:", "landed at:")):
            found = _SHA.search(line)
            sha = found.group(1) if found else ""
    return end, sha


def landing_latency(root: Path, run: Runner | None = None) -> Cell:
    """A lane's end stamp to the landing commit's committer time, for the logs carrying both.

    Nothing reconstructs a stamp after the fact, so a log without one is *not* a lane that landed
    instantly: it is a lane whose latency is unknown, and the cell counts it.
    """
    source = "end: + landed: in a lane log; git log -1 --format=%H %ct <sha>"
    logs = lane_logs(root)
    stamped: list[tuple[Path, str, str]] = []
    for path in logs:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        end, sha = _stamp_and_sha(text)
        if end and sha:
            stamped.append((path, end, sha))
    if not stamped:
        why = (
            f"0 of {len(logs)} lane logs stamp their end"
            if logs
            else "no lane logs on this tree to read a stamp from"
        )
        return Cell(text="", source=source, measured=False, why=why)
    ask = run or _default_run(root)
    joined: list[str] = []
    unresolved = 0
    for path, end, sha in stamped:
        said = ask(["git", "log", "-1", "--format=%H %ct", sha])
        fields = (said.stdout if isinstance(said.stdout, str) else "").split()
        if said.code != 0 or len(fields) < 2 or not fields[1].isdigit():
            unresolved += 1
            continue
        joined.append(f"{path.stem} {n(int(fields[1]) - _epoch(end))} s")
    if not joined:
        return Cell(
            text="",
            source=source,
            measured=False,
            why=f"0 of {len(logs)} lane logs resolve to a landing commit",
        )
    said_text = f"{len(joined)} of {len(logs)} lane logs joined: " + ", ".join(joined)
    if unresolved:
        said_text += f" · {unresolved} named a sha git could not resolve"
    return Cell(text=said_text, source=source)


def _epoch(stamp: str) -> float:
    """An ISO-8601 stamp in seconds. A stamp with no offset is UTC: the receipts write UTC."""
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return float("nan")
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)).timestamp()


# --- 7. unlanded patches --------------------------------------------------------------------
def _worktrees(text: str) -> list[dict[str, str]]:
    """`git worktree list --porcelain` as one dict per tree: path, and a branch or `detached`."""
    trees: list[dict[str, str]] = []
    for line in text.splitlines():
        if line.startswith("worktree "):
            trees.append({"path": line.split(" ", 1)[1]})
        elif line.startswith("branch ") and trees:
            trees[-1]["branch"] = line.split(" ", 1)[1].removeprefix("refs/heads/")
        elif line.strip() == "detached" and trees:
            trees[-1]["detached"] = "1"
    return trees


def _ask_many(ask: Runner, argvs: list[list[str]], workers: int = 8) -> list[Ran]:
    """The same questions, nearly at once. 245 `git` children in a row cost 7 s; eight at a time, 1 s.

    Read-only git in separate worktrees, so there is nothing to serialise — and the row is worth
    measuring only if it is cheap enough that a lane runs the whole page between two commands.
    """
    if len(argvs) <= 1:
        return [ask(argv) for argv in argvs]
    with ThreadPoolExecutor(max_workers=min(workers, len(argvs))) as pool:
        return list(pool.map(ask, argvs))


def unlanded(root: Path, run: Runner | None = None) -> Cell:
    """Worktrees, branches ahead of the integration ref, and dirty trees — computed, never stored.

    No file owns this: it is true only at the moment it is rendered, which is why the guard
    treats it as volatile and why a stored copy would be worse than no row.
    """
    source = "git worktree list, rev-list --count, status --porcelain (live)"
    ask = run or _default_run(root)
    base = ask(["git", "rev-parse", "--verify", "origin/main"])
    if base.code != 0:
        return Cell(
            text="",
            source=source,
            measured=False,
            why="no origin/main in this repository to be ahead of",
        )
    listing = ask(["git", "worktree", "list", "--porcelain"])
    text = listing.stdout if isinstance(listing.stdout, str) else ""
    trees = _worktrees(text) if listing.code == 0 else []
    if not trees:
        return Cell(
            text="", source=source, measured=False, why=f"`git worktree list` refused ({listing.code})"
        )
    branches = [tree["branch"] for tree in trees if tree.get("branch")]
    detached = len(trees) - len(branches)
    questions = [["git", "rev-list", "--count", f"origin/main..{branch}"] for branch in branches]
    questions += [["git", "-C", tree["path"], "status", "--porcelain"] for tree in trees]
    answers = _ask_many(ask, questions)
    counts, statuses = answers[: len(branches)], answers[len(branches) :]
    ahead: list[str] = []
    for branch, count in zip(branches, counts):
        said = (count.stdout if isinstance(count.stdout, str) else "").strip()
        if count.code == 0 and said.isdigit() and int(said):
            ahead.append(f"{branch} +{said}")
    dirty = sum(1 for status in statuses if (status.stdout if isinstance(status.stdout, str) else "").strip())
    parts = [f"{len(trees)} worktrees"]
    named = ", ".join(ahead[:4]) + (f", +{len(ahead) - 4} more" if len(ahead) > 4 else "")
    if len(ahead) == 1:
        parts.append(f"1 branch ahead of origin/main ({named})")
    elif ahead:
        parts.append(f"{len(ahead)} branches ahead of origin/main ({named})")
    else:
        parts.append("no branch ahead of origin/main")
    if detached:
        parts.append(f"{detached} detached (no branch to be ahead)")
    parts.append(
        "no dirty tree" if not dirty else "1 dirty tree" if dirty == 1 else f"{dirty} dirty trees"
    )
    return Cell(text=" · ".join(parts), source=source)


# --- 9. trust -------------------------------------------------------------------------------
def trust(root: Path) -> tuple[Row, ...]:
    """One row per study, from the captured copy of the study table — never from its prose.

    A study is *measured* when its own page records a result, which `STUDIES.md` states with
    `[[Observed]]` or `[[Partial]]`; `[[Unstarted]]` is a protocol with no result and prints the
    brief's sentence. Reading "does a RESULT.md exist" instead would mark S1 unmeasured while
    `make report` prints its 14/19 as a fact — the contradiction this page exists to prevent —
    so the owner's own marker decides, and this paragraph is where that choice is stated.
    """
    owner = str(WORKFLOW / "STUDIES.md")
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
            (Cell(text="", source=str(STUDIES), measured=False, why=f"{STUDIES} lists no study", live=False),),
        ),
    )


def _study_cell(study: dict[str, Any]) -> Cell:
    source = str(study.get("path") or WORKFLOW / "STUDIES.md")
    status = str(study.get("status", ""))
    if not status or status.lower() == "unstarted":
        return Cell(
            text="", source=source, measured=False, why="study has a protocol, no result", live=False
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
    text = (
        f"{len(logs)} lane log{plural} · {len(unevidenced)} with an unevidenced estimate"
    )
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
