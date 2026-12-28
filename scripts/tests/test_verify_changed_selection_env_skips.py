"""Real selected runs whose skip reason needs an env var or installed dependency."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.tests import test_verify_changed_selection as owner  # noqa: E402


@pytest.mark.parametrize(
    ("source", "expected_code", "named", "counts"),
    [
        (
            owner.DB_SKIP_PROBE,
            2,
            ("NOT MEASURED", "TEST_DATABASE_URL"),
            "1 passed, 0 failed, 1 skipped",
        ),
        (
            owner.DEPENDENCY_PROBE,
            2,
            ("NOT MEASURED", "subject model"),
            "1 passed, 0 failed, 1 skipped",
        ),
    ],
    ids=("db-skip", "dependency-skip"),
)
def test_a_skipped_selected_file_is_in_the_receipt_and_missing_env_is_not_green(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    source: str,
    expected_code: int,
    named: tuple[str, ...],
    counts: str,
) -> None:
    owner.install_defaults(monkeypatch)
    owner.assert_case_skipped_selected_file_is_in_the_receipt_and_missing_env_is_not_green(
        tmp_path, monkeypatch, capsys, source, expected_code, named, counts
    )
