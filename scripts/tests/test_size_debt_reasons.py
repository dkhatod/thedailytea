"""A written size reason must name an in-scope file, and every over-ceiling row has one.

`scripts/size_debt_reasons.json` exempts an over-ceiling row from the `--write` refusal and records
the reason for a justified raise within the ceiling. A stale or renamed key would otherwise park a
permanent silent exemption, and an unreasoned over-ceiling row would remain unnamed debt. Scope and
ceilings stay owned by `check_sizes.tracked_files()`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]

REASONS = "size_debt_reasons.json"


def test_every_reason_names_an_in_scope_file_with_a_non_empty_string() -> None:
    reasons = json.loads((SCRIPTS / REASONS).read_text(encoding="utf-8"))
    scoped = {rel for rel, _size, _ceiling in check_sizes.tracked_files()}
    assert all(isinstance(reason, str) and reason.strip() for reason in reasons.values())
    stale = sorted(set(reasons) - scoped)
    assert not stale, (
        f"scripts/{REASONS} names {stale} which name no in-scope file; remove the stale key "
        "or fix the path"
    )


def test_every_recorded_row_over_its_ceiling_has_a_written_reason() -> None:
    reasons = json.loads((SCRIPTS / REASONS).read_text(encoding="utf-8"))
    budgets = json.loads((SCRIPTS / "size_budgets.json").read_text(encoding="utf-8"))
    over = {
        rel for rel, _size, ceiling in check_sizes.tracked_files() if budgets.get(rel, 0) > ceiling
    }
    missing = sorted(rel for rel in over if not str(reasons.get(rel, "")).strip())
    assert missing == [], f"scripts/{REASONS} has no written reason for over-ceiling rows {missing}"
