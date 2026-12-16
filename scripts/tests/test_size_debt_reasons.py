"""A written size-debt reason must name a file still over its ceiling today.

`scripts/size_debt_reasons.json` exempts a new over-ceiling file from the `--write` refusal; a
stale or renamed key would otherwise park a permanent silent exemption. Scope and ceilings stay
owned by `check_sizes.tracked_files()`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]

REASONS = "size_debt_reasons.json"


def test_every_written_reason_names_a_file_currently_over_its_ceiling() -> None:
    reasons = json.loads((SCRIPTS / REASONS).read_text(encoding="utf-8"))
    over = {rel for rel, size, ceiling in check_sizes.tracked_files() if size > ceiling}
    stale = sorted(set(reasons) - over)
    assert not stale, (
        f"scripts/{REASONS} names {stale} which no longer name an in-scope file over its "
        "ceiling; remove the stale key or fix the path"
    )
