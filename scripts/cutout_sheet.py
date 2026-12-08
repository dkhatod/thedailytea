"""The cut-out falsifier, as one dev tool: the red, the green, and the crops it moves.

Three modes, each an evidence artifact for BRIEF-MK1 (ADR-0094 amendment 07). Nothing here
composes a paper and nothing here is product code: it reads the real pictures and the real facts
and writes one PNG plus the numbers.

    # The red and the green on the 12 hand-picked pictures, on flat red at the size each is stated
    # to hold: today's 32-column mask above, the new matte's offer below.
    uv run python scripts/cutout_sheet.py red-green

    # Every crop the nights draw whose picture's subject box the matte moved, before | after, from
    # the baseline plan and two measured overlays (the second consumer's evidence).
    uv run python scripts/cutout_sheet.py crops \
        --plan harness-local/agent-workflow/evidence/foundation/baseline/day-2026-11-30/plan.json \
        --before harness-local/corpus/measured/day-2026-11-30.json \
        --after /tmp/mk1/measured/day-2026-11-30@<shape>.json

    # What one measured night states: offers, refusals by code, seconds and megabytes.
    uv run python scripts/cutout_sheet.py nights --after /tmp/mk1/m/day-11-30@<shape>.json

The red measures the EDGE, not the eye: today's mask states `MASK_COLUMNS * 8` px as its hold
(the style's `print_px_per_cell`), and its own crossing width is measured here with the same rule
the matte's offer is measured by, so the two rows of the sheet are the same question.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image, ImageDraw  # noqa: E402

from app.core import matte  # noqa: E402
from app.core.subject_mask import MASK_COLUMNS, subject_of  # noqa: E402
from app.curated.facts.picture_crop import (  # noqa: E402
    kept_share,
    safe_crop,
    subject_trust,
)
from app.curated.facts.pictures import photo_key, sized  # noqa: E402
from app.services.cutout_store import CutoutStore  # noqa: E402

#: The 12 hand-picked pictures plus the two refusal cases, as the manager assembled them.
ASSETS = ROOT.parent / "thedailytea" / "harness-local" / "review" / "cover-2026-12-02" / "assets"
FALLBACK_ASSETS = ROOT / "harness-local" / "review" / "cover-2026-12-02" / "assets"

#: The warm picture cache the offline router serves from.
PICTURE_CACHE = ROOT / "harness-local" / "cache" / "edition-reel-pictures"

#: The style's stated hold for today's mask: `mask.print_px_per_cell` (FD1 §6).
OLD_PX_PER_CELL = 8

#: The three of the manager's 12 that are drawn art, by the name the review folder gives them.
#: Their real addresses are AniList covers, and the tools row keys drawn art off that host; the
#: folder is local, so the list states what the manager's list states (BRIEF-MK1 "ART DIRECTION").
ANIME: frozenset[str] = frozenset({"maomao.jpg", "bluebox.jpg", "blackclover.jpg"})

#: The kind a row matches for drawn art, so the sheet goes through the row and not around it.
ANIME_KIND = "key art"

#: Flat red: the ground that shows a fringe, a stair step or a halo at once.
RED = (200, 16, 32)

#: A drawn cell's width, and how many cells one row of the sheet holds.
CELL = 300
ROW = 4


def assets_dir() -> Path:
    return ASSETS if ASSETS.is_dir() else FALLBACK_ASSETS


def picture_bytes(url: str) -> bytes | None:
    """The warm cache's copy of one address, by the router's own naming (sha256 of the url)."""
    key = hashlib.sha256(url.encode()).hexdigest()
    for path in sorted(PICTURE_CACHE.glob(f"{key}.*")):
        try:
            return path.read_bytes()
        except OSError:
            return None
    return None


def on_red(rgba: Image.Image, width: int) -> Image.Image:
    """The cut-out drawn at `width` px on flat red."""
    height = max(1, round(rgba.height * width / rgba.width))
    drawn = rgba.resize((width, height), Image.Resampling.LANCZOS)
    ground = Image.new("RGB", drawn.size, RED)
    ground.paste(drawn, (0, 0), drawn)
    return ground


def label(image: Image.Image, text: str) -> Image.Image:
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, min(image.width, 8 + 6 * len(text)), 15), fill=(255, 255, 255))
    draw.text((3, 3), text, fill=(0, 0, 0))
    return image


def old_mask(body: bytes, size: tuple[int, int]) -> tuple[Image.Image, int]:
    """Today's mask, through the engine's own code, as an alpha the size of the picture."""
    found = subject_of(body)
    shape = (size[0], size[1])
    if found is None:
        return Image.new("L", shape, 0), MASK_COLUMNS
    with Image.open(io.BytesIO(base64.b64decode(found.mask))) as small:
        columns = small.width
        alpha = small.convert("L").resize(shape, Image.Resampling.BILINEAR)
    return alpha, columns


def red_green(out: Path) -> int:
    """The 12: today's mask at its stated hold above the new offer at its measured hold."""
    cells: list[Image.Image | None] = []
    facts: list[dict[str, Any]] = []
    stderr = []
    for path in sorted(assets_dir().glob("*.jpg")):
        body = path.read_bytes()
        with Image.open(io.BytesIO(body)) as opened:
            picture = opened.convert("RGB")
        width, height = picture.size
        alpha_old, columns = old_mask(body, (width, height))
        stated = min(columns * OLD_PX_PER_CELL, width)
        row: dict[str, Any] = {
            "picture": path.name,
            "px": [width, height],
            "old_columns": columns,
            "old_stated_px": stated,
        }
        drawn_art = ANIME_KIND if path.name in ANIME else None
        chosen, why = matte.choice(
            url=f"https://example.test/{path.name}", picture_kind=drawn_art, width=width
        )
        if chosen is None:
            row["absent"] = why
            facts.append(row)
            cells.append(None)
            stderr.append(row)
            continue
        key = matte.digest(chosen.model, body)
        stored = CutoutStore.at().read(key)
        if stored is None:
            measured = matte.matte_of(chosen, body)
            if measured is None:
                row["absent"] = "no_subject"
                facts.append(row)
                cells.append(None)
                stderr.append(row)
                continue
            fact = {
                "ramp_px": measured.ramp_px,
                "holds_px": measured.holds_px,
                "px": [measured.px_w, measured.px_h],
            }
            CutoutStore.at().write(key, measured.plate, fact)
            plate = Image.open(io.BytesIO(measured.plate)).convert("RGBA")
            holds = measured.holds_px
            ramp = measured.ramp_px
        else:
            plate_bytes, fact = stored
            plate = Image.open(io.BytesIO(plate_bytes)).convert("RGBA")
            holds = int(fact["holds_px"])
            ramp = float(fact["ramp_px"])
        row.update(
            {
                "model": chosen.model,
                "kind": chosen.kind,
                "cut": chosen.cut,
                "holds_px": holds,
                "ramp_px": ramp,
                "plate_kb": round(len(plate.tobytes()) / 1024),
            }
        )
        facts.append(row)
        old_image = image_old(picture, alpha_old, stated, f"OLD {columns} cols @ {stated}px")
        new_image = on_red(plate, min(CELL, holds))
        new_image = label(new_image, f"NEW {chosen.model} @ {holds}px")
        cell = Image.new("RGB", (CELL, old_image.height + new_image.height + 4), (250, 250, 250))
        cell.paste(old_image, (0, 0))
        cell.paste(new_image, (0, old_image.height + 4))
        cells.append(cell)
    shown: list[Image.Image] = []
    for cell in cells:
        if isinstance(cell, Image.Image):
            shown.append(cell)
    out.mkdir(parents=True, exist_ok=True)
    sheet = grid(shown, CELL)
    sheet.save(out / "red-green.png")
    (out / "red-green.json").write_text(json.dumps(facts, indent=1))
    print(
        json.dumps(
            {
                "mode": "red-green",
                "pictures": len(facts),
                "drawn": len(shown),
                "absent": [one for one in facts if "absent" in one],
                "sheet": str(out / "red-green.png"),
            },
            indent=1,
        )
    )
    return 0


def image_old(picture: Image.Image, alpha: Image.Image, stated: int, text: str) -> Image.Image:
    rgba = picture.convert("RGBA")
    rgba.putalpha(alpha)
    return label(on_red(rgba, min(CELL, stated)), text)


def grid(cells: list[Image.Image], width: int) -> Image.Image:
    height = max(cell.height for cell in cells)
    rows = (len(cells) + ROW - 1) // ROW
    sheet = Image.new("RGB", (ROW * (width + 6), rows * (height + 6)), (250, 250, 250))
    for index, cell in enumerate(cells):
        sheet.paste(cell, ((index % ROW) * (width + 6), (index // ROW) * (height + 6)))
    return sheet


def facts_of(day: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every picture on one measured day, by address and by its photograph's identity.

    A page prints a *rendition*, not the payload's address (`mqdefault.jpg` beside
    `maxresdefault.jpg`), so a picture is also reachable by every address it offers at and by
    `photo_key`. A rendition is a FALLBACK (`rend:` keys): one URL can be a rendition of one
    picture and the picture itself of another, and a first draft that let a rendition overwrite the
    picture's own entry scored a banner against a 960x1200 plate's box — the "45 worse" it reported
    were that bug, not the matte (found re-scoring against the matte's truth, 2 December).
    """
    exact: dict[str, dict[str, Any]] = {}
    rendition: dict[str, dict[str, Any]] = {}
    for item in day.get("items") or []:
        payload = item.get("payload") or {}
        item_id = item.get("item_id")
        images = [payload.get("image"), payload.get("image_extra_large")]
        images.extend(
            block
            for block in payload.get("body") or []
            if isinstance(block, dict) and block.get("kind") == "image"
        )
        for image in images:
            if not isinstance(image, dict) or not isinstance(image.get("url"), str):
                continue
            record = image.get("picture_facts") or {}
            capacity = record.get("capacity") if isinstance(record, dict) else None
            subject = (capacity or {}).get("subject") or image.get("subject")
            if not isinstance(subject, dict):
                continue
            stated = {
                "box": subject.get("box"),
                "figures": subject.get("figures") or (),
                "source": subject.get("source"),
                "px": (image.get("width"), image.get("height")),
            }
            address = image["url"]
            exact[address] = stated
            exact[photo_key(address)] = stated
            if item_id:
                exact[f"item:{item_id}"] = stated
            for one in (capacity or {}).get("renditions") or record.get("renditions") or ():
                other = one.get("url") if isinstance(one, dict) else None
                if isinstance(other, str):
                    rendition.setdefault(f"rend:{other}", stated)
                    rendition.setdefault(f"rend:{photo_key(other)}", stated)
    return {**rendition, **exact}


def plan_pictures(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Every picture a plan draws: its page, its address, and the box it is drawn in."""
    drawn: list[dict[str, Any]] = []
    frames = plan.get("frames") or [{"plan": plan}]
    for frame in frames:
        pages = (frame.get("plan") or {}).get("pages") or []
        for page in pages:
            for primitive in page.get("primitives") or []:
                if primitive.get("type") != "picture" or not primitive.get("src"):
                    continue
                width = primitive.get("w_px") or 0
                height = primitive.get("h_px") or 0
                if width <= 0 or height <= 0:
                    continue
                drawn.append(
                    {
                        "page": page.get("n"),
                        "src": primitive["src"],
                        "aspect": width / height,
                        "drawn_px": width,
                    }
                )
        break
    return drawn


def crops(
    out: Path, plan_path: Path | None, before_path: Path, after_path: Path, *, exact: bool = False
) -> int:
    """Every plate whose crop the new subject box moves, at the aspects the pages actually draw.

    A page's crop is `safe_crop(picture, aspect)`, and the aspect is the layout's. The baseline plan
    states the aspects that night drew (a picture primitive's own width over its height), so this
    measures the crop law at those aspects rather than inventing one. `--exact` reads the pictures
    the plan draws, by item id, at the aspect that page drew: the crops that print. For each it
    states the share each side keeps, worst first, and draws the pair from the warm cache: the
    second consumer's evidence, and the "no crop gets worse" check.
    """
    plan = (
        json.loads(plan_path.read_text()) if plan_path is not None and plan_path.is_file() else None
    )
    aspects = (
        sorted({round(one["aspect"], 2) for one in plan_pictures(plan)})[:8]
        if plan is not None
        else [0.8, 1.5, 1.0]
    )
    before = facts_of(json.loads(before_path.read_text()))
    after = facts_of(json.loads(after_path.read_text()))
    entries: list[tuple[str, float, int | None, dict[str, Any], dict[str, Any]]] = []
    incomparable = 0
    if exact and plan is not None:
        for one in plan_pictures(plan):
            new = _lookup(after, one)
            old = _lookup(before, one)
            if new is None or old is None or old["box"] == new["box"]:
                continue
            if old["px"] != new["px"]:
                incomparable += 1
                continue
            entries.append((one["src"], round(one["aspect"], 3), one["page"], old, new))
    else:
        for address, new in after.items():
            if not address.startswith("http") or address.startswith("rend:"):
                continue
            old = before.get(address)
            if old is None or old["box"] == new["box"]:
                continue
            if old["px"] != new["px"]:
                # The two overlays disagree about the picture's own size: they are not the same
                # picture (a shape's payload states the form it was measured at), and a crop window
                # computed on one cannot be compared with a window computed on the other.
                incomparable += 1
                continue
            for aspect in aspects:
                entries.append((address, round(aspect, 3), None, old, new))
    moved: list[dict[str, Any]] = []
    for address, aspect, page, old, new in entries:
        old_picture = picture_from(address, old)
        new_picture = picture_from(address, new)
        if old_picture is None or new_picture is None:
            continue
        trust_before, trust_after = subject_trust(old_picture), subject_trust(new_picture)
        # The crop law acts only on a subject it trusts: a banner whose box is made of words, or a
        # mark by its kind, changes nothing the page draws, so its plane is not a moved crop.
        if not (trust_before.trusted or trust_after.trusted):
            continue
        # Score BOTH crops against the matte's own subject, which is the better truth: the old box
        # is a 320 px saliency answer, so "the old crop kept the old box" says nothing about whether
        # the new crop cut a figure. `kept_own_*` keeps the old reading for the record.
        truth = new["box"]
        kept_before = kept_share(truth, safe_crop(old_picture, aspect))
        kept_after = kept_share(truth, safe_crop(new_picture, aspect))
        moved.append(
            {
                "page": page,
                "src": address,
                "aspect": aspect,
                "kept_before": round(kept_before, 3),
                "kept_after": round(kept_after, 3),
                "kept_own_before": round(kept_share(old["box"], safe_crop(old_picture, aspect)), 3),
                "kept_own_after": round(kept_share(new["box"], safe_crop(new_picture, aspect)), 3),
                "trust_before": trust_before.why,
                "trust_after": trust_after.why,
                "source": new.get("source"),
            }
        )
    moved.sort(key=lambda one: one["kept_after"] - one["kept_before"])
    drawn_cells: list[Image.Image] = []
    for one in moved[:24]:
        body = picture_bytes(one["src"])
        if body is None:
            continue
        with Image.open(io.BytesIO(body)) as opened:
            picture = opened.convert("RGB")
        pair = next(
            (entry for entry in entries if entry[0] == one["src"] and entry[1] == one["aspect"]),
            None,
        )
        if pair is None:
            continue
        drawn_cells.append(
            crop_pair(
                picture,
                pair[3]["box"],
                pair[4]["box"],
                one["aspect"],
                f"before: matte {one['kept_before']:.2f} / own {one['kept_own_before']:.2f}",
                f"after: matte {one['kept_after']:.2f} / own {one['kept_own_after']:.2f}",
            )
        )
    out.mkdir(parents=True, exist_ok=True)
    if drawn_cells:
        grid(drawn_cells, CELL).save(out / "crops.png")
    (out / "crops.json").write_text(json.dumps(moved, indent=1))
    worse = [one for one in moved if one["kept_after"] < one["kept_before"] - 0.005]
    better = [one for one in moved if one["kept_after"] > one["kept_before"] + 0.005]
    print(
        json.dumps(
            {
                "mode": "crops",
                "exact": exact,
                "pictures": len({one["src"] for one in moved}),
                "aspects": [round(one, 2) for one in aspects],
                "planes": len(moved),
                "incomparable": incomparable,
                "worse": len(worse),
                "better": len(better),
                "drawn": len(drawn_cells),
                "worst_before": min((one["kept_before"] for one in moved), default=None),
                "worst_after": min((one["kept_after"] for one in moved), default=None),
                "sheet": str(out / "crops.png") if drawn_cells else None,
            },
            indent=1,
        )
    )
    for one in moved[:12]:
        print(json.dumps(one))
    return 0


def own_planes(
    out: Path,
    before_path: Path,
    after_path: Path,
    *,
    plan_path: Path | None = None,
    limit: int = 3,
) -> int:
    """The planes a first draft called "worse", each scored BOTH ways, drawn at 100 %.

    A plane is "worse against its own box" when the new crop keeps less of the new box than the old
    crop kept of the old box: that compares two different measurements, so it is a difference, not a
    regression. The same plane scored against the matte's box (the better truth) is what a reader
    sees. This mode prints both numbers and draws the `limit` worst, so the eye can name the cause.
    """
    aspects = [0.7, 1.5, 1.0]
    if plan_path is not None and plan_path.is_file():
        plan = json.loads(plan_path.read_text())
        stated = sorted({round(one["aspect"], 2) for one in plan_pictures(plan)})
        aspects = (stated or aspects)[:8]
    before = facts_of(json.loads(before_path.read_text()))
    after = facts_of(json.loads(after_path.read_text()))
    planes: list[dict[str, Any]] = []
    for address, new in after.items():
        if not address.startswith("http") or address.startswith("rend:"):
            continue
        old = before.get(address)
        if old is None or old["box"] == new["box"]:
            continue
        old_picture, new_picture = picture_from(address, old), picture_from(address, new)
        if old_picture is None or new_picture is None:
            continue
        # The aspect the page draws is what makes a wide plate "worse": at 2:1 everything fits.
        # A plane is stated at the aspect where the two readings disagree most.
        worst: dict[str, Any] | None = None
        for aspect in aspects:
            candidate: dict[str, Any] = {
                "src": address,
                "aspect": round(aspect, 3),
                "same_picture": old["px"] == new["px"],
                "px_before": list(old["px"]),
                "px_after": list(new["px"]),
                "box_before": old["box"],
                "box_after": new["box"],
                "own_before": round(kept_share(old["box"], safe_crop(old_picture, aspect)), 3),
                "own_after": round(kept_share(new["box"], safe_crop(new_picture, aspect)), 3),
                "matte_before": round(kept_share(new["box"], safe_crop(old_picture, aspect)), 3),
                "matte_after": round(kept_share(new["box"], safe_crop(new_picture, aspect)), 3),
            }
            if worst is None or (candidate["own_after"] - candidate["own_before"]) < (
                worst["own_after"] - worst["own_before"]
            ):
                worst = candidate
        if worst is not None:
            planes.append(worst)
    planes.sort(key=lambda one: one["own_after"] - one["own_before"])
    out.mkdir(parents=True, exist_ok=True)
    drawn: list[Image.Image] = []
    for one in planes[:limit]:
        body = picture_bytes(one["src"])
        if body is None:
            continue
        with Image.open(io.BytesIO(body)) as opened:
            picture = opened.convert("RGB")
        aspect = one["aspect"]
        drawn.append(
            crop_pair(
                picture,
                one["box_before"],
                one["box_after"],
                aspect,
                f"before own {one['own_before']:.2f} / matte {one['matte_before']:.2f}",
                f"after own {one['own_after']:.2f} / matte {one['matte_after']:.2f}",
            )
        )
    if drawn:
        grid(drawn, CELL).save(out / "own-crops.png")
    (out / "own-crops.json").write_text(json.dumps(planes[:12], indent=1))
    print(
        json.dumps(
            {
                "mode": "own-planes",
                "planes": len(planes),
                "same_picture": sum(1 for one in planes if one["same_picture"]),
                "worse_by_own": sum(
                    1 for one in planes if one["own_after"] < one["own_before"] - 0.005
                ),
                "worse_by_matte": sum(
                    1
                    for one in planes
                    if one["same_picture"] and one["matte_after"] < one["matte_before"] - 0.005
                ),
                "sheet": str(out / "own-crops.png") if drawn else None,
            },
            indent=1,
        )
    )
    for one in planes[:limit]:
        print(json.dumps(one))
    return 0


def _lookup(index: dict[str, dict[str, Any]], drawn: dict[str, Any]) -> dict[str, Any] | None:
    """One plan picture's facts in an overlay: by item, by address, then a rendition."""
    item = drawn.get("item")
    keys = (f"item:{item}" if item else None, drawn["src"], photo_key(drawn["src"]))
    for key in keys:
        if key and key in index:
            return index[key]
    for key in keys:
        if key and f"rend:{key}" in index:
            return index[f"rend:{key}"]
    return None


def picture_from(url: str, facts: dict[str, Any]) -> Any:
    """A `Picture` stating one day's facts for one address, for the crop law to read."""
    px = facts.get("px") or (None, None)
    return sized(
        url=url,
        width=px[0] if isinstance(px[0], int) else None,
        height=px[1] if isinstance(px[1], int) else None,
        subject={
            "box": facts["box"],
            "coverage": 0.1,
            "source": facts.get("source") or "subject.mask.u2netp",
            "figures": facts.get("figures") or (),
            "count": len(facts.get("figures") or ()),
        },
    )


def crop_pair(
    picture: Image.Image, box_before: Any, box_after: Any, aspect: float, left: str, right: str
) -> Image.Image:
    """One picture's crop before and after, drawn at the same width."""
    before = _window(picture, box_before, aspect)
    after = _window(picture, box_after, aspect)
    width = CELL
    before = label(before.resize((width, round(before.height * width / before.width))), left)
    after = label(after.resize((width, round(after.height * width / after.width))), right)
    cell = Image.new("RGB", (width, before.height + after.height + 3), (250, 250, 250))
    cell.paste(before, (0, 0))
    cell.paste(after, (0, before.height + 3))
    return cell


def _window(picture: Image.Image, box: Any, aspect: float) -> Image.Image:
    """The largest window of `aspect` inside the picture that keeps `box` as whole as it can."""
    width, height = picture.size
    x0, y0, x1, y1 = (float(value) for value in box)
    subject_w, subject_h = (x1 - x0) * width, (y1 - y0) * height
    if aspect >= width / height:
        crop_w, crop_h = width, round(width / aspect)
    else:
        crop_w, crop_h = round(height * aspect), height
    left = round(min(max(0.0, (x0 * width) - (crop_w - subject_w) / 2), width - crop_w))
    top = round(min(max(0.0, (y0 * height) - (crop_h - subject_h) / 2), height - crop_h))
    return picture.crop((left, top, left + crop_w, top + crop_h))


def nights(out: Path, after: Path) -> int:
    """What one measured night states: offers by model, refusals by code, seconds and megabytes."""
    day = json.loads(after.read_text())
    offers: list[dict[str, Any]] = []
    refusals: dict[str, int] = {}
    for item in day.get("items") or []:
        payload = item.get("payload") or {}
        images = [payload.get("image"), payload.get("image_extra_large")]
        images.extend(
            block
            for block in payload.get("body") or []
            if isinstance(block, dict) and block.get("kind") == "image"
        )
        for image in images:
            if not isinstance(image, dict) or not image.get("url"):
                continue
            record = image.get("picture_facts") or {}
            if not isinstance(record, dict):
                continue
            offer = record.get("cutout")
            if isinstance(offer, dict):
                offers.append(offer)
                continue
            why = record.get("cutout_absent") or "unmeasured"
            refusals[why] = refusals.get(why, 0) + 1
    megabytes = 0.0
    for offer in offers:
        digest = str(offer.get("url", "")).rsplit("/", 1)[-1].split(".")[0]
        try:
            megabytes += CutoutStore.at().path(digest).stat().st_size / 1048576
        except (OSError, ValueError):
            continue
    summary = {
        "mode": "nights",
        "night": day.get("name"),
        "offers": len(offers),
        "by_model": _count(offer.get("model") for offer in offers),
        "by_kind": _count(offer.get("kind") for offer in offers),
        "holds_px": sorted({offer.get("holds_px") for offer in offers if offer.get("holds_px")}),
        "plate_mb": round(megabytes, 1),
        "refusals": dict(sorted(refusals.items())),
    }
    print(json.dumps(summary, indent=1))
    return 0


def _count(values: Any) -> dict[str, int]:
    counted: dict[str, int] = {}
    for value in values:
        counted[str(value)] = counted.get(str(value), 0) + 1
    return dict(sorted(counted.items()))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=("red-green", "crops", "own-planes", "nights"))
    parser.add_argument("--out", default=str(ROOT / "harness-local" / "evidence" / "cutout-sheet"))
    parser.add_argument("--plan", help="the baseline plan whose drawn aspects are measured")
    parser.add_argument("--before", help="the measured overlay before the matte")
    parser.add_argument("--after", help="the measured overlay the matte wrote")
    parser.add_argument(
        "--exact",
        action="store_true",
        help="only the pictures the plan draws, at the aspect that page drew",
    )
    args = parser.parse_args(argv)
    out = Path(args.out).expanduser()
    if args.mode == "red-green":
        return red_green(out)
    if args.mode == "own-planes":
        if not (args.before and args.after):
            parser.error("own-planes needs --before and --after")
        return own_planes(
            out,
            Path(args.before).expanduser(),
            Path(args.after).expanduser(),
            plan_path=Path(args.plan).expanduser() if args.plan else None,
        )
    if args.mode == "nights":
        if not args.after:
            parser.error("nights needs --after")
        return nights(out, Path(args.after).expanduser())
    if not (args.plan and args.before and args.after):
        parser.error("crops needs --plan, --before and --after")
    return crops(
        out,
        Path(args.plan).expanduser(),
        Path(args.before).expanduser(),
        Path(args.after).expanduser(),
        exact=args.exact,
    )


if __name__ == "__main__":
    raise SystemExit(main())
