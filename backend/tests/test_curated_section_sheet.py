"""Schema16 Slice A quiet cut-paper sheet: two data-only consumers and negative witnesses."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

from app.curated.flow.section_engine import compose_section, compose_sections
from app.curated.style_packs import PACKS, pack_style, read_section_pack


def _loaded(pack: Path):
    manifest, contract, preview = read_section_pack(pack)
    return manifest, contract, preview, pack_style(pack)


def _texts(page) -> list[str]:
    return [
        line.text for one in page.primitives if one.type in ("text", "rows") for line in one.lines
    ]


def _clone(tmp_path: Path, pid: str) -> Path:
    target = tmp_path / pid
    shutil.copytree(PACKS / pid, target)
    return target


def _edit_json(path: Path, change) -> None:
    document = json.loads(path.read_text())
    change(document)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")


def _plan_digest(result) -> str:
    assert result.plan is not None
    return result.plan.model_dump_json()


def test_both_slice_a_packs_emit_the_quiet_sheet_layers_and_pass_plan_thresholds() -> None:
    for pid, title, stats, tails, url in (
        (
            "release_room",
            "Tide Marks",
            "17 TRACKS · 60:08",
            17,
            "https://owned-fixtures.thedailytea.invalid/section/release_room/quiet-sleeve-v1.png",
        ),
        (
            "festival_programme",
            "Lantern",
            "8 SESSIONS · 350:00",
            8,
            "https://owned-fixtures.thedailytea.invalid/section/festival_programme/quiet-poster-v1.png",
        ),
    ):
        _manifest, contract, preview, style = _loaded(PACKS / pid)
        assert contract.presentation is not None
        results = compose_sections(
            style, contract, preview.input, frames=preview.frames, page_id=pid
        )
        for frame_id, width, height in (("a4", 794, 1123), ("phone", 390, 844)):
            result = results[frame_id]
            assert not result.refused and result.plan is not None
            assert len(result.plan.pages) == 1
            page = result.plan.pages[0]
            codes = {one.code for one in [*page.reasons, *result.plan.findings]}
            required = {
                "sheet_chosen",
                "plate_treatment",
                "palette_rail",
                "rows_columns",
                "stats_derived",
                "shelf_absent",
                "source_selected",
                "derived",
            }
            assert required <= codes
            assert "surface_treatment" in codes
            assert "furniture_treatment" in codes
            surface_choice = next(one for one in page.reasons if one.code == "surface_treatment")
            furniture_choice = next(
                one for one in page.reasons if one.code == "furniture_treatment"
            )
            assert surface_choice.params["recipe"]
            assert furniture_choice.params["recipe"]
            assert int(furniture_choice.params["columns"]) >= 1
            shapes = [one for one in page.primitives if one.type == "shape"]
            surf = [
                one
                for one in shapes
                if one.x_px <= 3
                and one.y_px <= 3
                and one.w_px >= width - 6
                and one.h_px >= height - 6
                and one.filter is not None
                and one.filter.kind == "noise"
            ]
            assert len(surf) >= 2
            assert any(1.0 <= float(one.filter.pitch_px or 0) <= 1.8 for one in surf if one.filter)
            assert any(4.0 <= float(one.filter.pitch_px or 0) <= 6.5 for one in surf if one.filter)
            assert (
                sum(
                    1
                    for one in surf
                    if one.blend == "multiply" and 0.35 <= float(one.opacity or 0) <= 0.95
                )
                >= 2
            )
            pictures = [one for one in page.primitives if one.type == "picture"]
            assert len(pictures) == 1
            picture = pictures[0]
            assert picture.src == url
            assert picture.clip is not None and picture.clip.shape is not None
            assert picture.clip.shape.kind == "polygon" and len(picture.clip.shape.points) >= 32
            assert picture.clip.mask is None and picture.clip.cutout_src is None
            assert picture.transform is not None and abs(picture.transform.rotate_deg) >= 0.05
            min_w = 0.44 if frame_id == "a4" else 0.68
            min_a = 0.16 if frame_id == "a4" else 0.12
            assert picture.w_px >= min_w * width
            assert (picture.w_px * picture.h_px) / (width * height) >= min_a
            assert picture.picture_scale is not None
            ratio = picture.picture_scale.factor
            assert ratio is None or ratio <= 1.0
            px, py, pw, ph = picture.x_px, picture.y_px, picture.w_px, picture.h_px
            near = [
                one
                for one in shapes
                if one not in surf
                and not (
                    one.x_px + one.w_px < px - 90
                    or one.x_px > px + pw + 90
                    or one.y_px + one.h_px < py - 90
                    or one.y_px > py + ph + 90
                )
            ]
            assert sum(1 for one in near if one.transform is not None) >= 2
            assert (
                sum(
                    1
                    for one in near
                    if one.blend == "multiply" and 0.06 <= float(one.opacity or 0) <= 0.30
                )
                >= 1
            )
            titles = [one for one in page.primitives if one.type == "text" and one.role == "title"]
            assert len(titles) == 1
            title_prim = titles[0]
            assert " ".join(line.text for line in title_prim.lines) == title
            expect_size = 122 if frame_id == "a4" else 48
            expect_track = -1.4 if frame_id == "a4" else -0.6
            assert float(title_prim.size_px or 0) >= expect_size
            assert float(title_prim.tracking_px or 0) <= expect_track
            assert title_prim.caps is False
            all_lines = [
                line
                for one in page.primitives
                if one.type in ("text", "rows")
                for line in one.lines
            ]
            with_tail = [line for line in all_lines if line.tail]
            assert len(with_tail) == tails
            joined = "\n".join(line.text for line in all_lines)
            assert stats in joined
            chips = [g for one in shapes for g in one.shape if g.fill_hex]
            assert len(chips) >= 8
            hex_labels = [
                line.text.strip().lower()
                for line in all_lines
                if line.text.strip().startswith("#") and len(line.text.strip()) == 7
            ]
            assert len(set(hex_labels)) >= 8
            assert any(one.y_px < 90 for one in page.primitives if one.type == "text")
            assert any(one.y_px > height - 80 for one in page.primitives if one.type == "text")
            assert any("colophon" in text.lower() for text in _texts(page))
            assert any(
                one.w_px > width * 0.5 and one.h_px > 40 and one.y_px > height * 0.78
                for one in shapes
            )
            texts = [one for one in page.primitives if one.type == "text"]
            for one in texts:
                assert float(one.size_px or 0) >= 10.5
                if one.role in ("body", "deck", "rows", "track"):
                    assert float(one.size_px or 0) >= 11
                assert one.x_px >= 0 and one.y_px >= 0
                assert one.x_px + one.w_px <= width and one.y_px + one.h_px <= height
            for index, a in enumerate(texts):
                for b in texts[index + 1 :]:
                    ix = max(0, min(a.x_px + a.w_px, b.x_px + b.w_px) - max(a.x_px, b.x_px))
                    iy = max(0, min(a.y_px + a.h_px, b.y_px + b.h_px) - max(a.y_px, b.y_px))
                    assert not (ix > 2 and iy > 2), (a.group_id, b.group_id)
            if pid == "festival_programme":
                assert "16:00 · The Long Room" in joined
                assert "end time not announced" not in joined


def test_palette_is_derived_exactly_and_seed_changes_geometry_only() -> None:
    expected = {
        "release_room": ("#f7f3eb", "#4b3a2c", "#8c663d", "#7a6d60"),
        "festival_programme": ("#f5f2e9", "#1a3236", "#806a47", "#627271"),
    }
    for pid, (paper, ink, accent, soft) in expected.items():
        _manifest, contract, preview, style = _loaded(PACKS / pid)
        first = compose_section(style, contract, preview.input, "a4", page_id=pid)
        second = compose_section(style, contract, preview.input, "a4", page_id=pid)
        assert first.plan is not None and second.plan is not None
        assert first.plan.palette.paper == paper
        assert first.plan.palette.ink == ink
        assert first.plan.palette.accent == accent
        assert first.plan.palette.soft == soft
        assert first.plan.model_dump_json() == second.plan.model_dump_json()
        changed = preview.input.model_copy(update={"seed": preview.input.seed + 1})
        other = compose_section(style, contract, changed, "a4", page_id=pid)
        assert other.plan is not None
        assert other.plan.model_dump_json() != first.plan.model_dump_json()
        assert _texts(other.plan.pages[0]) == _texts(first.plan.pages[0])
        assert other.plan.palette == first.plan.palette


def test_data_only_edits_change_the_page_and_neighbour_stays_identical(tmp_path: Path) -> None:
    _manifest, contract, preview, style = _loaded(PACKS / "release_room")
    _other_manifest, other_contract, other_preview, other_style = _loaded(
        PACKS / "festival_programme"
    )
    base_release = _plan_digest(compose_section(style, contract, preview.input, "a4"))
    base_festival = _plan_digest(
        compose_section(other_style, other_contract, other_preview.input, "a4")
    )
    clone = _clone(tmp_path, "release_room")
    _edit_json(
        clone / "presentation.json",
        lambda doc: next(iter(doc["presentation"]["recipes"]["plate"].values())).update(
            {"rotation_deg": -0.95}
        ),
    )
    _m, c2, pv2, s2 = _loaded(clone)
    changed = _plan_digest(compose_section(s2, c2, pv2.input, "a4"))
    assert changed != base_release
    (tmp_path / "w").mkdir()
    clone_words = _clone(tmp_path / "w", "release_room")
    _edit_json(
        clone_words / "words.json",
        lambda doc: doc["labels"].update({"section.rows": "CUTS"}),
    )
    _m, c3, pv3, s3 = _loaded(clone_words)
    words_result = compose_section(s3, c3, pv3.input, "a4")
    assert words_result.plan is not None and "CUTS" in "\n".join(_texts(words_result.plan.pages[0]))
    assert base_festival == _plan_digest(
        compose_section(other_style, other_contract, other_preview.input, "a4")
    )
    for pid, expected_form in (("record_room", "plate_hero"), ("night_out", "essay_lead")):
        _m, c_neighbor, pv_neighbor, s_neighbor = _loaded(PACKS / pid)
        before = compose_section(s_neighbor, c_neighbor, pv_neighbor.input, "a4").plan
        assert (
            before is not None
            and compose_section(s_neighbor, c_neighbor, pv_neighbor.input, "a4").form
            == expected_form
        )
        after = compose_section(s_neighbor, c_neighbor, pv_neighbor.input, "a4").plan
        assert after is not None and after.model_dump_json() == before.model_dump_json()


def test_engine_and_schema16_modules_hold_no_subject_words_or_track_key() -> None:
    root = Path(__file__).resolve().parents[2]
    files = [
        root / "backend/app/curated/contracts/presentation.py",
        root / "backend/app/curated/contracts/composition_identity.py",
        root / "backend/app/curated/flow/section_sheet.py",
        root / "backend/app/curated/flow/sheet_marks.py",
        root / "backend/app/curated/flow/section_receipt.py",
        root / "backend/app/curated/flow/section_engine.py",
        root / "backend/app/curated/flow/section_resolve.py",
        root / "backend/app/curated/flow/section_timeline.py",
    ]
    for path in files:
        text = path.read_text().lower()
        for word in ("festival", "release_room", "music", "album", "song", "section.tracks"):
            assert word not in text, (path.name, word)


def test_festival_facts_honesty_and_refusals(tmp_path: Path) -> None:
    _manifest, contract, preview, style = _loaded(PACKS / "festival_programme")

    def mutated(change):
        changed = copy.deepcopy(preview.input.model_dump(mode="json"))
        change(changed)
        return preview.input.model_validate(changed)

    unknown_end = mutated(lambda doc: doc["sources"][0]["facts"]["events"][6].update({"end": ""}))
    result = compose_section(style, contract, unknown_end, "a4", page_id="festival_programme")
    assert result.plan is not None and not result.refused
    page = result.plan.pages[0]
    joined = "\n".join(_texts(page))
    assert "end time not announced" in joined
    tails = [
        line
        for one in page.primitives
        if one.type in ("text", "rows")
        for line in one.lines
        if line.tail
    ]
    assert len(tails) == 7
    assert any(one.code == "stats_absent" for one in page.reasons)
    assert any(one.code == "event.end_unstated" for one in page.reasons)
    assert not any(one.code == "stats_derived" for one in page.reasons)

    missing_venue = mutated(
        lambda doc: doc["sources"][0]["facts"]["events"][3].update({"venue": ""})
    )
    venue_result = compose_section(
        style, contract, missing_venue, "a4", page_id="festival_programme"
    )
    assert venue_result.plan is not None
    assert any(one.code == "event.venue_unstated" for one in venue_result.plan.pages[0].reasons)

    invalid_end = mutated(
        lambda doc: doc["sources"][0]["facts"]["events"][0].update(
            {"end": "2026-11-14T15:00:00+00:00"}
        )
    )
    bad = compose_section(style, contract, invalid_end, "a4", page_id="festival_programme")
    assert bad.refused and bad.plan is None
    assert any(one.code == "event_invalid" for one in bad.reasons)

    multi_day = mutated(
        lambda doc: (
            doc["sources"][0]["facts"]["events"][6].update(
                {"at": "2026-11-15T20:45:00+00:00", "end": "2026-11-15T21:35:00+00:00"}
            ),
            doc["sources"][0]["facts"]["events"][7].update(
                {"at": "2026-11-15T22:30:00+00:00", "end": "2026-11-15T23:20:00+00:00"}
            ),
        )
    )
    multi = compose_section(style, contract, multi_day, "a4", page_id="festival_programme")
    assert multi.plan is not None
    assert "2026-11-15 20:45 · The Drill Room" in "\n".join(_texts(multi.plan.pages[0]))

    overflow = mutated(
        lambda doc: doc["sources"][0]["facts"].update(
            {
                "events": [
                    {**event, "id": f"{event['id']}_{copy_index}"}
                    for copy_index in range(4)
                    for event in doc["sources"][0]["facts"]["events"]
                ]
            }
        )
    )
    over = compose_section(style, contract, overflow, "a4", page_id="festival_programme")
    assert over.refused and over.plan is None
    fit = next(one for one in over.reasons if one.code == "sheet_fit")
    assert fit.params["cause"] in ("rows_overflow", "slot_overflow")
    assert fit.params["slot"] == "rows" and float(fit.params["needed_px"]) > float(
        fit.params["room_px"]
    )

    clone = _clone(tmp_path, "festival_programme")
    _edit_json(
        clone / "presentation.json",
        lambda doc: doc["presentation"]["recipes"]["plate"]["festival_plate"].update(
            {"field_enabled": True}
        ),
    )
    _m, c_loud, pv_loud, s_loud = _loaded(clone)
    loud = compose_section(s_loud, c_loud, pv_loud.input, "a4", page_id="festival_programme")
    assert loud.refused and any(
        one.code == "presentation_recipe_unsupported" for one in loud.reasons
    )

    (tmp_path / "frame").mkdir()
    frame_clone = _clone(tmp_path / "frame", "festival_programme")
    _edit_json(
        frame_clone / "presentation.json",
        lambda doc: doc["presentation"]["sheets"]["festival_quiet_sheet"]["frames"].pop("phone"),
    )
    _m, c_frame, pv_frame, s_frame = _loaded(frame_clone)
    missing = compose_section(
        s_frame, c_frame, pv_frame.input, "phone", page_id="festival_programme"
    )
    assert missing.refused and any(one.code == "sheet.frame_missing" for one in missing.reasons)
