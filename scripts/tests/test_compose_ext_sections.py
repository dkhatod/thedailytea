"""Composition pack front door for procedural section packs: list, check, preview, bundle."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_preview  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_section  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.page_plan import PagePlan  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402

RECORD = PACKS / "record_room"
NIGHT = PACKS / "night_out"


def _copy_pack(tmp_path: Path, source: Path, name: str | None = None) -> Path:
    target = tmp_path / (name or source.name)
    shutil.copytree(source, target)
    return target


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def test_section_packs_list_check_and_preview_through_the_front_door() -> None:
    lines = compose_ext.list_packs()
    record_line = next(line for line in lines if line.startswith("record_room "))
    night_line = next(line for line in lines if line.startswith("night_out "))
    assert "kind=section" in record_line and "provides=section:record_room" in record_line
    assert "kind=section" in night_line and "provides=section:night_out" in night_line
    for pack in (RECORD, NIGHT):
        findings, style = compose_ext_core.check_pack(pack, root=REPO)
        assert findings == []
        assert style is not None and style.pack is not None
    record = compose_ext.preview(RECORD)
    night = compose_ext.preview(NIGHT)
    assert record["kind"] == "section" and night["kind"] == "section"
    assert record["desks"] == ["record_room"] and night["desks"] == ["night_out"]
    assert record["digest"] != night["digest"]
    for result, form in ((record, "plate_hero"), (night, "essay_lead")):
        for frame_id in ("a4", "phone"):
            row = result["frames"][frame_id]
            assert row["pages"] == 1
            assert row["section"]["form"] == form
            assert row["section"]["refused"] is False
            assert row["pack_pages"]
            for one in row["pack_pages"]:
                assert one["desk"] == result["desks"][0]
                for field in ("slack_px", "foot_px", "air_px", "hole_px"):
                    assert one[field] >= 0
            assert row["reasons"]["layout.form_chosen"] == 1
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(RECORD, day="day-2026-11-29")
    assert raised.value.code == "day_unsupported"
    assert raised.value.exit_code == 2


@pytest.mark.parametrize("pack", [RECORD, NIGHT], ids=["record_room", "night_out"])
def test_section_preview_attributes_injected_engine_second_to_compose(pack: Path) -> None:
    real = compose_ext_section.compose_sections
    reports = []
    for extra in (0, 1):
        clock = [0.0]

        def measured(*args, _clock=clock, _extra: float = extra, **kwargs):
            result = real(*args, **kwargs)
            _clock[0] += _extra
            return result

        timer = SimpleNamespace(perf_counter=lambda _clock=clock: _clock[0])
        with (
            patch.object(compose_ext_preview, "time", timer),
            patch.object(compose_ext_section, "time", timer),
            patch.object(compose_ext_section, "compose_sections", measured),
        ):
            reports.append(compose_ext.preview(pack))
    base, injected = reports
    assert base["timings"] == {"edit": 0, "compose": 0, "total": 0}
    assert injected["timings"] == {"edit": 0, "compose": 1, "total": 1}
    assert {key: value for key, value in base.items() if key != "timings"} == {
        key: value for key, value in injected.items() if key != "timings"
    }


@pytest.mark.parametrize("pack", [RECORD, NIGHT], ids=["record_room", "night_out"])
def test_section_preview_bundle_uses_one_engine_result_and_preserves_output(
    pack: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    real = compose_ext_section.compose_sections

    def counted(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(compose_ext_section, "compose_sections", counted)
    expected = compose_ext.preview(pack)
    expected_bundle = compose_ext.write_preview_bundle(
        pack, tmp_path / f"separate-{pack.name}", frames=("a4",)
    )
    calls.clear()
    out = tmp_path / f"combined-{pack.name}"
    assert compose_ext.main(["preview", str(pack), "--bundle", str(out), "--frames", "a4"]) == 0
    assert calls == [1]
    payload = json.loads((out / "preview.json").read_text())
    assert set(payload["frames"]) == {"a4", "phone"}
    assert payload["bundle"]["frames"] == {"a4": expected_bundle["frames"]["a4"]}
    assert payload["bundle"]["bundle_sha256"] == expected_bundle["bundle_sha256"]
    assert payload["bundle"]["digest"] == expected_bundle["digest"]
    assert payload["bundle"]["desks"] == expected_bundle["desks"]
    assert payload["bundle"]["name"] == expected_bundle["name"]
    for key in (
        "pack",
        "version",
        "schema_version",
        "kind",
        "desks",
        "digest",
        "style",
        "source",
        "frames",
    ):
        assert payload[key] == expected[key]
    assert payload["findings"] == []


def test_section_pack_bundle_writes_standard_page_plans(tmp_path: Path) -> None:
    report = compose_ext.write_preview_bundle(RECORD, tmp_path)
    assert report["desks"] == ["record_room"]
    assert report["frames"]["a4"] == [1]
    assert report["frames"]["phone"] == [1]
    bundle_path = Path(report["path"])
    assert bundle_path.is_file()
    bundle = json.loads(bundle_path.read_text())
    assert bundle["kind"] == "section"
    frames = {entry["frame"]["frame_id"]: entry for entry in bundle["frames"]}
    for frame_id in ("a4", "phone"):
        plan = PagePlan.model_validate(frames[frame_id]["plan"])
        assert plan.frame_id == frame_id
        page = plan.pages[0]
        assert page.desk == "record_room"
        assert page.section == "record_room"
        assert len(plan.reading_order) == len(page.primitives)
        plan_file = tmp_path / f"{report['name']}-{frame_id}.json"
        assert plan_file.is_file()
        PagePlan.model_validate_json(plan_file.read_text())
    assert (tmp_path / f"{report['name']}.json").is_file()


def test_invalid_section_pack_rows_refuse_with_finding_codes_and_fixes(tmp_path: Path) -> None:
    bad_role = _copy_pack(tmp_path, RECORD, "bad_role")
    _rewrite(
        bad_role / "section.json",
        lambda document: document["type_roles"].update({"kicker": "not-a-role"}),
    )
    findings, _style = compose_ext_core.check_pack(bad_role, root=REPO)
    assert any(one.code == "section_contract_invalid" and one.fix for one in findings)

    bad_preview = _copy_pack(tmp_path, RECORD, "bad_preview")
    _rewrite(
        bad_preview / "preview.json",
        lambda document: document["input"]["sources"][2]["facts"]["events"][0].update(
            {"at": "2026-12-24T20:00:00"}
        ),
    )
    findings, _style = compose_ext_core.check_pack(bad_preview, root=REPO)
    assert any(one.code == "section_preview_invalid" and one.fix for one in findings)

    missing_contract = _copy_pack(tmp_path, RECORD, "missing_contract")
    (missing_contract / "section.json").unlink()
    findings, _style = compose_ext_core.check_pack(missing_contract, root=REPO)
    assert any(one.code == "missing_row" and one.fix for one in findings)

    require_optional = _copy_pack(tmp_path, RECORD, "require_optional")
    _rewrite(
        require_optional / "preview.json",
        lambda document: (
            document["input"]["constraints"].update(
                {"optional": ["events_listening", "image_rainbows"]}
            ),
            document["input"]["constraints"]["require"].append(
                {
                    "code": "start_times_sole_presentation",
                    "source": "events_listening",
                }
            ),
        ),
    )
    findings, _style = compose_ext_core.check_pack(require_optional, root=REPO)
    assert any(
        one.code == "section_preview_invalid" and "required by require" in one.message and one.fix
        for one in findings
    )

    wrong_provides = _copy_pack(tmp_path, RECORD, "wrong_provides")
    _rewrite(
        wrong_provides / "pack.json",
        lambda document: document.update(provides=["desk:record_room"]),
    )
    findings, _style = compose_ext_core.check_pack(wrong_provides, root=REPO)
    assert any(one.code == "capability_unknown" and one.fix for one in findings)


def test_section_pack_data_only_preview_edit_changes_the_result(tmp_path: Path) -> None:
    target = _copy_pack(tmp_path, RECORD, "record_room")
    before = compose_ext.preview(target)
    _rewrite(
        target / "section.json",
        lambda document: (
            document["layout"].update({"seed_jitter_px": 16})
            or document["emphasis_forms"].update({"image_first": ["band_hero", "plate_hero"]})
        ),
    )
    after = compose_ext.preview(target)
    assert before["digest"] != after["digest"]
    assert before["frames"]["a4"]["section"]["form"] == "plate_hero"
    assert after["frames"]["a4"]["section"]["form"] == "band_hero"
    assert before["frames"]["a4"]["pack_pages"] != after["frames"]["a4"]["pack_pages"]


def test_new_section_refuses_with_data_only_copy_guidance_and_limits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert compose_ext.main(["new", "section", "guided_section", "--dir", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    err = captured.err
    assert "bad_kind" in err
    assert "use desk or style" not in err
    assert "copy an installed section pack" in err
    assert "backend/app/curated/packs/record_room" in err
    assert "backend/app/curated/packs/night_out" in err
    assert "backend/app/curated/packs/guided_section/" in err
    for filename in ("pack.json", "section.json", "preview.json", "words.json", "README.md"):
        assert filename in err
    assert "no core/engine edits" in err
    assert 'make compose-ext ARGS="check guided_section"' in err
    assert 'make compose-ext ARGS="preview guided_section"' in err
    assert "preview.json fixture only" in err
    assert "day_unsupported" in err
    assert "frontend/node_modules/playwright" in err
    assert "npm ci in frontend" in err
    assert "--bundle <dir>" in err
    assert not (tmp_path / "guided_section").exists()

    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext_core.scaffold("section", "guided_section", directory=tmp_path)
    assert raised.value.code == "bad_kind"
    assert raised.value.exit_code == 1
    assert "copy an installed section pack" in raised.value.message
    assert not (tmp_path / "guided_section").exists()


def test_section_refusal_guidance_is_documented_and_drift_checked(tmp_path: Path) -> None:
    text = compose_ext_core.DOCS.read_text(encoding="utf-8")
    assert "new section" in text
    assert "copy an installed section pack" in text
    assert 'make compose-ext ARGS="check <id>"' in text
    assert 'make compose-ext ARGS="preview <id>"' in text
    assert "record_room" in text and "night_out" in text
    assert "day_unsupported" in text
    assert "frontend/node_modules/playwright" in text
    assert "--bundle" in text
    assert compose_ext_core.check_docs() == []
    docs = tmp_path / "composition-packs.md"
    docs.write_text(
        text.replace("copy an installed section pack", "copy something"), encoding="utf-8"
    )
    findings = compose_ext_core.check_docs(docs_path=docs, root=REPO)
    assert [one.code for one in findings] == ["docs_drift"]
    assert "copy an installed section pack" in findings[0].message
