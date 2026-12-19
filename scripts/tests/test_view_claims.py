"""`make view ARGS=claims`: the claim register's page and its rows, byte-identical.

`claims` folds `harness/bin/claims.py` alone -- its tracked `claims.jsonl` register. The lane
ledger `scripts/lanes.py` serves is a second, clone-shared store outside the root
(`<git-common-dir>/tea-lanes`, or `$TDTOBS_LANES_DIR`), so this view does not read it; `make lanes`
stays that half's page. `--full` is claims' listing page byte for byte and carries claims' exit
code in every mode (brief, full, json, map); `--json` is one row per prediction in `claims.jsonl`
with its verdict.
The red probe copies `claims.jsonl` into a temp root, corrupts it, and compares the view's exit in
all four modes with `harness/bin/claims.py --file <tmp>/claims.jsonl`'s own exit -- no mock, no
write to the tracked register.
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
CLAIMS_TOOL = "harness/bin/claims.py"
REGISTER = "claims.jsonl"


def _run(script: str, *args: str) -> proc.Ran:
    return proc.run([sys.executable, script, *args], cwd=ROOT, timeout=60)


def test_claims_view_is_registered() -> None:
    """Red-before: the view must be a row of VIEWS, or every assertion below is unreachable."""
    assert "claims" in view.BY_NAME
    assert view.BY_NAME["claims"].reads == (REGISTER,)


def test_claims_full_is_the_claims_page_byte_for_byte() -> None:
    """`make view ARGS='claims --full'` is `harness/bin/claims.py`'s page and exit code."""
    got, want = _run("scripts/view.py", "claims", "--full"), _run(CLAIMS_TOOL)
    assert got.stdout == want.stdout
    assert got.code == want.code == 0, (got.stderr, want.stderr)


def test_claims_brief_is_the_resolved_line_and_map_is_full() -> None:
    """Brief is the resolved line (≤ 512 B), and `--map` is the `--full` alias, same exit code."""
    brief = _run("scripts/view.py", "claims", "--brief")
    full = _run("scripts/view.py", "claims", "--full")
    as_map = _run("scripts/view.py", "claims", "--map")
    want = _run(CLAIMS_TOOL)
    assert brief.code == full.code == as_map.code == 0
    assert brief.stdout == want.stdout.splitlines()[0] + "\n"
    assert len(brief.stdout.encode("utf-8")) <= view.BRIEF_BUDGET_BYTES
    assert as_map.stdout == full.stdout


def test_claims_page_size_is_pinned_and_a_drift_reds(monkeypatch: pytest.MonkeyPatch) -> None:
    """The full page is pinned to its first measured bytes; a one-space drift leaves the pin."""
    pinned = view.BY_NAME["claims"].full_budget_bytes
    clean = view._claims_full()
    assert clean.code == 0
    assert len(clean.text.encode("utf-8")) == pinned
    real = view._claims_tool

    def drifted_tool(root: Path = view.ROOT) -> tuple[int, str]:
        code, text = real(root)
        return code, text + " "

    monkeypatch.setattr(view, "_claims_tool", drifted_tool)
    drifted = view._claims_full()
    assert len(drifted.text.encode("utf-8")) != pinned, (
        "a drifted page must not equal the pinned bytes, or the pin proves nothing"
    )


def test_claims_json_rows_are_one_per_prediction_in_the_register() -> None:
    """`--json` is one row per prediction, keys stable, no duplicate ids, exit as the tool's."""
    ran = _run("scripts/view.py", "claims", "--json")
    want = _run(CLAIMS_TOOL)
    assert ran.code == want.code == 0, ran.stderr
    rows = [json.loads(line) for line in ran.stdout.splitlines()]
    predictions, _judgements, _broken = view._claims_owner().load(ROOT / REGISTER)
    assert len(rows) == len(predictions) == len(view.BY_NAME["claims"].query())
    assert len(rows) == len({str(row["id"]) for row in rows}), "duplicate rows"
    for row in rows:
        assert {"kind", "id", "lane", "confidence", "verdict", "resolved"} <= set(row)
    assert any(row["resolved"] is True for row in rows)


def test_a_real_corrupt_register_gives_the_claims_view_the_claims_exit_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A corrupt register in a temp copy reds claims; the view exits with claims' own code."""
    target = tmp_path / REGISTER
    target.write_text('{"broken": ', encoding="utf-8")
    want = _run(CLAIMS_TOOL, "--file", str(target))
    got: dict[str, int] = {}
    printed: dict[str, str] = {}
    for mode, flags in MODES:
        got[mode] = view.main(["claims", *flags], root=tmp_path)
        printed[mode] = capsys.readouterr().out
    assert want.code == 2, "a corrupt register must red claims, or this parity proves nothing"
    assert set(got.values()) == {want.code}, f"view dropped claims' exit {want.code}: {got}"
    assert printed["brief"] == printed["full"] == printed["map"] == want.stdout, (
        "a corrupt register prints claims' own line, not a silent refusal"
    )
    assert printed["json"] == "", "rows from a corrupt register are a refusal, never empty JSONL"


def test_missing_claims_store_refuses_in_a_temp_copy_root(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A root with no register refuses with exit 2, naming the store and printing nothing."""
    code = view.main(["claims"], root=tmp_path)
    out = capsys.readouterr()
    assert code == 2 and out.out == ""
    assert REGISTER in out.err and "nothing to read" in out.err
