"""Procedural section blocks, measured fit, seed variation and PagePlan geometry."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from app.curated.contracts.common import contrast_ratio
from app.curated.contracts.page_plan import PagePlan
from app.curated.flow.section_engine import compose_section, compose_sections
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.services.reader_plan import reader_plan, slice_plan

RECORD = PACKS / "record_room"
NIGHT = PACKS / "night_out"


def loaded(pack: Path):
    manifest, contract, preview = read_section_pack(pack)
    return manifest, contract, preview, pack_style(pack)


def texts(page) -> list[str]:
    out: list[str] = []
    for primitive in page.primitives:
        if primitive.type in ("text", "rows"):
            out.extend(line.text for line in primitive.lines)
    return out


def source_primitives(page, source_id: str):
    return [one for one in page.primitives if one.item_id == source_id]


def non_colophon_texts(page) -> list[str]:
    return [
        line.text
        for one in page.primitives
        if not (one.group_id or "").endswith(":colophon") and one.type in ("text", "rows")
        for line in one.lines
    ]


def test_release_block_keeps_cover_title_tracklist_and_credit_atomic_and_complete() -> None:
    _, contract, preview, style = loaded(RECORD)
    result = compose_section(style, contract, preview.input, "a4", page_id="record_room")
    assert not result.refused and result.plan is not None
    page = result.plan.pages[0]
    release = source_primitives(page, "release_blonde")
    assert release
    start = page.primitives.index(release[0])
    end = page.primitives.index(release[-1])
    for one in page.primitives[start : end + 1]:
        assert one.item_id == "release_blonde"
    roles = [one.role for one in release]
    assert "picture" in roles and "title" in roles and "row" in roles and "credit" in roles
    picture_index = next(i for i, one in enumerate(release) if one.type == "picture")
    title_index = next(i for i, one in enumerate(release) if one.role == "title")
    track_rows = [one for one in release if one.type == "rows"]
    assert track_rows and all(one.lines for one in track_rows)
    first_row = min(release.index(one) for one in track_rows)
    last_row = max(release.index(one) for one in track_rows)
    credit_index = max(i for i, one in enumerate(release) if one.role == "credit")
    assert picture_index < title_index < first_row <= last_row < credit_index
    joined = " ".join(line.text for one in track_rows for line in one.lines)
    titles = [one.title for one in preview.input.sources[0].facts.rows]
    cursor = 0
    for number, title in enumerate(titles, start=1):
        needle = f"{number:02d} {title}".split()[0]
        position = joined.find(needle, cursor)
        assert position >= 0
        cursor = position + len(needle)
    assert "17" in joined and ["Futura", "Free"][0] in joined


def test_article_keeps_whole_paragraphs_and_truncates_only_at_a_boundary() -> None:
    _, contract, preview, style = loaded(NIGHT)
    phone = compose_section(style, contract, preview.input, "phone", page_id="night_out")
    assert not phone.refused and phone.plan is not None
    page = phone.plan.pages[0]
    article = source_primitives(page, "article_nightout")
    assert article
    start = page.primitives.index(article[0])
    end = page.primitives.index(article[-1])
    for one in page.primitives[start : end + 1]:
        assert one.item_id == "article_nightout"
    body_prims = [one for one in article if one.role == "body"]
    assert len(body_prims) == 1
    kept_text = " ".join(line.text for line in body_prims[0].lines)
    first_paragraph = preview.input.sources[0].facts.body[0]
    assert kept_text == " ".join(first_paragraph.split())
    trunc = next(one for one in phone.reasons if one.code == "body_truncated")
    assert trunc.params["kept"] == 1
    assert trunc.params["total"] == 4
    assert trunc.params["words_kept"] == len(first_paragraph.split())
    a4 = compose_section(style, contract, preview.input, "a4", page_id="night_out")
    assert a4.used_paragraphs == 4 and a4.total_paragraphs == 4
    assert not any(one.code == "body_truncated" for one in a4.reasons)


def test_optional_drop_and_form_negotiation_state_measured_reasons() -> None:
    _, contract, preview, style = loaded(RECORD)
    phone = compose_section(style, contract, preview.input, "phone", page_id="record_room")
    assert not phone.refused and phone.plan is not None
    assert phone.form == "plate_hero"
    assert phone.dropped == ("image_rainbows", "events_listening")
    drops = [one for one in phone.reasons if one.code == "optional_dropped"]
    assert [one.params["source"] for one in drops] == ["image_rainbows", "events_listening"]
    page = phone.plan.pages[0]
    assert {one.item_id for one in page.primitives if one.item_id} == {"release_blonde"}
    rejected = [one for one in phone.reasons if one.code == "form_rejected"]
    assert rejected and all(one.params["cause"] == "page_budget" for one in rejected)
    chosen = next(one for one in phone.reasons if one.code == "form_chosen")
    assert chosen.params["form"] == "plate_hero"
    assert chosen.params["slack_px"] == page.slack_px
    assert page.slack_px >= 0


def test_seed_changes_geometry_only_and_intent_or_form_data_chooses_a_form() -> None:
    _, contract, preview, style = loaded(RECORD)
    first = compose_section(style, contract, preview.input, "a4", page_id="record_room")
    same = compose_section(style, contract, preview.input, "a4", page_id="record_room")
    assert first.plan is not None and same.plan is not None
    assert first.plan.model_dump_json() == same.plan.model_dump_json()
    changed = preview.input.model_copy(update={"seed": preview.input.seed + 1})
    other = compose_section(style, contract, changed, "a4", page_id="record_room")
    assert other.plan is not None
    assert first.plan.model_dump_json() != other.plan.model_dump_json()
    assert non_colophon_texts(first.plan.pages[0]) == non_colophon_texts(other.plan.pages[0])
    assert first.plan.palette == other.plan.palette
    assert [one.item_id for one in first.plan.pages[0].primitives] == [
        one.item_id for one in other.plan.pages[0].primitives
    ]
    assert any(one.code == "seed_applied" for one in other.reasons)
    band = preview.input.model_copy(update={"form_preference": ("band_hero", "plate_hero")})
    banded = compose_section(style, contract, band, "a4", page_id="record_room")
    assert banded.form == "band_hero"
    assert banded.plan is not None
    assert non_colophon_texts(banded.plan.pages[0]) == non_colophon_texts(first.plan.pages[0])
    assert banded.plan.model_dump_json() != first.plan.model_dump_json()
    quiet = preview.input.model_copy(
        update={"intent": preview.input.intent.model_copy(update={"emphasis": "quiet"})}
    )
    quiet_result = compose_section(style, contract, quiet, "a4", page_id="record_room")
    assert quiet_result.form == "band_hero"


def test_data_only_pack_edit_changes_the_paper_without_code(tmp_path: Path) -> None:
    target = tmp_path / "record_room"
    shutil.copytree(RECORD, target)
    _, contract, preview, style = loaded(target)
    before = compose_section(style, contract, preview.input, "a4", page_id="record_room")
    section = json.loads((target / "section.json").read_text())
    section["layout"]["seed_jitter_px"] = 18
    section["emphasis_forms"]["image_first"] = ["band_hero", "plate_hero"]
    (target / "section.json").write_text(json.dumps(section, indent=2) + "\n")
    manifest2, contract2, preview2 = read_section_pack(target)
    style2 = pack_style(target)
    assert manifest2.kind == "section"
    after = compose_section(style2, contract2, preview2.input, "a4", page_id="record_room")
    assert before.plan is not None and after.plan is not None
    assert before.form == "plate_hero"
    assert after.form == "band_hero"
    assert before.plan.palette == after.plan.palette
    assert non_colophon_texts(before.plan.pages[0]) == non_colophon_texts(after.plan.pages[0])
    assert before.plan.model_dump_json() != after.plan.model_dump_json()


def test_plan_geometry_colophon_legibility_and_reader_projection_hold() -> None:
    for pack, page_id in ((RECORD, "record_room"), (NIGHT, "night_out")):
        manifest, contract, preview, style = loaded(pack)
        results = compose_sections(
            style, contract, preview.input, frames=preview.frames, page_id=page_id
        )
        for frame_id, result in results.items():
            assert not result.refused and result.plan is not None
            frame = next(one for one in style.frames if one.frame_id == frame_id)
            plan = result.plan
            PagePlan.model_validate(plan.model_dump(mode="json"))
            page = plan.pages[0]
            bottom = frame.height_px - frame.margin_bottom_px
            right = frame.width_px - frame.margin_right_px
            palette = plan.palette
            for primitive in page.primitives:
                assert primitive.x_px >= frame.margin_left_px
                assert primitive.x_px + primitive.w_px <= right
                assert primitive.y_px >= frame.margin_top_px
                assert primitive.y_px + primitive.h_px <= bottom
                if primitive.type == "text":
                    assert primitive.size_px is not None
                    assert primitive.size_px >= style.tokens.furniture_floor_px
                    colour = {
                        "ink": palette.ink,
                        "accent": palette.accent,
                        "soft": palette.soft,
                    }[primitive.tone]
                    assert contrast_ratio(colour, palette.paper) >= 4.5
            deepest = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
            assert page.slack_px == max(0, bottom - deepest)
            projected = reader_plan(plan.model_dump(mode="json"))
            assert projected["pages"][0]["primitives"]
            sliced = slice_plan(projected, 1)
            assert sliced is not None and sliced["page_count"] == 1
            colophon = [
                one
                for one in page.primitives
                if one.group_id == f"section:{preview.input.id}:colophon"
            ]
            colophon_text = " ".join(
                line.text for one in colophon if one.lines for line in one.lines
            )
            assert result.form is not None
            assert preview.input.name in colophon_text
            assert result.form in colophon_text
            assert preview.input.mode in colophon_text
            assert str(preview.input.seed) in colophon_text
            chosen = next(one for one in result.reasons if one.code == "form_chosen")
            assert chosen.params["form"] == result.form
            assert all(
                isinstance(value, (str, int, float, bool))
                for one in result.reasons
                for value in one.params.values()
            )
            source = manifest.id
            assert source in (pack / "pack.json").read_text()
