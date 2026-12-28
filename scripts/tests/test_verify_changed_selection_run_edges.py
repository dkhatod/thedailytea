"""Real selected and fallback runs: single-file skip, partial skip and inner verify-fast join."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.tests import test_verify_changed_selection as owner  # noqa: E402


def test_a_single_all_skipped_db_file_surfaces_the_named_not_measured_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    owner.install_defaults(monkeypatch)
    owner.assert_case_single_all_skipped_db_file_surfaces_the_named_not_measured_sentence(
        tmp_path, monkeypatch, capsys
    )


def test_a_partial_env_skip_with_a_passing_test_is_still_not_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    owner.install_defaults(monkeypatch)
    owner.assert_case_partial_env_skip_with_a_passing_test_is_still_not_green(
        tmp_path, monkeypatch, capsys
    )


def test_a_fallback_run_joins_the_inner_verify_fast_test_bearing_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner.install_defaults(monkeypatch)
    owner.assert_case_fallback_run_joins_the_inner_verify_fast_test_bearing_run(
        tmp_path, monkeypatch
    )
