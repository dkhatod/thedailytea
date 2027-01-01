"""A frame row with no grid row refuses with its code, allowed ids and fix."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.curated.contracts.tokens import TokenError, TokenSheet

SHEET = Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/tokens.json"


def test_a_frame_with_no_grid_row_refuses_naming_code_fix_and_allowed_frames() -> None:
    sheet = TokenSheet.load(SHEET)
    with pytest.raises(TokenError) as raised:
        sheet.apply({"frames": [{"frame_id": "tabloid"}]})
    assert raised.value.code == "frame_grid_missing"
    assert "tabloid" in str(raised.value)
    assert raised.value.fix is not None and "grid.tabloid" in raised.value.fix
    assert "a4" in raised.value.fix and "phone" in raised.value.fix
