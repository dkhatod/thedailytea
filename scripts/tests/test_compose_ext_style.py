"""Style pack front door: recipe, scaffold, check, preview, bundle and invalid refusals."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.contracts.page_plan import PagePlan  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402

EVENING = PACKS / "evening_paper"


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def _copy_evening(tmp_path: Path, case: str) -> Path:
    target = tmp_path / case / "evening_paper"
    target.parent.mkdir(parents=True)
    shutil.copytree(EVENING, target)
    return target


def test_new_style_scaffolds_a_valid_style_pack_with_tokens(tmp_path: Path) -> None:
    target = compose_ext_core.scaffold(
        "style", "plain_style", directory=tmp_path, name="Plain Style", owner="Edition/Compiler"
    )
    assert sorted(path.name for path in target.iterdir()) == [
        "README.md",
        "pack.json",
        "preview.json",
        "tokens.json",
    ]
    manifest = json.loads((target / "pack.json").read_text())
    assert manifest["kind"] == "style"
    assert manifest["rows"] == ["tokens.json"]
    assert manifest["provides"] == ["style:plain_style"]
    assert manifest["requires"] == [f"style:magazine@{SCHEMA_VERSION}"]
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == []
    assert style is not None and style.pack is not None
    assert style.pack.id == "plain_style"
    result = compose_ext.preview(target)
    assert result["kind"] == "style"
    assert result["style_pack"] is True
    assert result["desks"] == []
    comparison = result["comparison"]
    assert comparison["base_style"] == "magazine"
    assert any(one["path"].startswith("looks") for one in comparison["changed"])
    for frame in ("a4", "phone"):
        row = result["frames"][frame]
        assert row["pages"] > 0
        assert len(row["pack_pages"]) == row["pages"]
        frame_comparison = comparison["frames"][frame]
        assert frame_comparison["house"]["pages"] > 0
        assert frame_comparison["pack"]["pages"] == row["pages"]
        assert set(frame_comparison["delta"]) == {
            "pages",
            "slack_px_median",
            "foot_px_min",
            "air_px",
            "hole_px",
        }
    first = compose_ext_core.render_recipe("plain_style", name="Plain Style", kind="style")
    second = compose_ext_core.render_recipe("plain_style", name="Plain Style", kind="style")
    assert first == second
    assert sorted(first) == ["README.md", "pack.json", "preview.json", "tokens.json"]


def test_evening_style_pack_checks_clean_and_previews_house_comparison() -> None:
    findings, style = compose_ext_core.check_pack(EVENING, root=REPO)
    assert findings == []
    assert style is not None and style.pack is not None
    assert (style.pack.id, style.pack.version) == ("evening_paper", "1.0.0")
    result = compose_ext.preview(EVENING)
    assert result["pack"] == "evening_paper"
    assert result["kind"] == "style"
    assert result["style_pack"] is True
    assert result["desks"] == []
    comparison = result["comparison"]
    assert comparison["base_style"] == "magazine"
    paths = [one["path"] for one in comparison["changed"]]
    assert any(path.startswith("looks") for path in paths)
    assert any(path.startswith("types.body") for path in paths)
    assert any(path.startswith("tokens.spacing_px") for path in paths)
    deltas: list[dict[str, float | int | None]] = []
    for frame in ("a4", "phone"):
        row = result["frames"][frame]
        assert row["pages"] > 0
        assert len(row["pack_pages"]) == row["pages"]
        assert any(one["desk"] for one in row["pack_pages"])
        assert all(
            one["slack_px"] >= 0
            and one["foot_px"] >= 0
            and one["air_px"] >= 0
            and one["hole_px"] >= 0
            for one in row["pack_pages"]
        )
        frame_comparison = comparison["frames"][frame]
        assert frame_comparison["house"]["pages"] > 0
        assert frame_comparison["pack"]["pages"] == row["pages"]
        deltas.append(frame_comparison["delta"])
    assert any(value not in (0, None) for delta in deltas for value in delta.values())


def test_style_pack_invalid_tokens_capabilities_and_restated_rows_refuse_with_fixes(
    tmp_path: Path,
) -> None:
    unknown = _copy_evening(tmp_path, "unknown")
    _rewrite(
        unknown / "tokens.json",
        lambda document: document.update(colour={"teal": "#000000"}),
    )
    findings, style = compose_ext_core.check_pack(unknown, root=REPO)
    assert style is None
    assert any(
        one.code == "token_override_unknown"
        and "tokens.json" in one.message
        and "colour" in one.fix
        for one in findings
    )
    bad_colour = _copy_evening(tmp_path, "bad_colour")
    _rewrite(
        bad_colour / "tokens.json",
        lambda document: document.update(colour={"ink": "red"}),
    )
    findings, style = compose_ext_core.check_pack(bad_colour, root=REPO)
    assert style is None
    assert any(
        one.code == "token_override_shape" and "#rrggbb" in one.message and one.fix
        for one in findings
    )
    refused = _copy_evening(tmp_path, "refused")
    _rewrite(
        refused / "tokens.json",
        lambda document: document.update(rule={"hair": 0.1}),
    )
    findings, style = compose_ext_core.check_pack(refused, root=REPO)
    assert style is None
    assert any(
        one.code == "token_override_refused" and "colour, type and space" in one.message and one.fix
        for one in findings
    )
    missing = _copy_evening(tmp_path, "missing_tokens")
    _rewrite(missing / "pack.json", lambda document: document.update(rows=["preview.json"]))
    findings, style = compose_ext_core.check_pack(missing, root=REPO)
    assert style is None
    assert any(one.code == "style_tokens_missing" and "tokens.json" in one.fix for one in findings)
    capability = _copy_evening(tmp_path, "capability")
    _rewrite(
        capability / "pack.json",
        lambda document: document.update(provides=["desk:evening_paper"]),
    )
    findings, style = compose_ext_core.check_pack(capability, root=REPO)
    assert style is None
    assert any(
        one.code == "capability_unknown" and "style:evening_paper" in one.fix for one in findings
    )
    restated = _copy_evening(tmp_path, "restated")
    shutil.copy(PACKS.parent / "styles" / "magazine" / "desks.json", restated / "desks.json")
    _rewrite(
        restated / "pack.json",
        lambda document: document.update(rows=["tokens.json", "desks.json"]),
    )
    findings, style = compose_ext_core.check_pack(restated, root=REPO)
    assert style is None
    assert any(
        one.code == "row_restates_base" and "formats" in one.message and one.fix for one in findings
    )


def test_style_pack_bundle_and_geometry_judge_cover_every_page_and_refuse_unfit(
    tmp_path: Path,
) -> None:
    out = tmp_path / "stations"
    report = compose_ext.write_preview_bundle(EVENING, out)
    assert report["digest"]
    assert set(report["frames"]) == {"a4", "phone"}
    result = compose_ext.preview(EVENING)
    for frame, numbers in report["frames"].items():
        assert numbers
        plan = json.loads((out / f"{report['name']}-{frame}.json").read_text(encoding="utf-8"))
        PagePlan.model_validate(plan)
        assert [page["n"] for page in plan["pages"]] == numbers
        assert len(numbers) == result["frames"][frame]["pages"]
    rendered = {
        frame: {
            "frame": frame,
            "error": None,
            "uncached": 0,
            "pages": [{"n": n, "broken": 0, "missingFrames": 0} for n in numbers],
        }
        for frame, numbers in report["frames"].items()
    }
    assert compose_ext.geometry_judge(result, rendered) == []
    unfit = json.loads(json.dumps(result))
    unfit["frames"]["a4"]["pack_pages"][0]["slack_px"] = -2.0
    assert "pack_page_unfit" in {one.code for one in compose_ext.geometry_judge(unfit)}
    missing = {
        frame: {"frame": frame, "error": None, "uncached": 0, "pages": []}
        for frame in report["frames"]
    }
    assert "render_page_missing" in {
        one.code for one in compose_ext.geometry_judge(result, missing)
    }
    empty = json.loads(json.dumps(result))
    for row in empty["frames"].values():
        row["pack_pages"] = []
    assert "pack_frame_absent" in {one.code for one in compose_ext.geometry_judge(empty)}
