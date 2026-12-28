"""The essays desk pack previews a4 and phone with measured space and reasons."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402

ESSAYS = PACKS / "essays"


def test_preview_essays_composes_a4_and_phone_with_measured_space_and_reasons() -> None:
    result = compose_ext.preview(ESSAYS)
    assert result["pack"] == "essays"
    assert result["version"] == "1.0.0"
    assert result["schema_version"] == SCHEMA_VERSION
    assert len(result["digest"]) == 64
    assert set(result["frames"]) == {"a4", "phone"}
    for row in result["frames"].values():
        assert row["pages"] > 0
        assert row["desks"]["essays"]
        assert row["slack_px"]["min"] is not None
        assert row["slack_px"]["median"] is not None
        assert row["slack_px"]["max"] is not None
        assert len(row["foot_px"]) == row["pages"]
        assert row["reasons"]
        assert row["critic"] is not None
    assert result["timings"]["compose"] > 0
