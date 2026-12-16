"""`--write` must not launder a NEW file over its ceiling as named debt without a reason.

The `evidence` scope + named-debt rule let `--write` record a new 929-line `evidence/*.py` at its
own size with nothing named: a red gate turned green by one command. Now a new file above its
scope ceiling is recorded only when `scripts/size_debt_reasons.json` (beside `size_budgets.json`)
names why; without a reason `--write` refuses and writes nothing. Existing rows keep their reason
(`evidence/projection/census.py` 929) and are not refused.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS

NO_CLAIM = "no claim was made in this checkout"
REASONS = "size_debt_reasons.json"


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository wired in as the script's root, with no recorded budgets."""
    repo = tmp_path / "repo"
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir()
    done = proc.run(("git", "-c", "user.email=t@t", "-c", "user.name=t", "init", "-q"), cwd=repo)
    assert done.ok, done.output
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    monkeypatch.setattr(check_sizes, "ledger_base", lambda: (None, NO_CLAIM))
    return repo


def write(repo: Path, rel: str, count: int) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{index} = {index}\n" for index in range(count)))


def name_reason(repo: Path, rel: str, reason: str) -> None:
    (repo / "scripts" / REASONS).write_text(json.dumps({rel: reason}), encoding="utf-8")


def test_write_refuses_a_new_file_over_its_ceiling_with_no_named_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Red before: a new 929-line `evidence/*.py` used to be recorded as debt in silence."""
    repo = make_repo(tmp_path, monkeypatch)
    rel = "evidence/projection/new_census.py"
    write(repo, rel, 929)
    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--write", rel])
    assert exit_info.value.code != 0
    assert f"{rel}: 929 lines, over ceiling 700, no reason named" in capsys.readouterr().err
    assert "size_debt_reasons.json" in str(exit_info.value)
    assert not check_sizes.BUDGETS.exists()  # nothing was laundered into the table

    # The whole-tree form refuses the same new file too.
    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--write"])
    assert exit_info.value.code != 0
    assert not check_sizes.BUDGETS.exists()


def test_write_records_the_new_over_ceiling_file_once_its_reason_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Green after: the same file, same size, with the reason named beside the row."""
    repo = make_repo(tmp_path, monkeypatch)
    rel = "evidence/projection/new_census.py"
    write(repo, rel, 929)
    name_reason(repo, rel, "a hand map too large to split tonight; split it when it next grows")
    assert check_sizes.main(["--write", rel]) == 0
    assert json.loads(check_sizes.BUDGETS.read_text()) == {rel: 929}


def test_a_new_file_under_its_ceiling_needs_no_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only debt over the ceiling needs naming; a file that fits records as it always did."""
    repo = make_repo(tmp_path, monkeypatch)
    rel = "backend/tests/small.py"
    write(repo, rel, 120)
    assert check_sizes.main(["--write", rel]) == 0
    assert json.loads(check_sizes.BUDGETS.read_text()) == {rel: 120}


def test_the_real_census_row_carries_its_written_reason() -> None:
    """Existing named debt keeps its reason: `evidence/projection/census.py` 929."""
    reasons = json.loads((SCRIPTS / REASONS).read_text(encoding="utf-8"))
    assert "CLASSES map" in reasons["evidence/projection/census.py"]


def test_every_written_reason_names_a_file_currently_over_its_ceiling() -> None:
    """A stale or renamed path may not park a permanent silent exemption."""
    reasons = json.loads((SCRIPTS / REASONS).read_text(encoding="utf-8"))
    over = {rel for rel, size, ceiling in check_sizes.tracked_files() if size > ceiling}
    stale = sorted(set(reasons) - over)
    assert not stale, (
        f"scripts/{REASONS} names {stale} which no longer name an in-scope file over its "
        "ceiling; remove the stale key or fix the path"
    )
