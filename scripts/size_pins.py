"""Make the merged tree's size budgets and both `>= 50` name pins mechanical after a train merge.

`scripts/size_budgets.json` records every measured code file's line count at or above
`check_sizes.SMALL_FILE_LINES` (50), and `scripts/tests/test_check_sizes_write_tree.py` pins the
sorted `>= 50` name sets of the recorded table and of a whole-tree `--write` dry run
(`PINNED_ROWS_50`, `PINNED_WRITTEN_50`). Two lanes editing code files both touch those two files,
so a train conflict on them is re-derivable from the merged tree alone:

    uv run python scripts/size_pins.py --check   # exit 1 and name what drifted
    uv run python scripts/size_pins.py --write   # lower stale rows, re-pin both hashes

**What it does, in order.**

1. Measures the tree with `check_sizes.tracked_files(root)` and reads the merged budget table.
2. Classifies every recorded row: a row naming a file with no measured size (dead) or one whose
   file shrank below 50 lines is dropped; a row whose file shrank (or a stale sub-50 row whose
   file is now `>= 50`) is a lowered/stale path; a recorded `>= 50` row whose merged actual is
   **above** the recorded budget is a raise (below).
3. Applies the drop and then runs the **filtered** `scripts/check_sizes.py --write <paths>` for
   the stale paths only. Never the bare whole-tree form: that replaces the table with only the
   files at or above 50 lines and drops the 247 recorded sub-50 rows in one write.
4. Recomputes both pins with `names_50` and `pin` -- the functions the test uses -- and rewrites
   only the two hash constants in `scripts/tests/test_check_sizes_write_tree.py`.

**Which side wins when both sides recorded a budget for the same path.** The merged table is the
`--ours` side of the train's conflict resolution (the train's current HEAD table). A filtered
`--write` then lowers a row to the merged actual when the merged actual is lower. A merged actual
*above* the recorded budget is never written: it refuses. A new path's recorded row from the
_conflicting_ side is lost with the rest of `--ours`; the file still gets its scope ceiling as its
budget (the 349 unrecorded `>= 50` files at the tip are the same state) and `PINNED_WRITTEN_50`
still moves with it.

**Safety rule -- never raise on its own.** If any recorded `>= 50` row's merged actual line count
exceeds the budget the merged table records, this writer exits **2** naming each file and writes
nothing (neither the table nor the pin file): a then-legit raise is a hand decision for a
single-lander or pass-2 lane, never a train step. It also exits 2, writing nothing, when the
whole-tree dry run the pin test makes would refuse (an unrecorded new file over its ceiling with
no `scripts/size_debt_reasons.json` row, or a pin constant it cannot parse). Any write that fails
verification is rolled back — a `SystemExit` from `check_sizes.lines` (an unreadable measured
file) too: both files return to their original bytes and the exit is 2.

**What it cannot see.** It compares the tree to the table; there is no base ref in the re-derive,
so it cannot tell a new file from one of the pre-existing unrecorded files and never invents a
budget row for an unrecorded path. `scripts/tests/test_check_sizes_write_tree.py` is in
`rederive.DOC_PINS` / `land_train.DERIVED`, so a conflict on it resolves to `--ours` and this
writer re-pins its two hashes: hand edits a lane made in that file (new test functions, a comment)
are dropped by `--ours` -- a lane that changes budgets *and* edits that test belongs in a pass-2
lane or should put its test elsewhere. Exit: 0 green/unchanged · 1 drift (`--check`) · 2 refused.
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
import check_sizes_guard  # noqa: E402  # pyrefly: ignore[missing-import]
import check_sizes_paths  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

BUDGETS = "scripts/size_budgets.json"
TEST = "scripts/tests/test_check_sizes_write_tree.py"
WRITER = "scripts/check_sizes.py"
REASONS = "scripts/size_debt_reasons.json"
ROWS_PIN = re.compile(r'^(PINNED_ROWS_50 = ")([0-9a-f]{64})(")$', re.M)
WRITTEN_PIN = re.compile(r'^(PINNED_WRITTEN_50 = ")([0-9a-f]{64})(")$', re.M)

REFUSED = 2


def names_50(rows: Mapping[str, int]) -> list[str]:
    """The sorted names at or above `SMALL_FILE_LINES`: both pins hash this one list shape."""
    return sorted(rel for rel, count in rows.items() if count >= check_sizes.SMALL_FILE_LINES)


def pin(names: Sequence[str]) -> str:
    """The pin format: sha256 of the newline-joined sorted names."""
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def pins_of(budgets: Mapping[str, int], files: Sequence[tuple[str, int, int]]) -> tuple[str, str]:
    """(PINNED_ROWS_50, PINNED_WRITTEN_50) from the recorded table and the measured tree files."""
    written = {rel: size for rel, size, _ceiling in files}
    return pin(names_50(budgets)), pin(names_50(written))


def _classify(
    budgets: Mapping[str, int], sizes: Mapping[str, int]
) -> tuple[list[str], list[str], list[tuple[str, int, int]]]:
    """(dropped rows, stale paths for filtered --write, raises as (path, recorded, actual))."""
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


def _post(
    budgets: Mapping[str, int],
    sizes: Mapping[str, int],
    dropped: Sequence[str],
    written: Sequence[str],
) -> dict[str, int]:
    """The table the filtered write produces: dropped rows gone, stale rows at their actual."""
    gone = set(dropped)
    table = {rel: count for rel, count in budgets.items() if rel not in gone}
    for rel in written:
        table[rel] = sizes[rel]
    return table


def _read_pins(text: str) -> tuple[str, str] | None:
    rows, written = ROWS_PIN.search(text), WRITTEN_PIN.search(text)
    return (rows.group(2), written.group(2)) if rows and written else None


def _rewrite_pins(text: str, rows: str, written: str) -> str:
    text = ROWS_PIN.sub(lambda m: f"{m.group(1)}{rows}{m.group(3)}", text, count=1)
    return WRITTEN_PIN.sub(lambda m: f"{m.group(1)}{written}{m.group(3)}", text, count=1)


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


def run(root: Path, write: bool) -> int:
    """Check or rewrite the budgets and both pins: 0 green/unchanged · 1 drift · 2 refused."""
    budgets_file, test_file = root / BUDGETS, root / TEST
    try:
        budgets = json.loads(budgets_file.read_text(encoding="utf-8"))
        test_text = test_file.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as exc:
        return _refuse(f"cannot read the budget table or the pin test: {exc}")
    old_pins = _read_pins(test_text)
    if old_pins is None:
        return _refuse(f"{TEST}: no PINNED_ROWS_50 / PINNED_WRITTEN_50 64-hex constant")
    files = check_sizes.tracked_files(root=root)
    sizes = {rel: size for rel, size, _ceiling in files}
    dropped, written, raised = _classify(budgets, sizes)
    if raised:
        for rel, recorded, actual in raised:
            print(
                f"size-pins: REFUSED — {rel}: merged {actual} lines exceeds the recorded budget "
                f"{recorded} — the train never raises (a single-lander or pass-2 lane records it)",
                file=sys.stderr,
            )
        return REFUSED
    post = _post(budgets, sizes, dropped, written)
    try:
        check_sizes_paths.refuse_dead_budget_keys(sizes, post)
        check_sizes_guard.refuse_raised_budgets(set(sizes), sizes, post)
        reasons_file = root / REASONS
        reasons = (
            json.loads(reasons_file.read_text(encoding="utf-8")) if reasons_file.is_file() else {}
        )
        check_sizes_guard.refuse_unreasoned_new_debt(set(sizes), files, post, reasons)
    except SystemExit as exc:
        return _refuse(str(exc))
    rows_pin, written_pin = pins_of(post, files)
    new_test = _rewrite_pins(test_text, rows_pin, written_pin)
    budgets_drift, pins_drift = post != budgets, new_test != test_text
    if not budgets_drift and not pins_drift:
        _say(f"{BUDGETS} and both >= {check_sizes.SMALL_FILE_LINES} pins match this tree")
        return 0
    if not write:
        for rel in dropped:
            _say(f"{BUDGETS}: {rel} names no measured >= 50 file — row dropped on --write")
        for rel in written:
            _say(
                f"{BUDGETS}: {rel} recorded {budgets[rel]} -> merged {sizes[rel]} lines "
                "(filtered --write)"
            )
        if pins_drift:
            _say(f"{TEST}: PINNED_ROWS_50 / PINNED_WRITTEN_50 drifted — run --write")
        return 1
    budgets_bytes, test_bytes = budgets_file.read_bytes(), test_file.read_bytes()
    try:
        if dropped:
            trimmed = {rel: count for rel, count in budgets.items() if rel not in set(dropped)}
            budgets_file.write_text(
                json.dumps(trimmed, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
        if written:
            ran = proc.run(
                [sys.executable, str(root / WRITER), "--write", *written],
                cwd=root,
                timeout=300,
            )
            if ran.code != 0:
                raise RuntimeError(
                    f"filtered check_sizes --write exited {ran.code}: "
                    f"{(ran.stderr or ran.stdout).strip()[-300:]}"
                )
        if pins_drift:
            test_file.write_text(new_test, encoding="utf-8")
        after = json.loads(budgets_file.read_text(encoding="utf-8"))
        after_files = check_sizes.tracked_files(root=root)
        after_sizes = {rel: size for rel, size, _ceiling in after_files}
        left = _classify(after, after_sizes)
        final = _read_pins(test_file.read_text(encoding="utf-8"))
        if left != ([], [], []) or after != post or final != pins_of(after, after_files):
            raise RuntimeError("the tree is not consistent after writing the budgets and pins")
    except (OSError, RuntimeError, json.JSONDecodeError, SystemExit) as exc:
        budgets_file.write_bytes(budgets_bytes)
        test_file.write_bytes(test_bytes)
        return _refuse(f"{_why(exc)} — original bytes restored")
    moved = [f"dropped {len(dropped)} stale row(s)"] if dropped else []
    moved += [f"lowered/re-recorded {len(written)} row(s)"] if written else []
    moved += ["re-pinned PINNED_ROWS_50 + PINNED_WRITTEN_50"] if pins_drift else []
    _say(f"updated {BUDGETS}: {'; '.join(moved) or 'pins only'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="exit 1 and name what drifted")
    mode.add_argument("--write", action="store_true", help="lower stale rows, re-pin both hashes")
    args = parser.parse_args(argv)
    return run(ROOT, write=args.write)


if __name__ == "__main__":
    raise SystemExit(main())
