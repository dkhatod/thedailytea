"""`make denominator`: the instruments that print a rate, and the population each one speaks for.

Seven instruments in this tree printed a rate over a subset of the population they name, and none of
the seven printed the subset (ADR 0195). Each was found by a different lane and fixed as its own
bug;
the eighth fix is what this file stops. It is a **registry, not a dashboard**: a dashboard would
*quote* these numbers, and the defects are in production, not in presentation. So every row is a
name, the axis it counts, and a **callable** that returns the row's real numbers from the real
source
of truth — never a hard-coded constant, because a constant is the page inventing its own confidence.

Four verdicts, and the middle two are the point:

- **DENOMINATED** — the rate is above a floor the row *declared*, over a population that can change.
- **PARTIAL** — no floor declared: the fraction is the measurement. An append-only store cannot
  reach a floor over its whole history, so declaring one there would hide the number that moves.
- **UNKNOWN** — with the reason: below the declared floor, or a population nothing can enumerate,
  or the store is absent or unreadable. A zero that means "not tried" is the defect this ADR kills.
- **UNREGISTERED** — a name with no way to compute its numbers. That is a red (exit 1), and it is
the
  ratchet: the row count may not rise without a row.

**A row that reads a store prints the store's age.** The deleted `quick` row moved 403/1241 →
4/1241 in fourteen minutes with no code change, because another lane ingested a run; `lake` counts a
run whose `collected_at` is NULL. A number of "whatever is in the store" printed as a number of
"now" is a lie with a neutral face, so every store-backed row carries its newest row timestamp — or
says it has none.

**A registry row is a fraction, and a paragraph is not one.** `quick` printed `? / ?` and both
populations in prose: real facts, but a status paragraph inside a registry of denominators, so the
row left and `make quick` prints the sentence it held (`recordable_line`, ADR 0195 Consequences).

**A partial read is never a certificate.** `read_rows` and every jsonl reader here report the lines
they could not parse, and one torn line turns the row into `UNKNOWN (N of M line(s) unreadable)`:
a store whose half was unreadable must not announce 100 %.

**A crash is not an absence.** A producer that raises prints `NOT MEASURED` and the gate exits 1,
because a bug in a row is the one thing the exit code should catch.

`exit 0` when every registered row prints a denominator or an UNKNOWN with a reason **and** the
count of bare rates in this tree has not risen; `exit 1` on an UNREGISTERED row, a CONTRADICTION,
a row whose producer raised, or a bare rate at a place the baseline set does not hold; `exit 2` on
``--only`` naming nothing registered.

Usage: ``uv run python scripts/denominator.py [--root PATH] [--only NAME]``, or `make denominator`.
"""

from __future__ import annotations

import argparse
import ast
import datetime
import json
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.core.denominator import (  # noqa: E402  # pyrefly: ignore[missing-import]
    FLOOR,
    denominator,
)

#: The prefixes `coverage_collect` can speak for: the candidate population of an affected-test edge.
SOURCE_PREFIXES = ("backend/app/", "frontend/src/")
#: The population the ADR's `quick` row names: files the fast gate can speak for.
GATE_PREFIXES = ("harness/", "scripts/")
SOURCE_SUFFIXES = (".py", ".ts", ".svelte")
#: What a row prints when its store carries no timestamp at all: `evidence/trial/control.jsonl`.
NO_TIMESTAMP = "store has no timestamp"
#: The one phrase a store-backed row appends when it has no store to read.
_NO_STORE = None


@dataclass(frozen=True)
class Reading:
    """One row's numbers, or ``None`` numbers and the reason they are unknown."""

    measured: int | None
    eligible: int | None
    reason: str | None = None
    #: The store's newest row timestamp, or `NO_TIMESTAMP`. `None` for a row that reads no store.
    store: str | None = None


@dataclass(frozen=True)
class Instrument:
    name: str
    axis: str
    #: ``None`` is the UNREGISTERED row: the name is known, the way to count it is not.
    read: Callable[[Path], Reading] | None
    #: Declared **only** where the population can actually change (an enumerable set). `None` means
    #: the fraction is the measurement (append-only, frozen) or the population is undecidable — the
    #: review's ruling on finding 4. One floor for six instruments made every tree print `UNKNOWN`.
    floor: float | None = None


# --- the shared stores ---------------------------------------------------------------------------


def _shared(root: Path) -> Path:
    """The checkout that owns the shared `.cache`: a linked worktree shares its lake."""
    sys.path.insert(0, str(root / "harness" / "bin"))
    try:
        from tdt_test_visibility.home import shared_checkout  # pyrefly: ignore[missing-import]

        return shared_checkout(root)
    except Exception:
        return root


def _lake_file(root: Path) -> Path:
    return _shared(root) / ".cache" / "tdt-visibility" / "visibility.duckdb"


@dataclass(frozen=True)
class Store:
    """A jsonl store, as read: its rows, the lines that were not rows, and why it failed."""

    rows: tuple[dict, ...] = ()
    #: Lines that are not JSON. A half-written tail is the normal case, and it is never fatal.
    torn: int = 0
    missing: bool = False
    #: Why the file could not be read at all. **Not** the same fact as `missing` (0194).
    unreadable: str | None = None


def _jsonl(path: Path) -> Store:
    """Read a jsonl store without hiding an unreadable one behind an empty one."""
    try:
        text = path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        return Store(missing=True)
    except OSError as exc:
        return Store(unreadable=f"{type(exc).__name__}: {exc.strerror or exc}")
    rows: list[dict] = []
    torn = 0
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            torn += 1
    return Store(tuple(rows), torn)


def _newest(rows: Sequence[dict], *fields: str) -> str:
    """The store's newest row timestamp, from the fields its rows stamp themselves with."""
    stamps = [str(row[field]) for row in rows for field in fields if row.get(field)]
    return f"newest row {max(stamps)}" if stamps else NO_TIMESTAMP


def _lower_bound(store: Store, label: str) -> str | None:
    """The reason a counted store is a lower bound, or ``None`` when every line was read."""
    if store.torn:
        return (
            f"{label} has {store.torn} of {len(store.rows) + store.torn} line(s) unreadable —"
            " the fraction is a lower bound, not a measurement"
        )
    return None


def _unreadable(store: Store, label: str) -> Reading | None:
    """``None`` when the store was read; the honest row when it was absent or could not be read."""
    if store.missing:
        return Reading(_NO_STORE, _NO_STORE, f"no {label} — it has not been written on this tree")
    if store.unreadable:
        return Reading(
            _NO_STORE,
            _NO_STORE,
            f"{label} is unreadable ({store.unreadable}) — unreadable is not empty, and not a"
            " measurement",
        )
    return None


# --- the rows ------------------------------------------------------------------------------------


def _claims(root: Path) -> Reading:
    """Resolved predictions over every prediction: the register's numbers, not a re-derivation."""
    path = root / "claims.jsonl"
    store = _jsonl(path)  # classification only; the register's owner does the parsing below
    stopped = _unreadable(store, "register at claims.jsonl")
    if stopped is not None:
        return stopped
    # The owner is imported from *this* script's tree: the register's path varies with the root a
    # caller measures, the code that reads it does not.
    sys.path.insert(0, str(ROOT / "harness" / "bin"))
    try:
        import claims as owner  # pyrefly: ignore[missing-import]
    except Exception:
        return Reading(None, None, "harness/bin/claims.py did not import, so no row was counted")
    predictions, judgements, broken = owner.load(path)
    today = datetime.datetime.now(datetime.UTC).date()
    resolved = owner._resolved(predictions, owner._verdicts(judgements), today)
    reason = f"{len(broken)} line(s) unreadable — the fraction is a lower bound" if broken else None
    return Reading(
        len(resolved),
        len(predictions),
        reason,
        _newest(store.rows, "judged", "written"),
    )


def _reviews(root: Path) -> Reading:
    """Nothing names the reviews this tree needs, so the ledger's own count is not a denominator."""
    store = _jsonl(root / "evidence" / "reviews.jsonl")
    stopped = _unreadable(store, "ledger at evidence/reviews.jsonl")
    if stopped is not None:
        return stopped
    rows = store.rows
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
        _newest(rows, "at"),
    )


def _receipts(root: Path) -> Reading:
    """Rows `memguard.sh` wrote, and how many carry the one field capacity needs (`cpu_s`)."""
    path = _shared(root) / ".cache" / "tdt-visibility" / "runs" / "receipts.jsonl"
    store = _jsonl(path)  # classification only; `read_rows` owns the parse below
    stopped = _unreadable(store, f"receipts at {path}")
    if stopped is not None:
        return stopped
    sys.path.insert(0, str(ROOT / "harness"))
    try:
        from core.capacity_report import read_rows  # pyrefly: ignore[missing-import]

        rows, torn = read_rows(path)
    except Exception:
        rows, torn = list(store.rows), store.torn
    reason = _lower_bound(Store(tuple(rows), torn), "receipts")
    return Reading(
        sum(1 for row in rows if row.get("cpu_s") is not None),
        len(rows),
        reason,
        _newest(rows, "ts"),
    )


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
    store = _jsonl(root / "evidence" / "trial" / "control.jsonl")
    stopped = _unreadable(store, "control cut at evidence/trial/control.jsonl")
    if stopped is not None:
        return stopped
    if not store.rows:
        return Reading(None, None, "evidence/trial/control.jsonl holds no lane", NO_TIMESTAMP)
    return Reading(
        sum(1 for row in store.rows if row.get("routed_broad")),
        len(store.rows),
        _lower_bound(store, "control cut"),
        # The frozen cut stamps no row at all: the honest answer is that it has no age, because a
        # frozen set that changes is a different set.
        _newest(store.rows, "at", "collected_at", "written", "ts"),
    )


def _recordable(root: Path, prefixes: Sequence[str] = SOURCE_PREFIXES) -> list[str]:
    """Source files a collector can speak for, from the tree (never from the lake)."""
    found = []
    for prefix in prefixes:
        base = root / prefix
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix not in SOURCE_SUFFIXES:
                continue
            if "node_modules" in path.parts:
                continue
            found.append(path.relative_to(root).as_posix())
    return found


def _lake_connection(root: Path):
    lake = _lake_file(root)
    if not lake.is_file():
        return None
    import duckdb

    return duckdb.connect(str(lake), read_only=True)


def recordable_line(root: Path = ROOT) -> str:
    """The two populations `make quick` speaks for, counted from the tree — never from the lake.

    This is the sentence the `quick` row held while it was a registry row: the ADR's row speaks for
    **harness + scripts** (`2 of 273 recordable`), `coverage_collect` speaks for `backend/app/` +
    `frontend/src/`, and the lake covers harness files those prefixes cannot hold. Two sets that
    contain neither the other cannot be one fraction, so no fraction is printed — the counts are,
    and they belong to the gate whose affected stage asks the question (ADR 0195, Consequences).
    """
    gate = _recordable(root, GATE_PREFIXES)
    covered = _recordable(root)
    return (
        f"recordable: {len(gate)} file(s) under harness/ + scripts/, which coverage_collect skips,"
        f" so make quick's affected stage has no lake edge for them; {len(covered)} under"
        " backend/app + frontend/src, where it does read the lake — a partial named honestly, never"
        " a fraction over the wrong population"
    )


def _lake(root: Path) -> Reading:
    """Runs the lake calls `ok`, and how many runs it holds — with what `ok` actually means.

    Deliberately never a fraction: `ok` is `parsed >= 1 and failed == 0`, i.e. *some worker files
    existed*, so `7/7` here would be the exact confident zero ADR 0195 names.
    """
    try:
        conn = _lake_connection(root)
    except Exception as exc:
        return Reading(None, None, f"the lake did not open ({type(exc).__name__})")
    if conn is None:
        return Reading(None, None, f"no lake at {_lake_file(root)}")
    try:
        counted = conn.execute(
            "SELECT count(*), count(*) FILTER (WHERE ok), max(collected_at),"
            " count(*) FILTER (WHERE collected_at IS NULL) FROM coverage_runs"
        ).fetchone()
    except Exception as exc:
        return Reading(None, None, f"the lake has no coverage_runs table ({type(exc).__name__})")
    finally:
        conn.close()
    total, passed, newest, undated = counted or (0, 0, None, 0)
    if not total:
        return Reading(None, None, "no coverage run has been ingested")
    store = f"newest run {newest}" if newest else NO_TIMESTAMP
    if undated:
        store += f", {undated} run(s) have no collected_at"
    return Reading(
        None,
        None,
        f"ok is parsed >= 1 and failed == 0 — some worker files existed, not a complete run:"
        f" {passed} of {total} run(s) carry ok",
        store,
    )


#: Every instrument in this tree that prints a rate today. A new one is added here **with its
#: callable** in the same commit, or the row is UNREGISTERED and `make denominator` is red. The
#: floor is declared per row and only where the population can change: `law` counts an enumerable
#: set whose statuses move, while `claims` and `receipts` accumulate, `trial`'s cut is frozen (a
#: floor there can never be reached, so it prints a permanent UNKNOWN that looks like a broken
#: store) and `reviews` / `lake` cannot be counted at all. `quick` was the seventh row and left: it
#: printed `? / ?` and no fraction, and its facts are `make quick`'s (`recordable_line`).
INSTRUMENTS: tuple[Instrument, ...] = (
    Instrument("claims", "resolved", _claims),
    Instrument("reviews", "registered", _reviews),
    Instrument("receipts", "with cpu_s", _receipts),
    Instrument("law", "enforceable", _law, FLOOR),
    Instrument("trial", "routed", _trial),
    Instrument("lake", "ok runs", _lake),
)


def render(instruments: Sequence[Instrument], root: Path) -> tuple[list[str], int]:
    """The page's lines and its exit code: 1 on an UNREGISTERED, contradictory or crashed row."""
    lines: list[str] = []
    known = partial = unknown = unregistered = contradictions = crashed = 0
    for instrument in instruments:
        where = f"{instrument.name:<13}{instrument.axis:<13}"
        if instrument.read is None:
            unregistered += 1
            lines.append(f"{where}UNREGISTERED — this name has no way to compute its numbers")
            continue
        try:
            reading = instrument.read(root)
        except Exception as exc:
            # A crash is not a measurement of absence (0194): it is a bug in the row, and the exit
            # code is the only place this gate can say so — `render` catching it made a dead row
            # print a clean UNKNOWN at exit 0.
            crashed += 1
            lines.append(f"{where}NOT MEASURED — the reading raised {type(exc).__name__}: {exc}")
            continue
        text = denominator(reading.measured, reading.eligible, instrument.floor, reading.reason)
        if "CONTRADICTION" in text:
            contradictions += 1
        elif "PARTIAL" in text:
            partial += 1
        elif "UNKNOWN" in text:
            unknown += 1
        else:
            known += 1
        lines.append(f"{where}{text}" + (f" · {reading.store}" if reading.store else ""))
    lines.insert(
        0,
        f"denominator: {len(instruments)} instrument(s) · {known} DENOMINATED · {partial} PARTIAL"
        f" · {unknown} UNKNOWN · {unregistered} UNREGISTERED · {crashed} CRASHED",
    )
    lines.append(
        f"stores: measured tree {root} · shared lake {_shared(root) / '.cache' / 'tdt-visibility'}"
        " — a linked worktree reads the main checkout's lake, which is why this line exists"
    )
    return lines, 1 if (unregistered or contradictions or crashed) else 0


# --- the ratchet the ADR promised, which is a set of rates in the tree ---------------------------

#: Directories no tracked source lives under, pruned before they are walked: `.venv` is 759 MB.
SKIP_DIRS = frozenset({".venv", "node_modules", ".git", ".cache", "harness-local", "__pycache__"})
#: The baseline the ratchet is measured against: a **set** of `path:line`, never a count, because a
#: count cannot see membership — three offenders appearing while three vanished left the old count
#: at 7 and the gate green (review of `lane/denominator-truth`, finding 5c).
BASELINE_FILE = Path("scripts") / "denominator_baseline.json"
#: The blindness, stated where a reader sees it (finding 5d): the counter reads f-strings only.
_CANNOT_SEE = (
    'cannot see `.format`, `+ "%"` or `str(round(x))` rates, or a count formatted in another'
    " statement"
)


def _python_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for directory, dirs, files in os.walk(root):
        dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS)
        found.extend(Path(directory) / name for name in files if name.endswith(".py"))
    return sorted(found)


def _formats_a_percentage(node: ast.FormattedValue, parent: ast.AST | None) -> bool:
    """An f-string conversion that formats a percentage — *not* an `strftime` date format.

    `f"{d:.0%}"` is a percentage and `f"{d:%b}"` is a month name. The difference is the spec: a
    percentage spec holds exactly one `%`, at the end, because `%` is the conversion's type char,
    while a date directive carries a letter after each `%`. Three of the seven "offenders" the
    first counter found were `%a`/`%b`/`%A %d %B %Y` date formats (finding 5a).
    """
    spec = node.format_spec
    if isinstance(spec, ast.JoinedStr):
        text = ""
        for part in spec.values:
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                text += part.value
        if text.rstrip().endswith("%") and text.count("%") == 1:
            return True
    if isinstance(parent, ast.JoinedStr):
        values = parent.values
        index = next((at for at, part in enumerate(values) if part is node), None)
        if index is not None and index + 1 < len(values):
            after = values[index + 1]
            if isinstance(after, ast.Constant) and isinstance(after.value, str):
                return after.value.lstrip().startswith("%")
    return False


def _statement(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> ast.AST:
    """The innermost statement a conversion is printed in — the `print`/`return`, not the function.

    The first version climbed to the top-level `def` and searched the whole body for the word
    `measured`, so a rate inside any function that ever names a denominator looked denominated: that
    is why `claims.py`'s prints and `report_facts.py`'s bare rate were read the same way.
    """
    while node in parents and not isinstance(node, ast.stmt):
        node = parents[node]
    return node


def _prints_a_count(
    node: ast.FormattedValue, statement: ast.AST, parents: dict[ast.AST, ast.AST]
) -> bool:
    """Another number printed in the same statement: `{n:>3} {hit * 100:>5.0f}%`.

    A rate whose count is printed beside it carries its denominator (obligation 1), even when the
    count is not a division — `claims.py` prints `n` and the percentage in one line. A second rate
    is not a population, so it does not denominate. Deliberately generous: a false "denominated" is
    a missed catch, a false "bare" is a red nobody can act on, and the ADR only counts appearances.
    """
    for other in ast.walk(statement):
        if not isinstance(other, ast.FormattedValue) or other is node:
            continue
        if isinstance(other.value, ast.Constant):
            continue  # a literal label, not a count
        if _formats_a_percentage(other, parents.get(other)):
            continue  # two rates on one line denominate neither
        return True
    return False


def rate_lines(root: Path) -> tuple[list[str], int]:
    """``(bare rates as `path:line`, every rate line found)`` across this tree's python.

    What it cannot see, said plainly: a percentage built with `.format()` or `+ "%"` or
    `str(round(x))` (it reads f-string conversions only), and a statement that prints a number which
    is not the population. It reads *text*, so it proves a count is printed on the same statement —
    never that the count is the right population.
    """
    bare: list[str] = []
    total = 0
    for path in _python_files(root):
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (OSError, SyntaxError, ValueError):
            continue
        parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
        for node in ast.walk(tree):
            if not isinstance(node, ast.FormattedValue):
                continue
            if not _formats_a_percentage(node, parents.get(node)):
                continue
            total += 1
            if _prints_a_count(node, _statement(node, parents), parents):
                continue
            bare.append(f"{path.relative_to(root).as_posix()}:{node.lineno}")
    return sorted(set(bare)), total


def _baseline(root: Path) -> set[str]:
    """The `path:line` places measured bare. A set: a fall must not cancel an appearance."""
    try:
        data = json.loads((root / BASELINE_FILE).read_text(encoding="utf-8"))
        return {str(place) for place in data["offenders_at_measurement"]}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def rate_audit(root: Path) -> tuple[str, int]:
    """ADR 0195 obligation 4: name the rates printed with no denominator, and fail on a new place.

    The counter prints its own rate with its own denominator, which is the least it owes the page,
    and it prints what it cannot see — an overstatement here is the defect it exists to count.
    """
    bare, total = rate_lines(root)
    baseline = _baseline(root)
    found = set(bare)
    fresh = sorted(found - baseline)
    gone = sorted(baseline - found)
    where = (
        f"bare rates: {len(found)} of {total} rate line(s) print no denominator"
        f" (baseline {len(baseline)} place(s))"
    )
    fell = (
        f" · GONE: {', '.join(gone[:4])} — a fall does not licence a rise; take it out of"
        f" {BASELINE_FILE}"
        if gone
        else ""
    )
    if fresh:
        named = ", ".join(fresh[:4]) + (f" and {len(fresh) - 4} more" if len(fresh) > 4 else "")
        return (
            f"{where} — RISEN: the ratchet moved. Offenders: {named}{fell} · {_CANNOT_SEE}"
            f" · raise {BASELINE_FILE} only with a reason a reader would accept",
            1,
        )
    return f"{where} · {_CANNOT_SEE}{fell}", 0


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
                f"denominator: exit 2 — no instrument named '{args.only}'; the registry names:"
                f" {known}\n"
            )
            return 2
    root = Path(args.root).resolve()
    lines, code = render(rows, root)
    audit, audit_code = rate_audit(root)
    print("\n".join([*lines, audit]))
    return code or audit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
