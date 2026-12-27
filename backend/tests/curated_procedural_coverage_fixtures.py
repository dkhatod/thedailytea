"""Shared fixtures and oracles for Wave 1 procedural section coverage tests."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from app.curated.contracts.procedural_section import (
    FormName,
    SectionContract,
)
from app.curated.style_packs import PACKS, pack_style, read_section_pack

RECORD = PACKS / "record_room"
NIGHT = PACKS / "night_out"
SEEDS = tuple(range(20261224, 20261256))

GAP39_SEED25_NONCOL = "43813b35b04257bb1dae6450e4b13f6211e2385467112b2cf03349c4dbb70390"
GAP39_SEED27_NONCOL = "664c4e935b94e61fa6d9f6d3af35b76daf77582ad22ea7b803a3da0d40d45ef4"
NEUTRAL_GAP39_NONCOL = "390bd7e27451f4f969f52f1a212b2240762934e2ead67a3e20ca68cb19eff414"
GAP10_SEED25_NONCOL = "22b314dca8595a2d9d9b532edb34b07b569870eaf992306267591e1345f446a5"
GAP10_SEED27_NONCOL = "604ec94d2b4b52b38ea077627541e6d3973916975d9945d2880279a80383ac8f"
COMPACT19_BAND_NONCOL = "2355bfbe6aeffcf45089da1a09c6049968576e9fe52e80fa9e2b16fdb5ebfdf7"
COMPACT19_PLATE_NONCOL = "c279779cafffb2c3622ea9dcbca54492c62fe39606c93ce51a802cbd23d635a5"
RECORD_A4_CONTROL_NONCOL = "df9bc55dee6a8efa01230b240f71c5676549bb39d9031a8dad8aaf5da8f15cdd"
RECORD_PHONE_CONTROL_NONCOL = "f5bfa3b8a10ee6a063f7a7024148f4cfc8c6b09d21ab4883dc482bfa3adc9f15"
NIGHT_A4_CONTROL_NONCOL = "cae0cda24df2b1dd9a997c44878e38edaaa1bbfa2e5822b0de641f195f913ffc"
NIGHT_PHONE_CONTROL_NONCOL = "ab0118667c8464f7343cfcdff224c6ffd7c2f80f413ee2e627efc75e6ecd068e"


def loaded(pack: Path):
    manifest, contract, preview = read_section_pack(pack)
    return manifest, contract, preview, pack_style(pack)


def clone_contract(
    contract: SectionContract,
    *,
    gap: int | None = None,
    band: float | None = None,
    jitter: int | None = None,
) -> SectionContract:
    layout = contract.layout
    updates: dict[str, object] = {}
    if gap is not None:
        updates["block_gap_px"] = gap
    if band is not None:
        updates["band_height_share"] = band
    if jitter is not None:
        updates["seed_jitter_px"] = jitter
    return contract.model_copy(update={"layout": layout.model_copy(update=updates)})


def clone_input(
    input_,
    *,
    seed: int | None = None,
    preference: tuple[FormName, ...] | Literal["fixture"] | None = "fixture",
    optional: tuple[str, ...] | Literal["fixture"] = "fixture",
):
    updates: dict[str, object] = {}
    if seed is not None:
        updates["seed"] = seed
    if preference != "fixture":
        updates["form_preference"] = preference
    constraints = input_.constraints
    if optional != "fixture":
        constraints = constraints.model_copy(update={"optional": optional})
    if optional != "fixture":
        updates["constraints"] = constraints
    return input_.model_copy(update=updates)


def canonical_sha256(value) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def silhouette(page):
    return [
        {
            "i": index,
            "type": primitive.type,
            "role": primitive.role,
            "group": primitive.group_id,
            "item": primitive.item_id,
            "rect": [primitive.x_px, primitive.y_px, primitive.w_px, primitive.h_px],
            "lines": len(primitive.lines),
        }
        for index, primitive in enumerate(page.primitives)
    ]


def noncolophon_silhouette_sha(page) -> str:
    return canonical_sha256(
        [entry for entry in silhouette(page) if not (entry["group"] or "").endswith(":colophon")]
    )


def block_footprints(page) -> dict[str, list[int]]:
    found: dict[str, list[int]] = {}
    for primitive in page.primitives:
        group = primitive.group_id
        if not group:
            continue
        right = primitive.x_px + primitive.w_px
        bottom = primitive.y_px + primitive.h_px
        box = [primitive.x_px, primitive.y_px, right, bottom]
        if group not in found:
            found[group] = box
            continue
        current = found[group]
        current[0] = min(current[0], box[0])
        current[1] = min(current[1], box[1])
        current[2] = max(current[2], box[2])
        current[3] = max(current[3], box[3])
    return found


def ordered_blocks(page) -> list[str]:
    found: list[str] = []
    for primitive in page.primitives:
        group = primitive.group_id or ""
        if group.startswith("block:"):
            source = group.split(":", 1)[1]
            if source not in found:
                found.append(source)
    return found


def emitted_ids(page) -> list[str]:
    found: list[str] = []
    for primitive in page.primitives:
        if primitive.item_id and primitive.item_id not in found:
            found.append(primitive.item_id)
    return found


def source_primitives(page, source_id: str):
    return [one for one in page.primitives if one.item_id == source_id]


def noncolophon_text(page) -> list[str]:
    return [
        line.text
        for primitive in page.primitives
        if not (primitive.group_id or "").endswith(":colophon")
        and primitive.type in ("text", "rows")
        for line in primitive.lines
    ]


def reasons_with(result, code: str):
    return [entry for entry in result.reasons if entry.code == code]


def reason_params(result, code: str) -> list[dict[str, Any]]:
    return [dict(entry.params) for entry in reasons_with(result, code)]


def normalized_words(raw: str) -> str:
    return " ".join(raw.split()).replace("\u2117", "?")


def expected_time_labels(offer) -> list[str]:
    if not offer.facts.events or not offer.facts.zone:
        return []
    zone = ZoneInfo(offer.facts.zone)
    labels = []
    for event in offer.facts.events:
        instant = datetime.fromisoformat(event.at)
        labels.append(instant.astimezone(zone).strftime("%H:%M"))
    return sorted(set(labels))


def emit_offer_errors(result, offer) -> list[str]:
    page = result.plan.pages[0]
    group = f"block:{offer.id}"
    prims = [one for one in page.primitives if one.group_id == group]
    if not prims:
        return []
    errors: list[str] = []
    block_text = normalized_words(
        " ".join(line.text for one in prims if one.lines for line in one.lines)
    )
    colophon_text = normalized_words(
        " ".join(
            line.text
            for one in page.primitives
            if (one.group_id or "").endswith(":colophon")
            for line in one.lines
        )
    )
    credits = [
        one
        for one in (
            offer.picture.credit if offer.picture else None,
            offer.facts.credit,
            *offer.facts.credits,
        )
        if one
    ]
    for credit in credits:
        needle = normalized_words(credit)
        if needle not in block_text:
            errors.append(f"missing block credit {credit}")
        if needle not in colophon_text:
            errors.append(f"missing colophon credit {credit}")
    if offer.facts.rows:
        for number, row in enumerate(offer.facts.rows, start=1):
            label = normalized_words(f"{number:02d} {row.title}")
            if label not in block_text:
                errors.append(f"missing row {label}")
    if offer.facts.events:
        for event in offer.facts.events:
            label = normalized_words(event.label)
            if label not in block_text:
                errors.append(f"missing event label {label}")
        for label in expected_time_labels(offer):
            if label not in block_text:
                errors.append(f"missing time {label}")
    if offer.picture is not None:
        pictures = [one for one in prims if one.type == "picture"]
        if not pictures:
            errors.append("missing picture")
        expected_alt = (
            offer.facts.alt or offer.picture.caption or offer.facts.caption or offer.facts.title
        )
        if pictures and expected_alt and any(one.alt != expected_alt for one in pictures):
            errors.append("picture alt mismatch")
    return errors


def assert_plan_bounds(result, style, frame_id: str) -> None:
    page = result.plan.pages[0]
    frame = next(one for one in style.frames if one.frame_id == frame_id)
    right = frame.width_px - frame.margin_right_px
    bottom = frame.height_px - frame.margin_bottom_px
    for primitive in page.primitives:
        assert primitive.x_px >= frame.margin_left_px
        assert primitive.x_px + primitive.w_px <= right
        assert primitive.y_px >= frame.margin_top_px
        assert primitive.y_px + primitive.h_px <= bottom


def assert_no_contradictory_reasons(result) -> None:
    yields = reasons_with(result, "form_preference_yielded")
    assert len(yields) <= 1
    if not yields:
        return
    params = yields[0].params
    rejected = [
        entry.params
        for entry in reasons_with(result, "form_rejected")
        if entry.params.get("form") == params["preferred"]
        and entry.params.get("cause") == "page_budget"
    ]
    assert rejected
    over_pairs = {int(entry["needed_px"]) - int(entry["room_px"]) for entry in rejected}
    assert int(params["over_px"]) in over_pairs or int(params["over_px"]) == 0
    assert params["chosen"] != params["preferred"]
    chosen = next(entry for entry in reasons_with(result, "form_chosen"))
    assert chosen.params["form"] == params["chosen"]
