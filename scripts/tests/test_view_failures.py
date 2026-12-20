"""`make view ARGS=failures`: the escapes page and the reds ledger rows, byte-identical.

`failures` folds `scripts/escapes.py` and the `evidence/reds.jsonl` ledger it reads with
`scripts/reviews.py`: `--full` is escapes' page byte for byte and carries escapes' exit code in
every mode (brief, full, json, map); `--json` is one row per reds defect in the window. The red
probe copies the two ledgers into a temp root, corrupts one, and compares the view's exit in all
four modes with `escapes.py --root`'s own exit -- no mock, no write to the tracked ledgers.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import cast

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import escapes  # noqa: E402  # pyrefly: ignore[missing-import]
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


_RECORDER = """
import atexit, json, os, runpy, sys
out = os.environ["TD_VIEW_IMPORT_PROBE"]
def dump():
    names = sorted({name.partition(".")[0] for name in sys.modules})
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(names, fh)
atexit.register(dump)
script = sys.argv[1]
sys.path[0] = os.path.dirname(os.path.abspath(script))
sys.argv = [script, *sys.argv[2:]]
runpy.run_path(script, run_name="__main__")
"""


def _recorded_run(
    probe: Path, script: str, *args: str, cwd: Path = ROOT
) -> tuple[proc.Ran, list[str]]:
    env = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    env["TD_VIEW_IMPORT_PROBE"] = str(probe)
    ran = proc.run(
        [sys.executable, "-B", "-c", _RECORDER, script, *args], cwd=cwd, env=env, timeout=180
    )
    assert probe.is_file(), (ran.code, ran.stdout, ran.stderr, "the import recorder wrote no names")
    return ran, cast(list[str], json.loads(probe.read_text(encoding="utf-8")))


def _defect(ident: str, existed: bool | None) -> escapes.Defect:
    return escapes.Defect(
        id=ident,
        source="red",
        opened="2020-01-02",
        entered="abc1234",
        guard=escapes.Guard(kind="test", ref="scripts/tests/test_view_failures.py", test="test_x"),
        existed=existed,
        gap="" if existed is not None else "no gate",
    )


def _answer(*defects: escapes.Defect) -> escapes.Answer:
    return escapes.Answer(
        root=ROOT,
        sha="",
        dirty=False,
        since="2020-01-01",
        until="2020-01-08",
        days=7,
        defects=list(defects),
    )


def test_failures_full_is_escapes_page_byte_for_byte(tmp_path: Path) -> None:
    """`make view ARGS='failures --full'` is `scripts/escapes.py`'s page and exit code."""
    got, loaded = _recorded_run(tmp_path / "failures.json", "scripts/view.py", "failures", "--full")
    want = _run("scripts/escapes.py")
    assert "escapes" in loaded
    assert got.stdout == want.stdout
    assert got.code == want.code == 0, (got.stderr, want.stderr)


def test_failures_brief_is_the_rate_line_and_map_is_full() -> None:
    """Brief is the rate line (≤ 512 B), and `--map` is the `--full` alias, same exit code."""
    brief = _run("scripts/view.py", "failures", "--brief")
    full = _run("scripts/view.py", "failures", "--full")
    as_map = _run("scripts/view.py", "failures", "--map")
    assert brief.code == full.code == as_map.code == 0
    answer = escapes.read()
    assert answer is not None
    assert brief.stdout == escapes.rate_line(answer) + "\n"
    assert len(brief.stdout.encode("utf-8")) <= view.BRIEF_BUDGET_BYTES
    assert as_map.stdout == full.stdout


def test_failures_page_size_is_pinned_and_a_drift_reds(monkeypatch: pytest.MonkeyPatch) -> None:
    """The full page is pinned to its first measured bytes; a one-line drift leaves the budget."""
    pinned = view.BY_NAME["failures"].full_budget_bytes
    answer = escapes.read()
    assert answer is not None
    clean = view._failures_full()
    assert clean.code == 0
    # The page prints ` (clean)` on a clean tree and ` (dirty tree)` on a lane's dirty one: 5 B.
    expected = pinned if not answer.dirty else pinned + len(" (dirty tree)") - len(" (clean)")
    assert len(clean.text.encode("utf-8")) == expected
    monkeypatch.setattr(escapes, "render", lambda a: escapes.rate_line(a))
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
    answer = escapes.read()
    assert answer is not None
    assert len(rows) == len(answer.defects) == len(view.BY_NAME["failures"].query())
    assert len(rows) == len({str(row["id"]) for row in rows}), "duplicate rows"
    for row in rows:
        assert {"kind", "id", "source", "escape", "existed", "guard", "gap"} <= set(row)
    assert any(row["escape"] is True for row in rows)


def test_failures_json_reads_once_and_keeps_verdict_with_printed_rows(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[Path] = []
    queue = [_answer(_defect("first", True)), _answer(_defect("second", None))]

    def next_answer(root: Path = ROOT) -> escapes.Answer:
        calls.append(root)
        return queue.pop(0)

    monkeypatch.setattr(escapes, "read", next_answer)
    assert view.main(["failures", "--json"]) == 0
    out = capsys.readouterr()
    assert len(calls) == 1
    assert [json.loads(line)["id"] for line in out.out.splitlines()] == ["first"]
    assert out.err == ""
    calls.clear()
    queue[:] = [_answer(_defect("third", True)), _answer()]
    assert view.main(["failures", "--json"]) == 0
    out = capsys.readouterr()
    assert len(calls) == 1
    assert [json.loads(line)["id"] for line in out.out.splitlines()] == ["third"]
    assert out.err == ""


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
