"""Where a page sits on the shooter's sheet, and how many quotations it sets large.

Two facts every art lane rebuilt by hand until 14 December 2026: the crop arithmetic (pad +
column and row, at the shooter's own numbers) and the per-page count of display quotes. Both
are read from the reel's own files — the shoot manifest states the grid and the pixel size, the
composed plan states the primitives — so this module learns no day, no style and no rule of its
own. `sheet_geometry` still owns the geometry; this is the door a person knocks on.

    uv run python scripts/edition_reel/pages.py --day day-2026-12-01 --frame a4
    uv run python scripts/edition_reel/pages.py --day day-2026-12-01 --frame a4 --page 26 \
        --png /tmp/page26.png

`--reel` defaults to the review station's latest reel (`harness-local/evidence/edition-reel/
latest`); a worktree that does not carry it passes its own path.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "edition_reel"))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "backend"))

import sheet_geometry  # noqa: E402
from found_nothing import found_nothing  # noqa: E402  # pyrefly: ignore[missing-import]

DEFAULT_REEL = REPO / "harness-local" / "evidence" / "edition-reel" / "latest"

#: A page foot this empty is slack a reader sees as a hole, not as air (`critic.space.slack`).
SLACK_NOTICEABLE_PX = 200


def sheet_entry(reel: Path, day: str, frame: str) -> dict[str, Any]:
    """The shooter's manifest row for one day and frame, refused by name when it is absent."""
    manifest = Path(reel) / "shoot-manifest.json"
    for entry in json.loads(manifest.read_text()):
        if entry.get("day") == day and entry.get("frame") == frame:
            return entry
    raise KeyError(f"the reel {Path(reel)} shot no `{day}` at `{frame}`")


def frame_height(frame: str) -> int:
    """How tall one page is in this frame, from the style the reel composed with."""
    from app.curated.styles import load_style

    return next(one.height_px for one in load_style().frames if one.frame_id == frame)


def page_crop_for(
    reel: Path, day: str, frame: str, n: int, *, height_px: int | None = None
) -> tuple[int, int, int, int]:
    """Where page `n` (1-based) sits on the sheet: its top-left corner and its size, native px."""
    entry = sheet_entry(reel, day, frame)
    height = frame_height(frame) if height_px is None else height_px
    grid = entry["grid"]
    pad = sheet_geometry.sheet_pad(
        grid, sheet=tuple(entry["pixel_size"]), pages=int(entry["pages"]), height_px=height
    )
    return sheet_geometry.page_crop(grid, height, n - 1, pad)


def plan_of(reel: Path, day: str, frame: str) -> dict[str, Any]:
    """One day's composed plan, as the reel stored it."""
    return json.loads((Path(reel) / f"{day}-{frame}.json").read_text())


def display_quotes(page: dict[str, Any]) -> dict[str, int]:
    """Each item's display-quote count on one page: a `body:` group that prints a rule.

    The rule is the mark, and it is the mark on both sides of the ruling of 14 December 2026: a
    `quote-block` is rule, text, rule, a paragraph prints no rule and an inline quotation prints
    its words through the paragraph. The `kind` a store built after that date also carries (so
    the critic can name the block) is deliberately *not* required here, because a sheet composed
    before it has no kinds and a before/after measurement must read both with one eye.
    """
    found: dict[str, set[int]] = defaultdict(set)
    for primitive in page.get("primitives") or []:
        group = primitive.get("group_id") or ""
        block = primitive.get("block_index")
        if primitive.get("type") != "rule" or block is None or not group.startswith("body:"):
            continue
        found[primitive.get("item_id") or ""].add(int(block))
    return {item: len(blocks) for item, blocks in sorted(found.items())}


def quote_counts(plan: dict[str, Any]) -> list[tuple[int, str, int]]:
    """Every page's display quotes, per item: `(page number, item, count)`, in print order."""
    return [
        (int(page["n"]), item, count)
        for page in plan.get("pages") or []
        for item, count in display_quotes(page).items()
    ]


def quotes_by_item(plan: dict[str, Any]) -> dict[str, int]:
    """How many display quotes each story shows across the whole edition."""
    totals: dict[str, int] = defaultdict(int)
    for _, item, count in quote_counts(plan):
        totals[item] += count
    return dict(sorted(totals.items()))


def slack_total(plan: dict[str, Any]) -> tuple[int, int, int]:
    """The sheet's feet: total slack, the worst page, and the pages a reader sees as a hole."""
    slack = [int(page.get("slack_px") or 0) for page in plan.get("pages") or []]
    if not slack:
        return (0, 0, 0)
    return (sum(slack), max(slack), sum(1 for one in slack if one > SLACK_NOTICEABLE_PX))


def crop_png(reel: Path, day: str, frame: str, n: int, out: Path) -> Path:
    """Write page `n` of the sheet to `out`, at native size: the page, not the sheet."""
    from PIL import Image

    sheet = Image.open(Path(reel) / f"{day}-{frame}.png")
    x, y, w, h = page_crop_for(reel, day, frame, n)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.crop((x, y, x + w, y + h)).save(out)
    return out


def report(plan: dict[str, Any], *, page: int | None = None, top: int = 0) -> str:
    """A page's quotes and the sheet's feet, in the words a lane pastes into a report."""
    lines: list[str] = []
    for number, item, count in quote_counts(plan):
        if page is None or number == page:
            lines.append(f"page {number:>3}: {item} sets {count} quotation(s) large")
    ranked = sorted(quotes_by_item(plan).items(), key=lambda pair: -pair[1])
    shown = ranked if top <= 0 else ranked[:top]
    lines.extend(
        f"item {item}: {count} large quotation(s) over the edition" for item, count in shown
    )
    total, worst, over = slack_total(plan)
    lines.append(
        f"slack: {total} px over {len(plan.get('pages') or [])} pages, worst page {worst} px, "
        f"{over} page(s) over {SLACK_NOTICEABLE_PX} px"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reel", default=str(DEFAULT_REEL))
    parser.add_argument("--day", required=True)
    parser.add_argument("--frame", default="a4")
    parser.add_argument("--page", type=int, default=None, help="one page's quotations")
    parser.add_argument("--png", default=None, help="write this page, cropped, to a PNG")
    parser.add_argument("--crop", action="store_true", help="print the page's crop rectangle")
    args = parser.parse_args(argv)
    reel = Path(args.reel).resolve()
    if args.crop and args.page is not None:
        print(page_crop_for(reel, args.day, args.frame, args.page))
    if args.png is not None and args.page is not None:
        print(f"png: {crop_png(reel, args.day, args.frame, args.page, Path(args.png).resolve())}")
    plan = plan_of(reel, args.day, args.frame)
    if args.page is not None and not any(n == args.page for n, _, _ in quote_counts(plan)):
        print(found_nothing(f"page {args.page} of {args.day}, frame {args.frame}"))
    print(report(plan, page=args.page))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
