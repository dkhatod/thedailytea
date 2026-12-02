"""Draw N named picture rows: the crop law at its base and the law now, beside each other.

A picture probe's real question is "does the crop I draw show what the picture is OF?", and the only
honest answer is the crop's own pixels, before and after, at the aspects a plate draws. This module
is that sheet, once: rows come from `overlays.load_pictures` + `overlays.resolve`, the bytes from
`overlays.Ledger`, the two laws from `legacy_crop` (the frozen base law) and `crop_of` (the law
now).

    uv run python …/_shared/picture_sheet.py --cases …/sc1/cases.py --tag after --out …/sc1/plates

Each row prints: the frame with the subject box (green) and the mattering lettering (amber), with
the
law's crop box; then the crop's own pixels at each aspect, with the subject box where it lands, the
share of the subject the crop keeps, and the law's reason. A picture the law prints whole is drawn
fitted inside the aspect on paper, which is what the plate does with it.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

#: Pillow 10 moved the resampling filters onto `Image.Resampling`; the old names are gone from
#: `Image` itself, so the file names the one filter it uses where the library states it.
LANCZOS = Image.Resampling.LANCZOS

# The script is run as a file (`scripts/picture_kit/picture_sheet.py`), so the root that holds
# `scripts/` is what makes its own package importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.picture_kit.overlays import (
    EVIDENCE,
    Ledger,
    Row,
    load_pictures,
    resolve,
)

from app.curated.contracts.picture_facts import of
from app.curated.facts.picture_crop import crop_of

#: The two boxes a plate draws in Edition 1: a landscape plate and a portrait one.
ASPECTS = ((3 / 2, "3:2", (214, 69, 65)), (4 / 5, "4:5", (58, 110, 200)))

PAPER = (244, 239, 230)
INK = (26, 26, 30)
PANEL_MAX_W = 520
GAP = 8
FONT = ImageFont.load_default(size=13)
FONT_SMALL = ImageFont.load_default(size=12)


def legacy_crop(picture, aspect: float) -> tuple[float, float, float, float]:
    """`facts.pictures.safe_crop` at base `4eb60090`, frozen: focus-following, subject-blind.

    The "before" column must not drift with the code it is compared against, so the old law is
    written down here rather than called.
    """
    capacity = of(picture).capacity
    focus = capacity.focus or (0.5, 0.5)
    frame_aspect = (capacity.px_w or 1) / (capacity.px_h or 1)
    if aspect <= 0 or frame_aspect <= 0:
        return (0.0, 0.0, 1.0, 1.0)

    def edge(start: float, size: float) -> float:
        return min(max(0.0, start), max(0.0, 1.0 - size))

    if aspect >= frame_aspect:
        height = frame_aspect / aspect
        y0 = edge(focus[1] - height / 2, height)
        return (0.0, y0, 1.0, y0 + height)
    width = aspect / frame_aspect
    x0 = edge(focus[0] - width / 2, width)
    return (x0, 0.0, x0 + width, 1.0)


def law_of(tag: str):
    """The crop law this sheet draws: the frozen base, or the module's own."""
    if tag == "before":
        return lambda picture, aspect: (legacy_crop(picture, aspect), None, "cover")
    return lambda picture, aspect: (
        crop_of(picture, aspect).box,
        crop_of(picture, aspect).reason.code,
        crop_of(picture, aspect).fit,
    )


def kept_share(box, crop) -> float:
    """The share of a box's own area a crop keeps, from 0 to 1 (the area, not the width)."""
    width = max(0.0, min(box[2], crop[2]) - max(box[0], crop[0]))
    height = max(0.0, min(box[3], crop[3]) - max(box[1], crop[1]))
    area = (box[2] - box[0]) * (box[3] - box[1])
    return round(width * height / area, 3) if area > 0 else 1.0


def counts(rows: list[Row], aspects=ASPECTS) -> dict[str, dict[str, int]]:
    """How many crops keep the subject whole (>= 0.99), and how many print it whole, per aspect."""
    out: dict[str, dict[str, int]] = {}
    for aspect, name, _colour in aspects:
        measured = {"pictures": 0, "subject whole": 0, "fit whole": 0}
        for row in rows:
            subject = of(row.picture).capacity.subject
            _box, _code, fit = law_of("after")(row.picture, aspect)
            measured["pictures"] += 1
            measured["fit whole"] += fit == "whole"
            if subject is not None:
                measured["subject whole"] += (
                    kept_share(subject.box, crop_of(row.picture, aspect).box) >= 0.99
                )
        out[name] = measured
    return out


def _scaled(image: Image.Image, height: int) -> Image.Image:
    width = max(1, round(image.width * height / image.height))
    if width > PANEL_MAX_W:
        return image.resize(
            (PANEL_MAX_W, max(1, round(image.height * PANEL_MAX_W / image.width))), LANCZOS
        )
    return image.resize((width, height), LANCZOS)


def _px(box, size: tuple[int, int]) -> tuple[int, int, int, int]:
    width, height = size
    return (
        round(box[0] * width),
        round(box[1] * height),
        round(box[2] * width),
        round(box[3] * height),
    )


def _frame_panel(picture, image: Image.Image, panel_h: int, law) -> Image.Image:
    panel = _scaled(image, panel_h)
    pen = ImageDraw.Draw(panel, "RGBA")
    for one in of(picture).capacity.baked_text:
        pen.rectangle(_px(one, panel.size), outline=(240, 176, 60, 255), width=2)
    subject = of(picture).capacity.subject
    if subject is not None:
        pen.rectangle(_px(subject.box, panel.size), outline=(60, 200, 120, 255), width=3)
    for aspect, _name, colour in ASPECTS:
        box, _code, _fit = law(picture, aspect)
        if box != (0.0, 0.0, 1.0, 1.0):
            pen.rectangle(_px(box, panel.size), outline=(*colour, 255), width=2)
    return panel


def _crop_panel(
    picture, image: Image.Image, aspect: float, panel_h: int, law, name: str
) -> Image.Image:
    box, code, fit = law(picture, aspect)
    subject = of(picture).capacity.subject
    kept = kept_share(subject.box, box) if subject is not None else None
    x0, y0, x1, y1 = box
    if fit == "whole":
        # What the plate prints: the picture's own aspect on paper, never cut.
        inner_w = max(1, round(image.width * panel_h / image.height))
        panel = Image.new("RGB", (max(inner_w, round(panel_h * aspect)), panel_h), PAPER)
        panel.paste(image.resize((inner_w, panel_h), LANCZOS), ((panel.width - inner_w) // 2, 0))
        drawn = ImageDraw.Draw(panel)
        if subject is not None:
            ox = (panel.width - inner_w) // 2
            drawn.rectangle(
                (
                    round(subject.box[0] * inner_w) + ox,
                    round(subject.box[1] * panel_h),
                    round(subject.box[2] * inner_w) + ox,
                    round(subject.box[3] * panel_h),
                ),
                outline=(60, 200, 120),
                width=3,
            )
        kept = 1.0
    else:
        left, top = round(x0 * image.width), round(y0 * image.height)
        right, bottom = round(x1 * image.width), round(y1 * image.height)
        panel = _scaled(
            image.crop((left, top, max(left + 1, right), max(top + 1, bottom))), panel_h
        )
        drawn = ImageDraw.Draw(panel)
        if subject is not None:
            sx0 = (subject.box[0] - x0) / max(1e-9, x1 - x0)
            sx1 = (subject.box[2] - x0) / max(1e-9, x1 - x0)
            sy0 = (subject.box[1] - y0) / max(1e-9, y1 - y0)
            sy1 = (subject.box[3] - y0) / max(1e-9, y1 - y0)
            drawn.rectangle(
                (
                    round(sx0 * panel.width),
                    round(sy0 * panel.height),
                    round(sx1 * panel.width),
                    round(sy1 * panel.height),
                ),
                outline=(60, 200, 120),
                width=3,
            )
    band = Image.new("RGB", (panel.width, 20), INK)
    words = name
    if kept is not None:
        words += f"  kept {kept:.2f}"
    if fit == "whole":
        words += "  FIT WHOLE"
    if code is not None and code != "crop.subject":
        words += f"  {code.removeprefix('crop.')}"
    ImageDraw.Draw(band).text((4, 3), words[:90], fill=(240, 240, 240), font=FONT_SMALL)
    page = Image.new("RGB", (panel.width, panel.height + band.height), INK)
    page.paste(band, (0, 0))
    page.paste(panel, (0, band.height))
    return page


def row(picture, label: str, image: Image.Image, tag: str, panel_h: int) -> Image.Image:
    law = law_of(tag)
    panels = [_frame_panel(picture, image, panel_h, law)]
    codes = []
    for aspect, name, _colour in ASPECTS:
        _box, code, _fit = law(picture, aspect)
        codes.append(code)
        panels.append(_crop_panel(picture, image, aspect, panel_h, law, name))
    subject = of(picture).capacity.subject
    words = (
        f"{label}   ·  subject "
        f"{'none' if subject is None else f'cov {subject.coverage} cnt {subject.count}'}"
        f"  ·  lettering {len(of(picture).capacity.baked_text)}"
    )
    if any(code for code in codes):
        words += "  ·  " + " / ".join(str(code) for code in codes)
    rows_width = sum(one.width for one in panels) + GAP * (len(panels) - 1)
    band = Image.new("RGB", (max(rows_width, 400), 22), (16, 16, 20))
    ImageDraw.Draw(band).text((4, 4), words[:180], fill=(255, 214, 120), font=FONT)
    page = Image.new("RGB", (band.width, band.height + panel_h + 20 + GAP), (16, 16, 20))
    page.paste(band, (0, 0))
    x = 0
    for one in panels:
        page.paste(one, (x, band.height))
        x += one.width + GAP
    return page


def sheet(
    rows: list[Row],
    out: Path,
    tag: str,
    per_sheet: int = 3,
    panel_h: int = 330,
    ledger: Ledger | None = None,
) -> list[Path]:
    """Draw every row that has bytes, `per_sheet` rows to a PNG, and state the reads it spent."""
    out.mkdir(parents=True, exist_ok=True)
    ledger = ledger or Ledger()
    pages: list[Image.Image] = []
    drawn = 0
    for one in rows:
        image = ledger.fetch(str(one.picture.url))  # type: ignore[attr-defined]
        if image is None:
            print(f"skip (no bytes): {one.title}", file=sys.stderr)
            continue
        pages.append(row(one.picture, one.title or one.slot, image, tag, panel_h))
        drawn += 1
    paths: list[Path] = []
    for start in range(0, len(pages), per_sheet):
        chunk = pages[start : start + per_sheet]
        width = max(page.width for page in chunk)
        page = Image.new("RGB", (width, sum(one.height for one in chunk)), (16, 16, 20))
        offset = 0
        for one in chunk:
            page.paste(one, (0, offset))
            offset += one.height
        path = out / f"{tag}-{start // per_sheet + 1}.png"
        page.save(path)
        paths.append(path)
        print(f"{path}  {len(chunk)} rows  {page.width}x{page.height}")
    print(json.dumps({"tag": tag, "rows": drawn, "sheets": len(paths), "reads": ledger.spent()}))
    return paths


def cases_of(path: Path) -> tuple[tuple[str, str, str], ...]:
    """The `CASES` list a probe's case file states."""
    spec = importlib.util.spec_from_file_location("cases", path)
    if not (spec and spec.loader):
        raise SystemExit(f"not a module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CASES


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Draw named picture rows before/after the crop law."
    )
    parser.add_argument("--cases", type=Path, help="a .py stating CASES = ((label, day, url), ...)")
    parser.add_argument("--tag", choices=("before", "after"), required=True)
    parser.add_argument("--out", type=Path, default=EVIDENCE / "picture-sheet")
    parser.add_argument("--per-sheet", type=int, default=3)
    parser.add_argument("--panel-h", type=int, default=330)
    args = parser.parse_args(argv)
    rows = load_pictures()
    if args.cases is not None:
        rows = resolve(rows, cases_of(args.cases))
    sheet(rows, args.out, args.tag, args.per_sheet, args.panel_h)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
