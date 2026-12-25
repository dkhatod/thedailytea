"""Make the merged tree's size budgets and the `>= 50` name and value pins mechanical.

`scripts/size_budgets.json` records every scoped code file at or above 50 lines, and
`scripts/tests/test_check_sizes_write_tree.py` pins both `>= 50` name sets plus the table's values
(`PINNED_ROWS_50`, `PINNED_WRITTEN_50`, `PINNED_BUDGETS`). Two lanes editing code files both touch
those files, so a conflict on them is re-derivable from the merged tree alone:

    uv run python scripts/size_pins.py --check   # exit 1 and name what drifted
    uv run python scripts/size_pins.py --write   # lower stale rows, record unrecorded rows, re-pin
    uv run python scripts/size_pins.py --write --why "<reason>"  # justified raise; reason recorded
    uv run python scripts/size_pins.py --write --why-row path.py="<reason>"  # one row's reason

**Policy.** Every scoped file at or above 50 lines carries a budget row; the ceilings stay 700 for
Python and 1900 for `frontend/src` Svelte. A recorded row may rise only to its scope ceiling and
only with a written reason in `scripts/size_debt_reasons.json`; without `--why`/`--why-row` a
raise refuses with split guidance. A generic `--why` preserves an existing row-specific reason and
names only unreasoned rows; `--why-row PATH=REASON` updates just that row. A raise above the
ceiling refuses even with `--why`; existing over-ceiling debt must already carry a written reason
or the run refuses. A hand-edited budget table is visible
as drift against `PINNED_BUDGETS` and against `HEAD`, and `--write` records a raise only once its
reason is written. Unrecorded >= 50 files are drift on `--check` and recorded at their measured
size on `--write` (never invented headroom).

**What it does, in order.**

1. Measures the tree with `check_sizes.tracked_files(root)` and reads the merged budget table.
2. Classifies every recorded row: dead rows (no measured file) and rows whose file shrank below
   50 lines are dropped; shrunk rows (or stale sub-50 rows now >= 50) are lowered/re-recorded;
   a recorded >= 50 row whose merged actual is **above** its budget is a raise; every scoped >= 50
   file without a row is recorded at its measured size.
3. Applies the drop, the lowerings, the unrecorded rows and any justified raises, then recomputes
   all three pins and rewrites only the `PINNED_*` constant lines in the pin test.

**Safety rules.** A raise without `--why`, a raise above its ceiling, an unreasoned hand-edit
raise versus `HEAD`, an unreasoned new or recorded over-ceiling row, conflict markers in any
input file, or an unreadable file all refuse exit 2 and write nothing; any failed verification is
rolled back to the original bytes of the budget table, pin test and reasons file. Exit:
0 green/unchanged · 1 drift (`--check`) · 2 refused.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
import check_sizes_base  # noqa: E402  # pyrefly: ignore[missing-import]
import check_sizes_guard  # noqa: E402  # pyrefly: ignore[missing-import]
import check_sizes_paths  # noqa: E402  # pyrefly: ignore[missing-import]

BUDGETS = "scripts/size_budgets.json"
TEST = "scripts/tests/test_check_sizes_write_tree.py"
REASONS = "scripts/size_debt_reasons.json"
ROWS_PIN = re.compile(r'^(PINNED_ROWS_50 = ")([0-9a-f]{64})(")$', re.M)
WRITTEN_PIN = re.compile(r'^(PINNED_WRITTEN_50 = ")([0-9a-f]{64})(")$', re.M)
TABLE_PIN = re.compile(r'^(PINNED_BUDGETS = ")([0-9a-f]{64})(")$', re.M)
CONFLICT = re.compile(r"^(?:<{7}|={7}\r?$|>{7}|\|{7})", re.M)

REFUSED = 2


def names_50(rows: Mapping[str, int]) -> list[str]:
    """The sorted names at or above `SMALL_FILE_LINES`: both pins hash this one list shape."""
    return sorted(rel for rel, count in rows.items() if count >= check_sizes.SMALL_FILE_LINES)


def pin(names: Sequence[str]) -> str:
    """The name pin format: sha256 of the newline-joined sorted names."""
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def table_pin(budgets: Mapping[str, int]) -> str:
    """The value pin format: sha256 of the sorted path:budget rows."""
    rows = "\n".join(f"{rel}:{count}" for rel, count in sorted(budgets.items()))
    return hashlib.sha256(rows.encode()).hexdigest()


def pins_of(budgets: Mapping[str, int], files: Sequence[tuple[str, int, int]]) -> tuple[str, str]:
    """(PINNED_ROWS_50, PINNED_WRITTEN_50) from the recorded table and the measured tree files."""
    written = {rel: size for rel, size, _ceiling in files}
    return pin(names_50(budgets)), pin(names_50(written))


def _classify(
    budgets: Mapping[str, int], sizes: Mapping[str, int]
) -> tuple[list[str], list[str], list[tuple[str, int, int]]]:
    """(dropped rows, stale paths to re-record, raises as (path, recorded, actual))."""
    small = check_sizes.SMALL_FILE_LINES
    dropped: list[str] = []
    written: list[str] = []
    raised: list[tuple[str, int, int]] = []
    for rel in sorted(budgets):
        recorded = budgets[rel]
        if rel not in sizes:
            dropped.append(rel)
            continue
        actual = sizes[rel]
        if recorded >= small:
            if actual > recorded:
                raised.append((rel, recorded, actual))
            elif actual < small:
                dropped.append(rel)
            elif actual < recorded:
                written.append(rel)
        elif actual >= small and actual != recorded:
            written.append(rel)
    return dropped, written, raised


def _unrecorded(
    files: Sequence[tuple[str, int, int]], budgets: Mapping[str, int]
) -> list[tuple[str, int, int]]:
    small = check_sizes.SMALL_FILE_LINES
    return [
        (rel, size, ceiling)
        for rel, size, ceiling in files
        if size >= small and budgets.get(rel, 0) < small
    ]


def _post(
    budgets: Mapping[str, int],
    sizes: Mapping[str, int],
    dropped: Sequence[str],
    written: Sequence[str],
    unrecorded: Sequence[tuple[str, int, int]],
    raised: Sequence[tuple[str, int, int]],
) -> dict[str, int]:
    """The table after dropping, lowering, recording unrecorded files and justified raises."""
    gone = set(dropped)
    table = {rel: count for rel, count in budgets.items() if rel not in gone}
    for rel in written:
        table[rel] = sizes[rel]
    for rel, size, _ceiling in unrecorded:
        table[rel] = size
    for rel, _recorded, size in raised:
        table[rel] = size
    return table


def _read_pins(text: str) -> tuple[str, str, str] | None:
    rows = ROWS_PIN.search(text)
    written = WRITTEN_PIN.search(text)
    table = TABLE_PIN.search(text)
    return (rows.group(2), written.group(2), table.group(2)) if rows and written and table else None


def _rewrite_pins(text: str, rows: str, written: str, table: str) -> str:
    text = ROWS_PIN.sub(lambda m: f"{m.group(1)}{rows}{m.group(3)}", text, count=1)
    text = WRITTEN_PIN.sub(lambda m: f"{m.group(1)}{written}{m.group(3)}", text, count=1)
    return TABLE_PIN.sub(lambda m: f"{m.group(1)}{table}{m.group(3)}", text, count=1)


def _say(message: str) -> None:
    print(f"size-pins: {message}")


def _refuse(message: str) -> int:
    print(f"size-pins: REFUSED — {message}", file=sys.stderr)
    return REFUSED


def _why(exc: BaseException) -> str:
    """A rollback's reason: prose for `SystemExit("size: cannot read ...")`, else its code."""
    if isinstance(exc, SystemExit) and not isinstance(exc.code, str):
        return f"the verification exited {exc.code}"
    return str(exc)


def _reasons_text(reasons_file: Path) -> str:
    return reasons_file.read_text(encoding="utf-8") if reasons_file.exists() else "{}\n"


def run(
    root: Path,
    write: bool,
    why: str | None = None,
    *,
    why_rows: Mapping[str, str] | None = None,
) -> int:
    """Check or rewrite the budgets and pins: 0 green/unchanged · 1 drift · 2 refused."""
    budgets_file, test_file = root / BUDGETS, root / TEST
    reasons_file = root / REASONS
    generic = why.strip() if isinstance(why, str) and why.strip() else None
    targeted: dict[str, str] = {}
    for rel, reason in (why_rows or {}).items():
        path = rel.strip() if isinstance(rel, str) else ""
        text = reason.strip() if isinstance(reason, str) else ""
        if not path or not text:
            return _refuse("--why-row requires PATH=REASON with a non-empty path and reason")
        targeted[path] = text
    try:
        budgets_text = budgets_file.read_text(encoding="utf-8")
        test_text = test_file.read_text(encoding="utf-8")
        reasons_text = _reasons_text(reasons_file)
        for path, text in ((BUDGETS, budgets_text), (TEST, test_text), (REASONS, reasons_text)):
            if CONFLICT.search(text):
                return _refuse(f"{path}: conflict markers — resolve the merge conflict first")
        budgets = json.loads(budgets_text)
        reasons = json.loads(reasons_text) if reasons_text.strip() else {}
    except (OSError, json.JSONDecodeError) as exc:
        return _refuse(f"cannot read the budget table, pin test or reasons: {exc}")
    if not isinstance(budgets, dict) or not isinstance(reasons, dict):
        return _refuse("the budget table and reasons file must be JSON objects")
    old_pins = _read_pins(test_text)
    if old_pins is None:
        return _refuse(
            f"{TEST}: no PINNED_ROWS_50 / PINNED_WRITTEN_50 / PINNED_BUDGETS 64-hex constant"
        )
    files = check_sizes.tracked_files(root=root)
    sizes = {rel: size for rel, size, _ceiling in files}
    ceilings = {rel: ceiling for rel, _size, ceiling in files}
    unknown = sorted(rel for rel in targeted if rel not in sizes and rel not in budgets)
    if unknown:
        return _refuse(f"--why-row names a path with no file or budget row: {', '.join(unknown)}")
    dropped, written, raised = _classify(budgets, sizes)
    unrecorded = _unrecorded(files, budgets)
    head_raises = check_sizes_base.budget_raises(root, "HEAD", budgets)
    above_hand = [(rel, old, new) for rel, old, new in head_raises if new > ceilings.get(rel, new)]
    if above_hand:
        for rel, old, new in above_hand:
            print(
                f"size-pins: REFUSED — {rel}: recorded budget {old} -> {new} is above ceiling "
                f"{ceilings.get(rel)}",
                file=sys.stderr,
            )
        return _refuse("above-ceiling debt cannot be raised: split the file by responsibility")
    head_reasons = check_sizes_base.reasons_at_ref(root, "HEAD")
    stale_hand = [
        (rel, old, new)
        for rel, old, new in head_raises
        if not check_sizes_guard.has_reason(reasons, rel)
        or reasons.get(rel) == head_reasons.get(rel)
    ]
    justified: list[str] = []
    if raised:
        missing = [
            rel
            for rel, _recorded, _actual in raised
            if rel not in targeted
            and not check_sizes_guard.has_reason(reasons, rel)
            and not generic
        ]
        if not write or missing:
            for rel, recorded, actual in raised:
                if write and rel not in missing:
                    continue
                print(
                    f"size-pins: REFUSED — {rel}: merged {actual} lines exceeds the recorded "
                    f"budget {recorded} — split the file, or record a justified raise within the "
                    "ceiling with --write --why <reason> or --why-row <path>=<reason>",
                    file=sys.stderr,
                )
            return REFUSED
        above = [
            (rel, recorded, actual, ceilings.get(rel, actual))
            for rel, recorded, actual in raised
            if actual > ceilings.get(rel, actual)
        ]
        if above:
            for rel, recorded, actual, ceiling in above:
                print(
                    f"size-pins: REFUSED — {rel}: {actual} lines exceeds ceiling {ceiling} "
                    f"(was {recorded})",
                    file=sys.stderr,
                )
            return _refuse(
                "a raise within the ceiling is allowed with a written reason; above the ceiling "
                "the fix is to split the file by responsibility"
            )
        justified.extend(rel for rel, _recorded, _actual in raised)
    if head_raises:
        if write:
            missing_head = [
                rel for rel, _old, _new in head_raises if rel not in targeted and not generic
            ]
            if missing_head:
                for rel, old, new in head_raises:
                    if rel not in missing_head:
                        continue
                    print(
                        f"size-pins: REFUSED — {rel}: recorded budget rose {old} -> {new} "
                        "outside the writer — every raise needs a fresh --write --why <reason> "
                        "or --why-row <path>=<reason>",
                        file=sys.stderr,
                    )
                return _refuse(
                    "a recorded budget may rise only with a fresh written reason: use --write "
                    "--why <reason> within the ceiling, or split the file"
                )
            justified.extend(rel for rel, _old, _new in head_raises)
        elif stale_hand:
            for rel, old, new in stale_hand:
                print(
                    f"size-pins: REFUSED — {rel}: recorded budget rose {old} -> {new} outside "
                    "the writer with no fresh written reason — an earlier reason does not "
                    "authorize a later raise",
                    file=sys.stderr,
                )
            return _refuse(
                "a recorded budget may rise only with a fresh written reason: use --write "
                "--why <reason> within the ceiling, or split the file"
            )
    justified = sorted(set(justified))
    post = _post(budgets, sizes, dropped, written, unrecorded, raised)
    try:
        check_sizes_paths.refuse_dead_budget_keys(sizes, post)
        check_sizes_guard.refuse_unreasoned_new_debt(set(sizes), files, budgets, reasons)
        check_sizes_guard.refuse_unreasoned_over_ceiling(files, post, reasons)
    except SystemExit as exc:
        return _refuse(str(exc))
    new_reasons = dict(reasons)
    head_paths = {rel for rel, _old, _new in head_raises}
    for rel in justified:
        if rel in targeted:
            new_reasons[rel] = targeted[rel]
        elif generic is not None and (
            rel in head_paths or not check_sizes_guard.has_reason(reasons, rel)
        ):
            new_reasons[rel] = generic
    rows_pin, written_pin = pins_of(post, files)
    new_test = _rewrite_pins(test_text, rows_pin, written_pin, table_pin(post))
    budgets_drift = post != budgets
    pins_drift = new_test != test_text
    table_drift = old_pins[2] != table_pin(budgets)
    reasons_drift = new_reasons != reasons
    if not budgets_drift and not pins_drift and not table_drift and not reasons_drift:
        _say(f"{BUDGETS} and the >= {check_sizes.SMALL_FILE_LINES} name/value pins match this tree")
        return 0
    if not write:
        for rel in dropped:
            _say(f"{BUDGETS}: {rel} names no measured >= 50 file — row dropped on --write")
        for rel in written:
            _say(f"{BUDGETS}: {rel} recorded {budgets[rel]} -> merged {sizes[rel]} lines (--write)")
        for rel, size, _ceiling in unrecorded:
            if rel not in budgets:
                _say(
                    f"{BUDGETS}: {rel} has no recorded budget ({size} lines) — "
                    "--write records every scoped >= 50 file"
                )
        if table_drift:
            _say(
                f"{BUDGETS}: differs from PINNED_BUDGETS — the table changed outside this writer "
                "(hand edit); run --write, with --why REASON for a justified raise in the ceiling"
            )
        if pins_drift:
            _say(f"{TEST}: pins drifted — run --write")
        return 1
    budgets_bytes, test_bytes = budgets_file.read_bytes(), test_file.read_bytes()
    reasons_bytes = reasons_file.read_bytes() if reasons_file.exists() else None
    try:
        if budgets_drift:
            budgets_file.write_text(
                json.dumps(post, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
        if reasons_drift:
            reasons_file.write_text(
                json.dumps(new_reasons, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
        if pins_drift:
            test_file.write_text(new_test, encoding="utf-8")
        after = json.loads(budgets_file.read_text(encoding="utf-8"))
        after_files = check_sizes.tracked_files(root=root)
        after_sizes = {rel: size for rel, size, _ceiling in after_files}
        left = _classify(after, after_sizes)
        left_unrecorded = _unrecorded(after_files, after)
        final = _read_pins(test_file.read_text(encoding="utf-8"))
        after_reasons = json.loads(reasons_file.read_text(encoding="utf-8"))
        if (
            left != ([], [], [])
            or left_unrecorded != []
            or after != post
            or final != (*pins_of(after, after_files), table_pin(after))
            or after_reasons != new_reasons
        ):
            raise RuntimeError("the tree is not consistent after writing the budgets and pins")
    except (OSError, RuntimeError, json.JSONDecodeError, SystemExit) as exc:
        budgets_file.write_bytes(budgets_bytes)
        test_file.write_bytes(test_bytes)
        if reasons_bytes is None:
            if reasons_file.exists():
                reasons_file.unlink()
        else:
            reasons_file.write_bytes(reasons_bytes)
        return _refuse(f"{_why(exc)} — original bytes restored")
    moved = [f"dropped {len(dropped)} stale row(s)"] if dropped else []
    moved += [f"lowered/re-recorded {len(written)} row(s)"] if written else []
    added = [rel for rel, _size, _ceiling in unrecorded if rel not in budgets]
    moved += [f"recorded {len(added)} unrecorded >= 50 row(s)"] if added else []
    moved += [f"justified raised {len(justified)} row(s) with written reason"] if justified else []
    moved += ["re-pinned PINNED_ROWS_50 + PINNED_WRITTEN_50 + PINNED_BUDGETS"] if pins_drift else []
    _say(f"updated {BUDGETS}: {'; '.join(moved) or 'pins only'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="exit 1 and name what drifted")
    mode.add_argument("--write", action="store_true", help="rewrite budgets and re-pin")
    parser.add_argument(
        "--why",
        metavar="REASON",
        help="written reason for a justified raise within the ceiling (requires --write)",
    )
    parser.add_argument(
        "--why-row",
        action="append",
        default=[],
        metavar="PATH=REASON",
        help="row-specific reason for one justified raise; repeatable (requires --write)",
    )
    args = parser.parse_args(argv)
    if args.why is not None and not args.write:
        parser.error("--why requires --write")
    if args.why_row and not args.write:
        parser.error("--why-row requires --write")
    why_rows: dict[str, str] = {}
    for item in args.why_row:
        rel, sep, reason = item.partition("=")
        if not sep or not rel.strip() or not reason.strip():
            parser.error("--why-row must be PATH=REASON with a non-empty path and reason")
        why_rows[rel.strip()] = reason.strip()
    return run(ROOT, write=args.write, why=args.why, why_rows=why_rows)


if __name__ == "__main__":
    raise SystemExit(main())
