"""The minimal one-frame fixture shared by the curated style tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from app.curated.contracts.style import Frame, Style
from app.curated.style_packs import STYLES
from app.services.curated_frozen import frozen_style

SHEET = STYLES / "magazine" / "tokens.json"


def minimal_frame() -> Frame:
    return Frame(
        frame_id="a4",
        width_px=794,
        height_px=1123,
        margin_left_px=74,
        margin_right_px=74,
        margin_top_px=136,
        margin_bottom_px=75,
        columns_px=[306, 306],
        gutter_px=34,
        line_px=24,
        min_width_px=0,
    )


def frozen_frames(style: Style) -> list[dict[str, object]]:
    return cast(list[dict[str, object]], frozen_style(style)["frames"])


def duplicate_sheet(tmp_path: Path, mutate) -> Path:
    raw = json.loads(SHEET.read_text())
    mutate(raw)
    path = tmp_path / "tokens.json"
    path.write_text(json.dumps(raw))
    return path
