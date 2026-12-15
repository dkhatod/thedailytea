"""Which command class costs what, from the receipts the guard already wrote.

`make capacity-report` (and `python -m harness.core.capacity report`) answers one question the
capacity rung cannot be set without: **per command class, what does a run actually cost?** It reads
`<runs>/receipts.jsonl` and prints n · peak p50/p95 · `cpu_s` p50/p95 · wall `seconds` p50/p95 ·
kills, then the weight the CPU queue would book.

Four rules make the table evidence rather than a brochure, and each has a test named after the
accident it prevents:

1. **The mapping is printed.** Every row is assigned a class by `CLASS_RULES` (first match wins) and
   the rule that assigned it is on the page, so a reader can argue with the rule instead of only
   with the number.
2. **p95 appears only at n >= 5.** Two rows are not a percentile; the page says `n<5, not reported`
   and never extrapolates.
3. **A null is not a zero.** A row with `peak_mb` null is excluded from every column *and counted*,
   because a missing peak read as 0 MB prices a 10 GB suite as free.
4. **A kill is not a duration.** `kill_rule` names which rule fired (`exit` 124/137, or `seconds`
   within 2 s of the cap), and a class whose runs all died of their cap says `p95 is a lower bound
   (all runs killed)` instead of presenting the cap as the work's duration.

`cpu_s` (utime+stime, from the guard's `wait4`) is preferred for the tier because `seconds` alone
conflates a run asleep on IO with one burning four cores; rows that predate `cpu_s` fall back to the
named RAM tiers and the page says `tier from ram (no cpu_s in these rows)`. A class with no rows is
named with `tier unknown (0 receipts) -- assuming 1 core`, because an omitted class reads as free.

`as_dict()` is the same table for the queue, so the page and the consumer cannot disagree.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from harness.bin.tdt_test_visibility.home import run_root  # pyrefly: ignore[missing-import]

# --- the profiler: which class costs what -----------------------------------------------------

#: One class per row, first match wins, on the *command text* the guard recorded. The order is the
#: rule: `pytest_counts` is a report, not a test run, and a `make verify-static` is a gate, not a
#: `make`. Printed with every table (`Report.mapping_text`) so a reader can argue with the rule
#: that produced a number instead of only with the number.
CLASS_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("verify-static", ("static_delta", "verify-static")),
    ("verify-docs", ("verify-docs", "verify_docs", "docs-drift")),
    ("verify-full", ("verify-full", "verify_full")),
    ("observe run", ("observe run", "observe-run")),
    ("make tests", ("make tests", "tests_cmd")),
    ("compose", ("make cover", "make judge", "compose")),
    ("report", ("pytest_counts", "scripts/cost.py", "make cost", "capacity-report")),
    ("raw pytest", ("pytest", "py.test")),
    ("other", ()),
)

CLASS_NAMES: tuple[str, ...] = tuple(name for name, _ in CLASS_RULES)

#: p95 is a percentile of *something*: five rows is the smallest n where the 95th percentile is
#: not simply the maximum quietly wearing a statistical name.
P95_MIN_N = 5

#: A run within this many seconds of its cap died of the cap even when its exit code says 0
#: (a suite that traps the signal, or a shell that turns 124 into 0).
CAP_SLACK_S = 2


def command_class(cmd: Any) -> str:
    """The class a command belongs to, by `CLASS_RULES`' order: first match wins."""
    text = str(cmd or "")
    for name, needles in CLASS_RULES:
        if not needles:
            return name
        if any(needle in text for needle in needles):
            return name
    return "other"


def kill_rule(row: dict[str, Any]) -> str | None:
    """Why this row counts as a kill: `"exit"` (124/137), `"cap"` (died at its budget), or `None`.

    Both rules are reported separately because they say different things: `exit` is a number the
    kernel or coreutils handed us, `cap` is a run whose `seconds` reached its `timeout_s` and whose
    code cannot be trusted. Presenting either as a duration is how 495 s on a 500 s cap became a
    "measurement" of a class.
    """
    code = row.get("exit")
    if isinstance(code, int) and not isinstance(code, bool) and code in (124, 137):
        return "exit"
    seconds = row.get("seconds")
    cap = row.get("timeout_s")
    if (
        isinstance(seconds, (int, float))
        and not isinstance(seconds, bool)
        and isinstance(cap, (int, float))
        and not isinstance(cap, bool)
        and seconds >= float(cap) - CAP_SLACK_S
    ):
        return "cap"
    return None


def _percentile(values: Sequence[float], fraction: float) -> float | None:
    """Nearest-rank percentile: the value at or below which `fraction` of the rows fall."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(fraction * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


@dataclass(frozen=True)
class Stats:
    """A percentile pair that knows how many rows it speaks for, and stays silent below five."""

    n: int = 0
    p50: float | None = None
    p95: float | None = None

    @property
    def reported(self) -> bool:
        """Whether `p95` is a measurement rather than a maximum in disguise."""
        return self.p95 is not None

    def as_dict(self) -> dict[str, Any]:
        return {"n": self.n, "p50": self.p50, "p95": self.p95, "reported": self.reported}


def _stats(values: Sequence[float]) -> Stats:
    return Stats(
        n=len(values),
        p50=_percentile(values, 0.50),
        p95=_percentile(values, 0.95) if len(values) >= P95_MIN_N else None,
    )


@dataclass
class Group:
    """One command class's measured cost, and where its weight came from.

    Two counts, because they answer two questions: `rows` is how many runs the class has (a class
    with runs and no peaks is not the same thing as a class with no runs), and `n` is how many of
    them can be *priced* -- a row whose `peak_mb` is null is excluded from every column and only
    counted, because a missing peak read as 0 MB prices a 10 GB suite as free.
    """

    name: str
    rows: int = 0
    n: int = 0
    no_peak: int = 0
    peak: Stats = field(default_factory=Stats)
    cpu: Stats = field(default_factory=Stats)
    seconds: Stats = field(default_factory=Stats)
    #: Descendants the guard's census counted under a run (`children_peak`): the width the machine
    #: actually held, as against the width an argv asked for. Rows recorded before the field landed
    #: have none, and `children_measured` says how many do -- an unpriced column is a debt,
    #: not a zero.
    children: Stats = field(default_factory=Stats)
    children_measured: int = 0
    kills: dict[str, int] = field(default_factory=dict)
    cores: float | None = None
    weight: int = 1
    weight_source: str = "unknown"  # cpu | ram | override | unknown

    @property
    def killed(self) -> int:
        return sum(self.kills.values())

    @property
    def all_killed(self) -> bool:
        """Every row died of its cap: the p95 is a floor, not the work's duration."""
        return self.rows > 0 and self.killed >= self.rows

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "n": self.n,
            "rows": self.rows,
            "no_peak": self.no_peak,
            "peak": self.peak.as_dict(),
            "cpu": self.cpu.as_dict(),
            "seconds": self.seconds.as_dict(),
            "children": self.children.as_dict(),
            "children_measured": self.children_measured,
            "kills": dict(self.kills),
            "cores": self.cores,
            "weight": self.weight,
            "weight_source": self.weight_source,
        }


def _column(rows: Sequence[dict[str, Any]], key: str) -> list[float]:
    """One numeric column of a class's rows, nulls dropped: excluded rows are counted elsewhere."""
    return [value for value in (_as_number(row.get(key)) for row in rows) if value is not None]


def _weight_from_ram(peak_mb: float | None) -> int:
    """The named tiers, for the rows that predate `cpu_s`: light <=300 MB, medium <=1 200, heavy."""
    if peak_mb is None:
        return 1
    if peak_mb <= 300:
        return 1
    if peak_mb <= 1200:
        return 2
    return 4


@dataclass
class Report:
    """The profiler's answer: per class n, peaks, CPU, seconds, kills, and a derived weight."""

    runs_dir: Path | None
    rows: int
    groups: list[Group] = field(default_factory=list)
    unreadable: int = 0
    policy: Any = None

    def group(self, name: str) -> Group:
        for group in self.groups:
            if group.name == name:
                return group
        return Group(name=name)

    def cpu_unpriced(self) -> int:
        """Rows whose class cannot report a `cpu_s` percentile: the rung the queue books."""
        return sum(group.rows - group.cpu.n for group in self.groups)

    def cpu_priced(self) -> bool:
        """Whether *any* class can report a `cpu_s` percentile: whether CPU can price this page.

        A page where every `cpu_s` column is `—` is not a cheap page: it is an unmeasured one, and
        the tier table under it is then a RAM guess wearing a CPU heading. `cpu.reported` is the
        same threshold the column uses (`p95` needs `P95_MIN_N` rows), so the answer here cannot
        disagree with a number the reader can see.
        """
        return any(group.cpu.reported for group in self.groups)

    @staticmethod
    def mapping_text() -> str:
        """The class mapping, printed with every table: a number nobody can argue with."""

        lines = ["class mapping (first match wins, on the command text the guard recorded):"]
        for name, needles in CLASS_RULES:
            rule = (
                "anything else"
                if not needles
                else "cmd contains " + " or ".join(f'"{needle}"' for needle in needles)
            )
            lines.append(f"  {name:<14} {rule}")
        return "\n".join(lines)

    def as_dict(self) -> dict[str, Any]:
        """The same table the page prints, for the queue to consume -- never a second opinion."""
        return {
            "runs_dir": str(self.runs_dir) if self.runs_dir is not None else None,
            "rows": self.rows,
            "unreadable": self.unreadable,
            "p95_min_n": P95_MIN_N,
            "mapping": [
                {"class": name, "contains": list(needles)} for name, needles in CLASS_RULES
            ],
            "groups": [group.as_dict() for group in self.groups],
        }

    def text(self) -> str:
        """The page: the table, then the mapping, then every honest caveat the data demands."""
        where = str(self.runs_dir) if self.runs_dir is not None else "(no runs dir)"
        lines = [
            f"capacity report — {self.rows} rows from {where}",
            "",
            f"{'class':<14}{'n':>4}{'peak p50':>11}{'peak p95':>11}{'cpu_s p50':>11}"
            f"{'cpu_s p95':>11}{'sec p50':>9}{'sec p95':>9}{'kills':>7}{'kids p95':>10}",
        ]
        for group in self.groups:
            lines.append(
                f"{group.name:<14}{group.n:>4}"
                f"{_mb(group.peak.p50):>11}{_mb(group.peak.p95):>11}"
                f"{_num(group.cpu.p50):>11}{_num(group.cpu.p95):>11}"
                f"{_sec(group.seconds.p50):>9}{_sec(group.seconds.p95):>9}"
                f"{group.killed or '':>7}"
                f"{_num(group.children.p95):>10}"
            )
        lines += ["", f"{'tier':<8}{'weight':>6}  {'class':<16}source", ""]
        for group in sorted(self.groups, key=lambda got: (got.weight, got.name)):
            source = {
                "cpu": f"cpu_s / seconds (p95 cpu_s {_num(group.cpu.p95)}, "
                f"{_num(group.cores)} cores)",
                "ram": "ram (no cpu_s in these rows)",
                "override": "tier_overrides in the policy",
                "unknown": "unknown",
            }.get(group.weight_source, group.weight_source)
            lines.append(f"{group.weight:>6}  {group.name:<16}{source}")
        lines += [
            "",
            self.mapping_text(),
            "",
            "caveats, because a table reads as if it is all known:",
        ]
        lines += [f"  · {line}" for line in self._caveats()]
        return "\n".join(lines)

    def _caveats(self) -> list[str]:
        notes: list[str] = []
        quiet = [group for group in self.groups if group.rows and not group.peak.reported]
        if quiet:
            notes.append(
                "n<5, not reported: "
                + ", ".join(f"{group.name} ({group.rows} rows)" for group in quiet)
                + " — two rows are not a percentile"
            )
        blind = [group for group in self.groups if group.no_peak]
        if blind:
            total = sum(group.no_peak for group in blind)
            notes.append(
                f"{_rows_phrase(total)} no peak_mb: excluded from every column and counted here "
                f"({', '.join(f'{group.name} {group.no_peak}' for group in blind)}); a null peak "
                "read as 0 MB prices a 10 GB suite as free"
            )
        unwidthed = [group for group in self.groups if group.rows > group.children_measured]
        if unwidthed:
            missing = ", ".join(
                f"{group.name} {group.rows - group.children_measured}" for group in unwidthed
            )
            total = sum(group.rows - group.children_measured for group in unwidthed)
            notes.append(
                f"{_rows_phrase(total)} no children_peak: `kids p95` counts only the rows that "
                f"have it ({missing}); a row recorded before the census landed measured no width, "
                "and 0 would read as a run that held nothing"
            )
        killed = [
            (kind, sum(group.kills.get(kind, 0) for group in self.groups))
            for kind in ("exit", "cap")
        ]
        killed = [(kind, count) for kind, count in killed if count]
        if killed:
            notes.append(
                # The multiplication sign is the brief's own shape and is read by a person.
                f"kills: {', '.join(f'{count} × {kind}' for kind, count in killed)} "  # noqa: RUF001
                "(a kill is exit 124/137, or seconds within 2 s of the cap)"
            )
        floors = [group for group in self.groups if group.all_killed]
        if floors:
            notes.append(
                "p95 is a lower bound (all runs killed): "
                + ", ".join(group.name for group in floors)
                + " — the cap, not the work's duration"
            )
        unmeasured = [group for group in self.groups if group.rows == 0]
        if unmeasured:
            notes.append(
                "tier unknown (0 receipts) — assuming 1 core: "
                + ", ".join(group.name for group in unmeasured)
                + " (an unmeasured class must not read as free)"
            )
        from_ram = [group for group in self.groups if group.weight_source == "ram"]
        if from_ram:
            # Two sentences, because a reader needs both facts and one of them is a refusal:
            # these rows cannot be priced in CPU *and* wall seconds are not a stand-in for it.
            notes.append(
                "tier from ram (no cpu_s in these rows): "
                + ", ".join(group.name for group in from_ram)
            )
            blind = sum(group.rows - group.cpu.n for group in self.groups)
            notes.append(
                f"cpu_s NOT MEASURED (field landed after these rows): {blind} of "
                f"{self.rows} rows carry no cpu_s, so those tiers fell back to the peak column -- "
                "`seconds` is never used as a CPU stand-in, because it conflates a run asleep on "
                "IO with one burning four cores"
            )
        if self.unreadable:
            notes.append(f"{self.unreadable} line(s) were not JSON and were skipped")
        notes.append(
            "cpu_s is utime+stime of the child (wait4); `source` in the tier table says which "
            "column the weight came from"
        )
        return notes


def _mb(value: float | None) -> str:
    return "—" if value is None else f"{value:,.0f} MB"


def _num(value: float | None) -> str:
    return "—" if value is None else f"{value:,.1f}"


def _sec(value: float | None) -> str:
    return "—" if value is None else f"{value:,.0f} s"


def _rows_phrase(count: int) -> str:
    return f"{count} row has" if count == 1 else f"{count} rows have"


def report(
    rows: Sequence[dict[str, Any]],
    *,
    runs_dir: Path | None = None,
    policy: Any = None,
    unreadable: int = 0,
) -> Report:
    """Price every command class in `rows`: n, peak, cpu_s, seconds, kills, and a derived weight.

    The weight is what the queue would book: `cpu_s p95 / seconds p50` cores for a class with five
    or more CPU rows (a `-n 4` suite measures ~3.8 and books 4), the named RAM tiers for a class
    whose rows predate `cpu_s`, and a named "unknown" with a conservative weight for everything
    else. A `tier_overrides` entry in the policy wins over both, and says it did.
    """
    chosen = policy
    overrides = dict(chosen.tier_overrides) if chosen is not None else {}
    buckets: dict[str, list[dict[str, Any]]] = {name: [] for name in CLASS_NAMES}
    for row in rows:
        buckets[command_class(row.get("cmd"))].append(row)
    groups: list[Group] = []
    for name in CLASS_NAMES:
        bucket = buckets[name]
        peaks = _column(bucket, "peak_mb")
        cpu = _column(bucket, "cpu_s")
        seconds = _column(bucket, "seconds")
        children = _column(bucket, "children_peak")
        kills: dict[str, int] = {}
        for row in bucket:
            kind = kill_rule(row)
            if kind:
                kills[kind] = kills.get(kind, 0) + 1
        group = Group(
            name=name,
            rows=len(bucket),
            n=len(peaks),
            no_peak=len(bucket) - len(peaks),
            peak=_stats(peaks),
            cpu=_stats(cpu),
            seconds=_stats(seconds),
            children=_stats(children),
            children_measured=len(children),
            kills=kills,
        )
        _price(group, override=overrides.get(name))
        groups.append(group)
    groups.sort(key=lambda got: (-got.rows, CLASS_NAMES.index(got.name)))
    return Report(
        runs_dir=runs_dir,
        rows=len(rows),
        groups=groups,
        unreadable=unreadable,
        policy=chosen,
    )


def _price(group: Group, override: int | None = None) -> None:
    """Set a group's `cores`, `weight` and `weight_source` from what its rows actually measured."""
    if override is not None:
        group.weight, group.weight_source = max(1, int(override)), "override"
        return
    if group.rows == 0:
        group.weight, group.weight_source = 1, "unknown"
        return
    if group.cpu.reported and group.seconds.p50:
        group.cores = round((group.cpu.p95 or 0) / group.seconds.p50, 3)
        group.weight, group.weight_source = max(1, math.ceil(group.cores)), "cpu"
        return
    if group.peak.reported:
        group.weight, group.weight_source = _weight_from_ram(group.peak.p95), "ram"
        return
    group.weight, group.weight_source = 4, "unknown"


def read_rows(path: Path) -> tuple[list[dict[str, Any]], int]:
    """Every parseable row of a receipts file, and how many lines were not.

    The guard appends while other guards append, so the last line of a read may be half-written: it
    is counted, never fatal. A torn row that silently became `0 MB` would price the machine wrong.
    """
    rows: list[dict[str, Any]] = []
    unreadable = 0
    if not path.is_file():
        return rows, unreadable
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            got = json.loads(line)
        except ValueError:
            unreadable += 1
            continue
        if isinstance(got, dict):
            rows.append(got)
        else:
            unreadable += 1
    return rows, unreadable


def render(argv: Sequence[str], *, policy: Any) -> int:
    """`report [--json] [--path FILE]`: the page a person reads, or the same table for the queue.

    The runs dir comes from `common.run_root()` (never a hardcoded path), exits 2 twice: when there
    is no row to price -- an empty table would read as "everything is cheap" -- and when no row can
    report a `cpu_s` percentile, because then the page's own heading is unmeasured and the RAM
    fallback under it is a guess wearing a CPU label. In both cases the page is still printed: the
    peak and the wall time are real, and a caller that wants them can read past the exit code.
    """
    as_json = "--json" in argv
    path: Path | None = None
    words = [str(word) for word in argv]
    for index, word in enumerate(words):
        if word == "--path" and index + 1 < len(words):
            path = Path(words[index + 1])
        elif word.startswith("--path="):
            path = Path(word.split("=", 1)[1])
    runs_dir = path.parent if path is not None else run_root()
    receipts = path if path is not None else runs_dir / "receipts.jsonl"
    rows, unreadable = read_rows(receipts)
    if not rows:
        print(
            f"capacity: measured nothing — no receipt row in {receipts}. Run something under "
            "scripts/memguard.sh (or `make tests`), then price it: an empty table would read as "
            "`everything is cheap`",
            file=sys.stderr,
        )
        return 2
    page = report(rows, runs_dir=runs_dir, policy=policy, unreadable=unreadable)
    print(json.dumps(page.as_dict(), indent=2) if as_json else page.text())
    if not as_json:
        print(f"\n{policy.note()}", file=sys.stderr)
    if not page.cpu_priced():
        # The scorecard's standard, applied to the column this page exists for: a `—` in every
        # cpu_s cell is not a measurement of nothing, it is the absence of the measurement the
        # queue needs. Exit 2, so a caller cannot read the RAM fallback as a CPU price.
        print(
            f"capacity: NOT MEASURED — cpu_s in {page.rows - page.cpu_unpriced()} of "
            f"{page.rows} rows, so no class can report a cpu_s percentile and the tier table is a "
            "RAM guess. Re-run a command under scripts/memguard.sh (the guard writes wait4's "
            "utime+stime), then price it again: an unmeasured CPU rung must not read as free",
            file=sys.stderr,
        )
        return 2
    return 0
