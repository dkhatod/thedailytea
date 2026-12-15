"""`make denominator`: the instruments that print a rate, and the population each one speaks for.

Seven instruments in this tree printed a rate over a subset of the population they name, and none of
the seven printed the subset (ADR 0195). Each was found by a different lane and fixed as its own bug;
the eighth fix is what this file stops. It is a **registry, not a dashboard**: a dashboard would
*quote* these numbers, and the defects are in production, not in presentation. So every row is a
name, the axis it counts, and a **callable** that returns the row's real numbers from the real source
of truth — never a hard-coded constant, because a constant is the page inventing its own confidence.

Three verdicts, and the middle one is the point:

- **DENOMINATED** — the rate is above the floor *and* its eligible set is the whole population.
- **UNKNOWN** — with the reason: below the floor, or a population nothing can enumerate, or the
  store is absent. A zero that means "not tried" is the defect this ADR exists to kill.
- **UNREGISTERED** — a name with no way to compute its numbers. That is a red (exit 1), and it is the
  ratchet: the row count may not rise without a row.

`exit 0` when every registered row prints a denominator or an UNKNOWN with a reason; `exit 1` on an
UNREGISTERED row or a CONTRADICTION (an instrument counting more items than the population holds);
`exit 2` on ``--only`` naming no registered instrument.

Usage: ``uv run python scripts/denominator.py [--root PATH] [--only NAME]`` — or ``make denominator``.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.core.denominator import denominator  # noqa: E402 - after ROOT

#: The prefixes `coverage_collect` can speak for: the candidate population of an affected-test edge.
SOURCE_PREFIXES = ("backend/app/", "frontend/src/")
SOURCE_SUFFIXES = (".py", ".ts", ".svelte")
#: Seconds a lake query may take before the row reports UNKNOWN rather than hanging the gate.
LAKE_TIMEOUT_S = 20


@dataclass(frozen=True)
class Reading:
    """One row's numbers, or ``None`` numbers and the reason they are unknown."""

    measured: int | None
    eligible: int | None
    reason: str | None = None


@dataclass(frozen=True)
class Instrument:
    name: str
    axis: str
    #: ``None`` is the UNREGISTERED row: the name is known, the way to count it is not.
    read: Callable[[Path], Reading] | None


# --- the shared stores ---------------------------------------------------------------------------


def _shared(root: Path) -> Path:
    """The checkout that owns the shared `.cache`: a linked worktree shares its lake."""
    sys.path.insert(0, str(root / "harness" / "bin"))
    try:
        from tdt_test_visibility.home import shared_checkout  # pyrefly: ignore[missing-import]

        return shared_checkout(root)
    except Exception:  # noqa: BLE001 - a missing observer package is the row's reason, not a crash
        return root


def _lake_file(root: Path) -> Path:
    return _shared(root) / ".cache" / "tdt-visibility" / "visibility.duckdb"


def _jsonl(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    rows = []
    for line in text.splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


# --- the rows ------------------------------------------------------------------------------------


def _claims(root: Path) -> Reading:
    """Resolved predictions over every prediction: the register's own two numbers, no re-derivation."""
    path = root / "claims.jsonl"
    if not path.is_file():
        return Reading(None, None, f"no register at {path.name}")
    # The owner is imported from *this* script's tree: the register's path varies with the root a
    # caller measures, the code that reads it does not.
    sys.path.insert(0, str(ROOT / "harness" / "bin"))
    try:
        import claims as owner  # pyrefly: ignore[missing-import]
    except Exception:  # noqa: BLE001
        return Reading(None, None, "harness/bin/claims.py did not import, so no row was counted")
    predictions, judgements, _broken = owner.load(path)
    today = datetime.datetime.now(datetime.UTC).date()
    resolved = owner._resolved(predictions, owner._verdicts(judgements), today)
    return Reading(len(resolved), len(predictions))


def _reviews(root: Path) -> Reading:
    """Nothing names the reviews this tree needs, so the ledger's own count is not a denominator."""
    ledger = root / "evidence" / "reviews.jsonl"
    if not ledger.is_file():
        return Reading(None, None, "no ledger at evidence/reviews.jsonl")
    rows = _jsonl(ledger)
    quarantined = sum(
        1
        for row in rows
        if row.get("backfilled")
        or str(row.get("independence") or "").startswith("not_applicable (author)")
    )
    prose = sorted((root / "evidence" / "reviews").glob("*.md"))
    return Reading(
        None,
        None,
        f"{len(rows)} ledger row(s), {len(rows) - quarantined} counted; the population to review is"
        f" named by nothing, and {len(prose)} prose page(s) under evidence/reviews/ hold the rest",
    )


def _receipts(root: Path) -> Reading:
    """Rows `memguard.sh` wrote, and how many carry the one field capacity needs (`cpu_s`)."""
    path = _shared(root) / ".cache" / "tdt-visibility" / "runs" / "receipts.jsonl"
    if not path.is_file():
        return Reading(None, None, f"no receipts at {path} — make cost/run has not written one")
    sys.path.insert(0, str(ROOT / "harness"))
    try:
        from core.capacity_report import read_rows  # pyrefly: ignore[missing-import]

        rows, _unreadable = read_rows(path)
    except Exception:  # noqa: BLE001
        rows = _jsonl(path)
    return Reading(sum(1 for row in rows if row.get("cpu_s") is not None), len(rows))


def _law(root: Path) -> Reading:
    """Rules the page states, and how many of them a check enforces (`LANDED` vs `PROSE`)."""
    path = root / "docs" / "harness" / "LAW-QUEUE.md"
    if not path.is_file():
        return Reading(
            None,
            None,
            "docs/harness/LAW-QUEUE.md is not on this tree — UNMERGED at lane/law-track —"
            " so no rule has a status to count",
        )
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return Reading(None, None, f"docs/harness/LAW-QUEUE.md unreadable: {exc}")
    rules = enforceable = 0
    for index, line in enumerate(lines):
        if not line.startswith("## ") or "·" not in line:
            continue
        rules += 1
        status = next((below for below in lines[index + 1 : index + 4] if below.strip()), "")
        if "LANDED @" in status:
            enforceable += 1
    if not rules:
        return Reading(None, None, "docs/harness/LAW-QUEUE.md has no `## <n> · <rule>` heading")
    return Reading(enforceable, rules)


def _trial(root: Path) -> Reading:
    """Lanes whose first move the kit routed, over every lane in the frozen pre-arm cut."""
    path = root / "evidence" / "trial" / "control.jsonl"
    if not path.is_file():
        return Reading(None, None, "no control cut at evidence/trial/control.jsonl")
    rows = _jsonl(path)
    if not rows:
        return Reading(None, None, "evidence/trial/control.jsonl holds no lane")
    return Reading(sum(1 for row in rows if row.get("routed_broad")), len(rows))


def _recordable(root: Path) -> list[str]:
    """Source files `coverage_collect` can speak for, from the tree (never from the lake)."""
    found = []
    for prefix in SOURCE_PREFIXES:
        base = root / prefix
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.suffix in SOURCE_SUFFIXES and path.is_file() and "node_modules" not in path.parts:
                found.append(path.relative_to(root).as_posix())
    return found


def _lake_connection(root: Path):
    lake = _lake_file(root)
    if not lake.is_file():
        return None
    import duckdb

    return duckdb.connect(str(lake), read_only=True)


def _quick(root: Path) -> Reading:
    """Source files a lake run executed, over the files an affected-test edge could ever name."""
    candidates = _recordable(root)
    try:
        conn = _lake_connection(root)
    except Exception as exc:  # noqa: BLE001 - an unreadable lake is the row's reason
        conn = None
        reason = f"the lake did not open ({type(exc).__name__})"
    else:
        reason = f"no lake at {_lake_file(root)}"
    if conn is None:
        return Reading(None, None, reason)
    try:
        covered = {
            row[0] for row in conn.execute("SELECT DISTINCT source_file FROM test_coverage").fetchall()
        }
    except Exception as exc:  # noqa: BLE001
        return Reading(None, None, f"the lake has no test_coverage table ({type(exc).__name__})")
    finally:
        conn.close()
    return Reading(sum(1 for path in candidates if path in covered), len(candidates))


def _lake(root: Path) -> Reading:
    """Runs the lake calls `ok`, and how many runs it holds — with what `ok` actually means.

    Deliberately never a fraction above the floor: `ok` is `parsed >= 1 and failed == 0`, i.e. *some
    worker files existed*, so `7/7` here would be the exact confident zero ADR 0195 names.
    """
    try:
        conn = _lake_connection(root)
    except Exception as exc:  # noqa: BLE001
        return Reading(None, None, f"the lake did not open ({type(exc).__name__})")
    if conn is None:
        return Reading(None, None, f"no lake at {_lake_file(root)}")
    try:
        total, passed = conn.execute(
            "SELECT count(*), count(*) FILTER (WHERE ok) FROM coverage_runs"
        ).fetchone()
    except Exception as exc:  # noqa: BLE001
        return Reading(None, None, f"the lake has no coverage_runs table ({type(exc).__name__})")
    finally:
        conn.close()
    if not total:
        return Reading(None, None, "no coverage run has been ingested")
    return Reading(
        None,
        None,
        f"ok is parsed >= 1 and failed == 0 — some worker files existed, not a complete run:"
        f" {passed} of {total} run(s) carry ok",
    )


#: Every instrument in this tree that prints a rate today. A new one is added here **with its
#: callable** in the same commit, or the row is UNREGISTERED and `make denominator` is red.
INSTRUMENTS: tuple[Instrument, ...] = (
    Instrument("claims", "resolved", _claims),
    Instrument("reviews", "registered", _reviews),
    Instrument("receipts", "with cpu_s", _receipts),
    Instrument("law", "enforceable", _law),
    Instrument("trial", "routed", _trial),
    Instrument("quick", "recordable", _quick),
    Instrument("lake", "ok runs", _lake),
)


def render(instruments: Sequence[Instrument], root: Path) -> tuple[list[str], int]:
    """The page's lines and its exit code: 1 when a row is UNREGISTERED or contradicts itself."""
    lines: list[str] = []
    known = unknown = unregistered = contradictions = 0
    for instrument in instruments:
        where = f"{instrument.name:<13}{instrument.axis:<13}"
        if instrument.read is None:
            unregistered += 1
            lines.append(f"{where}UNREGISTERED — this name has no way to compute its numbers")
            continue
        try:
            reading = instrument.read(root)
        except Exception as exc:  # noqa: BLE001 - a row that crashes is a row that cannot measure
            reading = Reading(None, None, f"the reading raised {type(exc).__name__}: {exc}")
        text = denominator(reading.measured, reading.eligible, reason=reading.reason)
        if "CONTRADICTION" in text:
            contradictions += 1
        elif "UNKNOWN" in text:
            unknown += 1
        else:
            known += 1
        lines.append(f"{where}{text}")
    lines.insert(
        0,
        f"denominator: {len(instruments)} instrument(s) · {known} DENOMINATED · {unknown} UNKNOWN"
        f" · {unregistered} UNREGISTERED",
    )
    return lines, 1 if (unregistered or contradictions) else 0


def main(argv: list[str] | None = None) -> int:
    """``--only`` is one row for a builder's check; a name nothing registers is exit 2.

    Not a quiet empty page: a filter that matches nothing must not look like a clean registry, the
    same rule `claims --lane` follows for a lane that does not exist.
    """
    parser = argparse.ArgumentParser(prog="denominator", description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=str(ROOT), help=f"the tree to measure (default {ROOT})")
    parser.add_argument("--only", metavar="NAME", help="one row by name, for a builder's own check")
    args = parser.parse_args(argv)
    rows = INSTRUMENTS
    if args.only is not None:
        rows = tuple(row for row in INSTRUMENTS if row.name == args.only)
        if not rows:
            known = ", ".join(row.name for row in INSTRUMENTS)
            sys.stderr.write(
                f"denominator: exit 2 — no instrument named '{args.only}'; the registry names: {known}\n"
            )
            return 2
    lines, code = render(rows, Path(args.root).resolve())
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
