"""`make view ARGS=failures`: the escapes page and the reds ledger rows, byte-identical.

`failures` folds `scripts/escapes.py` and the `evidence/reds.jsonl` ledger it reads with
`scripts/reviews.py`: `--full` is escapes' page byte for byte and carries escapes' exit code in
every mode (brief, full, json, map); `--json` is one row per reds defect in the window. The red
probe copies the two ledgers into a temp root, corrupts one, and compares the view's exit in all
four modes with `escapes.py --root`'s own exit -- no mock, no write to the tracked ledgers.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import view  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

MODES = (
    ("brief", ()),
    ("full", ("--full",)),
    ("json", ("--json",)),
    ("map", ("--map",)),
)
LEDGERS = ("evidence/reds.jsonl", "evidence/reviews.jsonl")


def _run(script: str, *args: str) -> proc.Ran:
    return proc.run([sys.executable, script, *args], cwd=ROOT, timeout=60)


def test_failures_full_is_escapes_page_byte_for_byte() -> None:
    """`make view ARGS='failures --full'` is `scripts/escapes.py`'s page and exit code."""
    got, want = _run("scripts/view.py", "failures", "--full"), _run("scripts/escapes.py")
    assert got.stdout == want.stdout
    assert got.code == want.code == 0, (got.stderr, want.stderr)


def test_failures_brief_is_the_rate_line_and_map_is_full() -> None:
    """Brief is the rate line (≤ 512 B), and `--map` is the `--full` alias, same exit code."""
    brief = _run("scripts/view.py", "failures", "--brief")
    full = _run("scripts/view.py", "failures", "--full")
    as_map = _run("scripts/view.py", "failures", "--map")
    assert brief.code == full.code == as_map.code == 0
    answer = view.escapes.read()
    assert answer is not None
    assert brief.stdout == view.escapes.rate_line(answer) + "\n"
    assert len(brief.stdout.encode("utf-8")) <= view.BRIEF_BUDGET_BYTES
    assert as_map.stdout == full.stdout


def test_failures_page_size_is_pinned_and_a_drift_reds(monkeypatch: pytest.MonkeyPatch) -> None:
    """The full page is pinned to its first measured bytes; a one-line drift leaves the budget."""
    pinned = view.BY_NAME["failures"].full_budget_bytes
    answer = view.escapes.read()
    assert answer is not None
    clean = view._failures_full()
    assert clean.code == 0
    # The page prints ` (clean)` on a clean tree and ` (dirty tree)` on a lane's dirty one: 5 B.
    expected = pinned if not answer.dirty else pinned + len(" (dirty tree)") - len(" (clean)")
    assert len(clean.text.encode("utf-8")) == expected
    monkeypatch.setattr(view.escapes, "render", lambda a: view.escapes.rate_line(a))
    drifted = view._failures_full()
    assert len(drifted.text.encode("utf-8")) != pinned, (
        "a drifted page must not equal the pinned bytes, or the pin proves nothing"
    )


def test_failures_json_rows_are_one_per_reds_defect_in_window() -> None:
    """`--json` is one row per reds defect the escapes window covers, keys stable, no duplicates."""
    ran = _run("scripts/view.py", "failures", "--json")
    want = _run("scripts/escapes.py")
    assert ran.code == want.code == 0, ran.stderr
    rows = [json.loads(line) for line in ran.stdout.splitlines()]
    answer = view.escapes.read()
    assert answer is not None
    assert len(rows) == len(answer.defects) == len(view.BY_NAME["failures"].query())
    assert len(rows) == len({str(row["id"]) for row in rows}), "duplicate rows"
    for row in rows:
        assert {"kind", "id", "source", "escape", "existed", "guard", "gap"} <= set(row)
    assert any(row["escape"] is True for row in rows)


@pytest.mark.parametrize("corrupt", LEDGERS)
def test_a_real_corrupt_ledger_gives_the_failures_view_escapes_exit_code(
    corrupt: str, tmp_path: Path
) -> None:
    """A corrupt ledger in a temp copy reds escapes; the view exits with escapes' code."""
    for rel in LEDGERS:
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        source = ROOT / rel
        if rel == corrupt:
            target.write_text('{"broken": ', encoding="utf-8")
        else:
            target.write_bytes(source.read_bytes())
    want = _run("scripts/escapes.py", "--root", str(tmp_path)).code
    got = {mode: view.main(["failures", *flags], root=tmp_path) for mode, flags in MODES}
    assert want == 2, "a corrupt ledger must red escapes, or this parity proves nothing"
    assert set(got.values()) == {want}, f"view dropped escapes' exit {want}: {got}"


def test_missing_failures_store_refuses_in_a_temp_copy_root(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A root with no ledgers refuses with exit 2, naming the missing store and printing nothing."""
    code = view.main(["failures"], root=tmp_path)
    out = capsys.readouterr()
    assert code == 2 and out.out == ""
    assert "evidence/reds.jsonl" in out.err and "nothing to read" in out.err
