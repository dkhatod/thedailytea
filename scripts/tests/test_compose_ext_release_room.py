"""Release Room front door: list, check, preview, bundle and data-only variants."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.page_plan import PagePlan  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402

RELEASE = PACKS / "release_room"


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def test_release_room_check_preview_day_refusal_and_bundle(tmp_path: Path) -> None:
    lines = compose_ext.list_packs()
    line = next(one for one in lines if one.startswith("release_room "))
    assert "kind=section" in line and "provides=section:release_room" in line
    findings, style = compose_ext_core.check_pack(RELEASE, root=REPO)
    assert findings == []
    assert style is not None and style.pack is not None
    base = compose_ext.preview(RELEASE)
    assert base["kind"] == "section" and base["desks"] == ["release_room"]
    for frame_id in ("a4", "phone"):
        row = base["frames"][frame_id]
        assert row["pages"] == 1
        assert row["section"]["form"] == "essay_lead"
        assert row["section"]["refused"] is False
        assert row["pack_pages"]
        assert all(
            one["slack_px"] >= 0
            and one["foot_px"] >= 0
            and one["air_px"] >= 0
            and one["hole_px"] >= 0
            for one in row["pack_pages"]
        )
        assert row["reasons"]["layout.form_chosen"] == 1
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(RELEASE, day="day-2026-11-29")
    assert raised.value.code == "day_unsupported"
    assert raised.value.exit_code == 2
    report = compose_ext.write_preview_bundle(RELEASE, tmp_path / "bundle")
    assert report["desks"] == ["release_room"]
    bundle = json.loads(Path(report["path"]).read_text())
    frames = {entry["frame"]["frame_id"]: entry for entry in bundle["frames"]}
    plan = PagePlan.model_validate(frames["a4"]["plan"])
    assert plan.pages[0].desk == "release_room"
    assert plan.pages[0].section == "release_room"


def test_release_room_preview_swaps_v2_reference_and_v3_form_by_data_alone(
    tmp_path: Path,
) -> None:
    target = tmp_path / "release_room"
    shutil.copytree(RELEASE, target)
    base = compose_ext.preview(RELEASE)
    _rewrite(
        target / "preview.json",
        lambda document: (
            document["input"]["constraints"].update(
                {"assignments": ["release_graduation"], "featured_source": "release_graduation"}
            ),
            document["input"]["intent"].update({"emphasis": "stylized"}),
        ),
    )
    changed = compose_ext.preview(target)
    assert changed["frames"]["a4"]["section"]["form"] == "plate_hero"
    assert changed["frames"]["phone"]["section"]["form"] == "plate_hero"
    assert (
        changed["frames"]["a4"]["pack_pages"][0]["slack_px"]
        != base["frames"]["a4"]["pack_pages"][0]["slack_px"]
    )
