"""The art director's loop: edit a style file, see checked real spreads.

One command watches `styles/magazine/*.json`. On save it recomposes the named days with
the product's own station, shoots them offline with the reel's existing shooter, and writes
one auto-refreshing page: cover, contents, first News spread, Watching and More per day at
100%, a route table, and a check table. Style errors are typed for a designer.

The page server is stdlib only. The shooter is the reel's `shoot.mjs`; the loop does not
start a second browser or fetch a picture. It reads the shooter's grid from its manifest,
so a crop is a view of the printed sheet, not a second layout.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import struct
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "backend"))

from compose_days import engine_key, style_sha256  # noqa: E402
from reel import FRAMES, free_port, reuse_or_compose  # noqa: E402
from release_checks import release_rows  # noqa: E402
from routes_fired import routes_report  # noqa: E402

from app.curated.contracts.common import contrast_ratio, luminance  # noqa: E402
from app.curated.contracts.page_plan import Palette  # noqa: E402
from app.curated.critic.contrast import (  # noqa: E402
    DISPLAY_FLOOR,
    DISPLAY_PX,
    TEXT_FLOOR,
    _text_colour,
)
from app.curated.styles import _style_document, load_style  # noqa: E402

STYLES = REPO / "backend/app/curated/styles/magazine"
DEFAULT_OUT = REPO / "harness-local/evidence/house-frame/loop"
DEFAULT_CACHE = REPO / "harness-local/cache/edition-reel-pictures"
DEV_WORDS = re.compile(r"\b(study|round|rung|notan)\b|k__", re.IGNORECASE)
#: A real headline may say "Final Round"; only furniture words are dev text.
FURNITURE_ROLES = frozenset({"label", "folio", "credit", "marks", "note", "kicker", "meta"})


def targets(plan: dict[str, Any]) -> dict[str, int | None]:
    """Which printed page holds each frame the loop shows; absent means not printed."""
    pages = plan.get("pages", [])

    def find(predicate: Any) -> int | None:
        return next((i for i, page in enumerate(pages) if predicate(page)), None)

    return {
        "cover": find(lambda p: p.get("section") == "cover" or p.get("role") == "cover"),
        "contents": find(lambda p: p.get("section") == "contents" or p.get("role") == "contents"),
        # The first page a reader meets a story on: a main's lead, an article, or the
        # plate and briefing a day prints when no article may open it.
        "news": find(
            lambda p: p.get("section") in ("lead", "news", "article", "exhibit", "briefing")
        ),
        "watching": find(lambda p: str(p.get("section", "")).startswith("watch")),
        "more": find(lambda p: p.get("section") == "more"),
    }


def sheet_pad(
    grid: dict[str, Any], *, sheet: tuple[int, int], pages: int, height_px: int
) -> tuple[int, int]:
    """The shooter's real pad: its manifest value, else measured from the PNG.

    The CSS pad in shoot.mjs is 24 px, but the captured viewport adds 25 px of
    horizontal chrome; the manifest's `pad` is the authority when it states one.
    Measuring both axes from the sheet keeps an older manifest honest too.
    """
    stated = grid.get("pad")
    if isinstance(stated, dict):
        return int(stated["x"]), int(stated["y"])
    if isinstance(stated, (int, float)):
        return int(stated), int(stated)
    columns = max(1, int(grid.get("columns", 1)))
    width = int(grid["width"])
    gap = int(grid.get("gap", 0))
    # The shooter's viewport has a 2560 px floor: its manifest may state more
    # strips than fit at this frame width. The sheet itself is the authority.
    columns = min(columns, max(1, sheet[0] // max(1, width + gap)))

    def fitted(total: int, most: int, size: int) -> tuple[int, float]:
        # A stale manifest can state one more strip than the sheet holds. Pick the
        # strip count whose pad is a plausible viewport margin, never a negative one.
        options = [
            (count, (total - (count * size + (count - 1) * gap)) / 2)
            for count in range(1, most + 1)
        ]
        viable = [(count, pad) for count, pad in options if pad >= 0]
        if not viable:
            raise ValueError(f"sheet {total} does not fit the grid {grid}")
        plausible = [(count, pad) for count, pad in viable if pad <= 80]
        return (plausible or viable)[-1]

    used_columns, x = fitted(sheet[0], columns, width)
    rows = max(
        1,
        min(
            (pages + used_columns - 1) // used_columns,
            sheet[1] // max(1, height_px + gap),
        ),
    )
    _used_rows, y = fitted(sheet[1], rows, height_px)
    return round(x), round(y)


def page_crop(
    grid: dict[str, Any], height_px: int, index: int, pad: tuple[int, int]
) -> tuple[int, int, int, int]:
    """Where a page sits in the shooter's sheet, in native pixels."""
    columns = max(1, int(grid.get("columns", 1)))
    width = int(grid["width"])
    gap = int(grid.get("gap", 0))
    return (
        pad[0] + (index % columns) * (width + gap),
        pad[1] + (index // columns) * (height_px + gap),
        width,
        height_px,
    )


def dead_area(plan: dict[str, Any]) -> list[str]:
    """Pages that leave more than a quarter of their body box empty, last page exempt."""
    frame = next(
        (one for one in load_style().frames if one.frame_id == plan.get("frame_id", "a4")), None
    )
    if frame is None:
        return []
    top, foot = frame.margin_top_px, frame.height_px - frame.margin_bottom_px
    room = foot - top
    if room <= 0:
        return []
    pages = plan.get("pages", [])
    hollow: list[str] = []
    for page in pages[:-1]:
        if page.get("role") in ("cover", "contents", "colophon"):
            continue
        if str(page.get("section", "")) in ("more", "end"):
            continue
        ink = [
            primitive.get("y_px", 0) + primitive.get("h_px", 0)
            for primitive in page.get("primitives", [])
            if primitive.get("role") != "folio" and primitive.get("y_px", 0) < foot - 30
        ]
        bottom = max(ink, default=top)
        dead = (foot - bottom) / room
        if dead > 0.25:
            hollow.append(f"p{page.get('n', 0)} {dead:.0%} empty")
    return hollow


#: A body group's prose: the blocks a reader reads inside the cut. A heading is a
#: subhead, and a source's repeated title never prints, so neither is promised here.
BODY_PROSE_KINDS = frozenset({"paragraph", "list", "quote"})


def cut_body_words(body: dict[str, Any]) -> int:
    """The words of the prose the record's chosen ending promises to print.

    The record names the block it ended at; the promise is that block prefix's prose.
    The editor's own `body_words` also counts the source's repeated title heading, so
    it is an estimate of the cut, never the figure the page must reach.

    `end_block` is a block index in the item's body, and `blocks` is the cut's prefix
    from `start_block`: indexing the prefix with a body index promises `start_block`
    blocks too many whenever the frame ends before the editor's own end (30 Nov 2026).
    """
    cut = body.get("cut") or {}
    blocks = cut.get("blocks") or []
    end = body.get("end_block")
    if not blocks or end is None:
        return int(cut.get("body_words") or 0)
    indices = [int(one) for one in (cut.get("block_indices") or [])]
    stop = (
        indices.index(int(end)) + 1
        if int(end) in indices
        else max(0, int(end) - int(cut.get("start_block") or 0) + 1)
    )
    return sum(
        int(block.get("words") or 0)
        for block in blocks[:stop]
        if block.get("kind") in BODY_PROSE_KINDS
    )


def picture_ink_rows(manifest: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per frame: whether every picture the page asked for was drawn.

    The shooter is offline by design (`reel.py warm` is the one network tier), so a study run
    without a warm can print empty boxes and every other row still passes. This row states
    the ink: `broken` images are a FAIL with the count (F2/ruling 9).
    """
    rows: list[dict[str, Any]] = []
    for entry in manifest:
        pictures = entry.get("pictures") or {}
        broken = int(pictures.get("broken") or 0)
        printed = int(pictures.get("printed") or 0)
        rows.append(
            {
                "day": str(entry.get("day", "")),
                "frame": str(entry.get("frame", "")),
                "check": "picture_ink",
                "status": "FAIL" if broken else "PASS",
                "detail": f"{printed} printed, {broken} broken (offline cache)"
                if broken
                else f"{printed} printed, none broken",
            }
        )
    return rows


#: The groups a story's own reading prints in (the desk line's own authority).
STORY_READING_GROUPS = ("body:", "preview:", "rundown:")


def _desk_minutes(plan: dict[str, Any]) -> list[str]:
    """Every desk line whose figure is not the one the ledger states for it (Q1, ruling 10).

    One fact printed once: the desk's minutes are the reading words its stories print
    (`desk_more_count._shown_minutes`, which sums them), and the line prints that number. The
    falsifier compares what the line says with the keyed figure it carries, so a line cannot
    drift from the ledger it reads.
    """
    failures: list[str] = []
    for page in plan.get("pages", []):
        for primitive in page.get("primitives", []):
            group = str(primitive.get("group_id") or "")
            if not group.startswith("desk:"):
                continue
            desk_id = group.split(":", 2)[1]
            numbers = {
                number.get("key"): number.get("value") for number in primitive.get("numbers", [])
            }
            stated_minutes = numbers.get(f"desk.{desk_id}.shown_minutes")
            stated_count = numbers.get(f"desk.{desk_id}.shown")
            if stated_minutes is None:
                continue
            text = " ".join(line.get("text", "") for line in primitive.get("lines", []))
            match = re.search(r"([0-9]+)\s+stor(?:y|ies)", text)
            count = int(match.group(1)) if match else None
            if count is not None and stated_count is not None and count != int(stated_count):
                failures.append(
                    f"p{page.get('n', 0)} {desk_id} says {count} stories, ledger says {int(stated_count)}"
                )
            minutes = re.search(r"·\s*([0-9\u00bc-\u00be\u2150-\u215e/]+)\s*min", text)
            if minutes is None:
                continue
            if abs(_quarter_of(minutes.group(1)) - float(stated_minutes)) > 0.26:
                failures.append(
                    f"p{page.get('n', 0)} {desk_id} says {minutes.group(1)} min, "
                    f"ledger says {float(stated_minutes):.2f}"
                )
    return failures


def _quarter_of(text: str) -> float:
    """`3½` as 3.5: the paper's own quarter fractions, read back."""
    text = text.replace("\u00bd", ".5").replace("\u00bc", ".25").replace("\u00be", ".75")
    text = text.replace("\u2150", ".142857").replace("\u2151", ".166667").replace("\u2152", ".2")
    return float(text)


def _picture_gaps(plan: dict[str, Any], frame: Any) -> list[str]:
    """Every picture wider than a column that leaves a readable band of air beside it.

    A demoted picture is a column figure or a small in-flow one, never a half-width block
    with cream beside it (owner's note, 30 Nov 2026). The falsifier measures the printed
    plan: the free width to the picture's right inside its own y band, against a gutter plus
    one line of type.
    """
    if frame is None:
        return []
    found: list[str] = []
    right_edge = frame.margin_left_px + frame.content_px
    one_line = frame.columns_px[0] // 8
    for page in plan.get("pages", []):
        # The owner's note is about reading pages: the cover composes its own air, and the
        # back rooms are indexes (their plates and rows are lists, not article art).
        if page.get("role") in ("cover", "contents") or str(page.get("section")) in (
            "more",
            "colophon",
        ):
            continue
        ink = [
            primitive
            for primitive in page.get("primitives", [])
            if primitive.get("role") != "folio" and primitive.get("type") in ("text", "rows")
        ]
        for picture in page.get("primitives", []):
            if picture.get("type") != "picture":
                continue
            x = picture.get("x_px", 0)
            width = picture.get("w_px", 0)
            top = picture.get("y_px", 0)
            bottom = top + picture.get("h_px", 0)
            free = right_edge - (x + width)
            if free <= frame.gutter_px + one_line:
                continue
            beside = any(
                primitive.get("x_px", 0) + primitive.get("w_px", 0) > x + width
                and primitive.get("y_px", 0) < bottom
                and primitive.get("y_px", 0) + primitive.get("h_px", 0) > top
                for primitive in ink
            )
            if not beside:
                found.append(f"p{page.get('n', 0)} {free} px beside a {width} px picture")
    return found


def block_line_count(plan: dict[str, Any], item_id: str, block: int) -> int:
    """How many lines of one body block the paper sets, counted from the runs it prints.

    A paragraph prints one `body:` primitive per run of lines, not one per line: the
    columns merge a run into one primitive that states its first line in `line_index` and
    its lines in `lines`. So the count is the lines the runs carry, never `line_index + 1`
    (which read a three-line run as one line, and made this row report a widow that the
    page does not print). No text is read and no source is consulted: the count is the
    printed plan's own.
    """
    lines = 0
    for page in plan.get("pages", []):
        for primitive in page.get("primitives", []):
            if (
                str(primitive.get("group_id") or "").startswith("body:")
                and primitive.get("role") == "body"
                and primitive.get("item_id") == item_id
                and int(primitive.get("block_index") or 0) == block
                and primitive.get("line_index") is not None
            ):
                lines += len(primitive.get("lines") or []) or 1
    return lines


def _main_depth_detail(short_bodies: list[str], bodies: dict[str, Any]) -> str:
    """What the depth row says: the short bodies, or the absence the page hides."""
    if short_bodies:
        return ", ".join(short_bodies[:5])
    if not bodies:
        return "no printed body record: no main printed its cut"
    words = sum(int(body.get("body_words") or 0) for body in bodies.values())
    return f"{len(bodies)} main(s), {words} printed body words, each reaches its chosen cut"


def check_rows(
    plan: dict[str, Any], dark_plane: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """The page checks, measured on the plan the reader draws.

    `dark_plane` comes from style data: the one department allowed a dark ground and the
    accent that belongs to it. A cover, contents, Reading or More page gets no exemption.
    """
    hollow = dead_area(plan)
    palette = Palette.model_validate(plan["palette"])
    worst = 21.0
    below: list[str] = []
    dark_accent: list[int] = []
    multi_accent: list[int] = []
    dev: list[int] = []
    midword: list[str] = []
    story_groups: dict[str, set[tuple[int, str]]] = {}
    preflight = [
        str(finding.get("code", ""))
        for finding in plan.get("findings", [])
        if finding.get("kind") == "limit"
    ]
    for page in plan.get("pages", []):
        # A department may state its own Look; the check reads the colours the reader draws.
        palette = Palette.model_validate(page.get("palette") or plan["palette"])
        stocked = bool(page.get("stock"))
        number = page.get("n", 0)
        ground = palette.stock if stocked else palette.paper
        dark = luminance(ground) < 0.5
        hues: set[str] = set()
        printed_page = (
            page.get("role") not in ("cover", "contents", "colophon")
            and str(page.get("section", "")) != "more"
        )
        for primitive in page.get("primitives", []):
            group = str(primitive.get("group_id") or "")
            placement = group.startswith(("rundown:desk:", "preview:", "pairing:", "exhibit:"))
            if printed_page and placement and primitive.get("role") in ("title", "heading"):
                item = primitive.get("item_id")
                if item:
                    story_groups.setdefault(item, set()).add((number, group))
            if primitive.get("type") not in ("text", "rows"):
                continue
            tone = primitive.get("tone", "ink")
            colour = _text_colour(palette, tone, ground, stocked=stocked)
            if colour is None:
                continue
            size = float(primitive.get("size_px") or 0)
            floor = DISPLAY_FLOOR if size >= DISPLAY_PX else TEXT_FLOOR
            ratio = contrast_ratio(colour, ground)
            worst = min(worst, ratio)
            if ratio < floor:
                below.append(f"p{number} {primitive.get('role', '')}: {ratio:.2f} < {floor}")
            if tone == "accent":
                hues.add(colour)
                watching = str(page.get("section", "")).startswith("watch")
                permitted = bool(
                    dark_plane
                    and watching
                    and ground.lower() == dark_plane["stock"].lower()
                    and colour.lower() == dark_plane["accent"].lower()
                )
                if dark and not permitted:
                    dark_accent.append(number)
            words = " ".join(line.get("text", "") for line in primitive.get("lines", []))
            if primitive.get("role") in FURNITURE_ROLES and DEV_WORDS.search(words):
                dev.append(number)
            # A News brief is copyfitted: its last line is a word plus the style's
            # ellipsis, or a sentence end. Two trailing letters with no mark are a
            # word cut in half, the fault the 100% review found on day 29.
            lines = primitive.get("lines", [])
            group = str(primitive.get("group_id", ""))
            if (
                primitive.get("role") in ("body", "deck")
                and len(lines) > 1
                and (group.startswith("rundown:desk:news:") or group.startswith("exhibit:"))
            ):
                last = str(lines[-1].get("text", "")).rstrip()
                tail = last.split()[-1] if last.split() else ""
                if tail and len(tail) <= 2 and not last.endswith("…"):
                    midword.append(f"p{number} {last[-28:]}")
        if len(hues) > 1:
            multi_accent.append(number)
    bodies = plan.get("printed_bodies", {})
    short_bodies = [
        f"{item_id[:8]} {body.get('body_words', 0)}/{cut_body_words(body)} words"
        for item_id, body in bodies.items()
        if body.get("body_words", 0) < cut_body_words(body)
    ]
    printed_body_words = sum(int(body.get("body_words") or 0) for body in bodies.values())
    reading_pages = [
        page
        for page in plan.get("pages", [])
        if page.get("section") in ("lead", "article", "exhibit", "briefing")
    ]
    first_reading = reading_pages[0] if reading_pages else None
    has_main = bool(
        first_reading
        and any(
            str(primitive.get("group_id") or "").startswith("body:")
            and primitive.get("role") == "body"
            for primitive in first_reading.get("primitives", [])
        )
    )
    no_cut = any(finding.get("code") == "main.no_legal_cut" for finding in plan.get("findings", []))
    fill_fail: list[str] = []
    widows: list[str] = []
    main_pages = 0
    frame = next(
        (one for one in load_style().frames if one.frame_id == plan.get("frame_id", "a4")), None
    )
    gaps_beside_pictures = _picture_gaps(plan, frame)
    desk_minute_failures = _desk_minutes(plan)
    if frame is not None:
        top = frame.margin_top_px
        foot = frame.height_px - frame.margin_bottom_px
        # PREDICATE `main_fill`: for each printed body, take its LAST page that carries a
        # `body:` primitive of that item. The page passes when (a) the article's OWN ink —
        # its `body:` and `pull:` primitives — reaches 80% of the frame's working area
        # (`margin_top_px` to `height_px - margin_bottom_px`), and (b) no OTHER item's
        # primitive shares the page. The owner's order of 30 November 2026: a page under
        # the floor is wasted space, and an unrelated item never fills it. The row names
        # the page, the share, or the stranger.
        for item_id in sorted(bodies):
            tail_page: tuple[dict[str, Any], list[dict[str, Any]]] | None = None
            for page in plan.get("pages", []):
                body_parts = [
                    primitive
                    for primitive in page.get("primitives", [])
                    if str(primitive.get("group_id") or "").startswith("body:")
                    and primitive.get("role") == "body"
                ]
                if not body_parts:
                    continue
                if any(primitive.get("item_id") == item_id for primitive in body_parts):
                    tail_page = (page, body_parts)
            if tail_page is None:
                continue
            main_pages += 1
            page, body_parts = tail_page
            own = [
                primitive
                for primitive in page.get("primitives", [])
                if primitive.get("item_id") == item_id
                and str(primitive.get("group_id") or "").startswith(("body:", "pull:"))
            ]
            strangers = sorted(
                {
                    str(primitive.get("item_id"))
                    for primitive in page.get("primitives", [])
                    if primitive.get("item_id")
                    and primitive.get("item_id") != item_id
                    and primitive.get("role") not in FURNITURE_ROLES
                }
            )
            bottom = max(
                (
                    primitive.get("y_px", 0) + primitive.get("h_px", 0)
                    for primitive in own or body_parts
                ),
                default=top,
            )
            share = (bottom - top) / max(1, foot - top)
            if share < 0.8:
                fill_fail.append(
                    f"{item_id[:8]} p{page.get('n', 0)} own ink {share:.0%} "
                    f"({bottom:.0f}/{foot - top:.0f} px)"
                )
            elif strangers:
                fill_fail.append(
                    f"{item_id[:8]} p{page.get('n', 0)} filled by another item {strangers[0][:8]}"
                )
        # PREDICATE `main_widow`: a paragraph line alone at the top of a page — the block's
        # LAST line prints on a page that carries no other line of that block, while the
        # block prints more than one line. (A column foot is the same line one column
        # earlier; the printed plan states pages, not columns, so the page is what is
        # measured, and the row says the block and its line count.)
        for page in plan.get("pages", []):
            per_block: dict[tuple[str, int], list[dict[str, Any]]] = {}
            for primitive in page.get("primitives", []):
                if (
                    str(primitive.get("group_id") or "").startswith("body:")
                    and primitive.get("role") == "body"
                    and primitive.get("line_index") is not None
                ):
                    per_block.setdefault(
                        (str(primitive.get("item_id")), int(primitive.get("block_index") or 0)),
                        [],
                    ).append(primitive)
            for (item_id, block), line_prims in per_block.items():
                if len(line_prims) != 1:
                    continue
                only = line_prims[0]
                lines = block_line_count(plan, item_id, block)
                if lines > 1 and int(only.get("line_index") or 0) == lines - 1:
                    widows.append(
                        f"{item_id[:8]} p{page.get('n', 0)} block {block} line "
                        f"{only.get('line_index')} of {lines}"
                    )
    printed_minutes = sum(float(body.get("printed_minutes") or 0) for body in bodies.values())
    read_minutes = float(
        plan.get("ledger", {}).get("numbers", {}).get("edition.read", {}).get("value", 0) or 0
    )
    binding = [
        str(finding.get("code", ""))
        for finding in plan.get("findings", [])
        if str(finding.get("code", "")).startswith("picture_binding.")
    ]
    return [
        {
            "check": "main_depth",
            "status": "FAIL" if short_bodies or not bodies else "PASS",
            "detail": _main_depth_detail(short_bodies, bodies),
            "body_words": printed_body_words,
        },
        {
            "check": "main_opens",
            "status": "FAIL" if first_reading and not (has_main or no_cut) else "PASS",
            "detail": f"first reading page p{first_reading.get('n', 0) if first_reading else '-'}"
            + ("" if has_main or no_cut else " has no main"),
        },
        {
            "check": "main_fill",
            "status": "FAIL" if fill_fail or not main_pages else "PASS",
            "detail": (
                ", ".join(fill_fail[:5])
                if fill_fail
                else "no main printed, so no main's last page fills"
                if not main_pages
                else f"each of {main_pages} main(s): its last page is filled by the "
                "article's own ink (body and pull quote) and carries no other item"
            ),
        },
        {
            "check": "main_widow",
            "status": "FAIL" if widows else "PASS",
            "detail": ", ".join(widows[:5])
            if widows
            else "no paragraph leaves its last line alone on a page",
        },
        {
            "check": "minutes_truth",
            "status": "FAIL" if abs(printed_minutes - read_minutes) > 1 else "PASS",
            "detail": f"printed {printed_minutes:.2f} vs edition.read {read_minutes:.2f}",
        },
        {
            "check": "picture_binding",
            "status": "FAIL" if binding else "PASS",
            "detail": ", ".join(binding[:3]) if binding else "critic found no unbound picture",
        },
        {
            "check": "text_contrast_aa",
            "status": "FAIL" if below else "PASS",
            "worst_ratio": round(worst, 2),
            "detail": "; ".join(below) or f"worst {worst:.2f}:1",
        },
        {
            "check": "one_accent",
            "status": "FAIL" if multi_accent else "PASS",
            "detail": f"more than one accent hue on pages {multi_accent}"
            if multi_accent
            else "one hue per page",
        },
        {
            "check": "accent_only_on_paper",
            "status": "FAIL" if dark_accent else "PASS",
            "detail": f"accent on dark ground, pages {sorted(set(dark_accent))}"
            if dark_accent
            else "no accent on dark ground",
        },
        {
            "check": "dev_words",
            "status": "FAIL" if dev else "PASS",
            "detail": f"dev words on pages {sorted(set(dev))}" if dev else "none",
        },
        {
            "check": "desk_minutes",
            "status": "FAIL" if desk_minute_failures else "PASS",
            "detail": ", ".join(desk_minute_failures[:3])
            or "each desk line states the minutes its own stories print",
        },
        {
            "check": "empty_beside_picture",
            "status": "FAIL" if gaps_beside_pictures else "PASS",
            "detail": ", ".join(gaps_beside_pictures[:4])
            or "no picture stands beside air wider than a gutter and a line",
        },
        {
            "check": "dead_area",
            "status": "FAIL" if hollow else "PASS",
            "detail": ", ".join(hollow[:4]) if hollow else "no hollow page",
        },
        {
            "check": "story_once",
            "status": "FAIL" if any(len(marks) > 1 for marks in story_groups.values()) else "PASS",
            "detail": ", ".join(
                sorted(item for item, marks in story_groups.items() if len(marks) > 1)[:3]
            )
            or "each story prints once",
        },
        {
            "check": "cut_ends_on_word",
            "status": "FAIL" if midword else "PASS",
            "detail": "; ".join(midword[:3]) if midword else "no half-word endings",
        },
        {
            "check": "preflight_findings",
            "status": "FAIL"
            if any("refusal" in code or "below_floor" in code for code in preflight)
            else "PASS",
            "detail": ", ".join(preflight[:3]) or "no limit findings on this plan",
        },
    ]


def empty_picture_rows(manifest: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A picture frame whose browser image failed to load is an error, any section."""
    rows = []
    for entry in manifest:
        broken = int(entry.get("pictures", {}).get("broken", 0))
        rows.append(
            {
                "day": entry.get("day", ""),
                "frame": entry.get("frame", ""),
                "check": "no_empty_picture_box",
                "status": "FAIL" if broken else "PASS",
                "detail": f"{broken} broken picture(s)" if broken else "all frames painted",
            }
        )
    return rows


def route_rows(reports: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """A day with no route is a harness defect, not a page to judge."""
    rows = []
    for day, report in sorted(reports.items()):
        routes = report.get("routes") or []
        ids = [route.get("route_id") for route in routes if route.get("route_id")]
        codes = sorted({code for route in routes for code in route.get("reason_codes", [])})
        rows.append(
            {
                "day": day,
                "frame": report.get("frame", ""),
                "route": ", ".join(str(one) for one in ids),
                "reason_codes": codes,
                "status": "PASS" if ids and report.get("refusal") is None else "FAIL",
            }
        )
    return rows


def error_file(error: BaseException) -> str:
    """Which style fragment a load error came from, for the designer's first column."""
    text = str(error).lower()
    if "token" in text:
        return "tokens.json"
    for part in (
        "desks",
        "formats",
        "looks",
        "covers",
        "blocks",
        "rules",
        "forms",
        "words",
        "paper",
    ):
        if part in text:
            return f"{part}.json"
    return "style"


def style_error(error: BaseException, file_name: str) -> dict[str, str]:
    """One typed line for a designer: file, key, what is wrong, the fix."""
    text = str(error)
    key = "(document)"
    message = text
    errors = error.errors() if hasattr(error, "errors") else []
    if errors:
        first = errors[0]
        key = " > ".join(str(part) for part in first.get("loc", ())) or key
        message = str(first.get("msg", text))
    if "desks.json:" in message:
        head, _, rest = message.partition("desks.json:")
        del head
        key, _, rest = rest.partition(": ")
        problem, _, rest = rest.partition(". Allowed: ")
        allowed, _, stated_fix = rest.partition(". Fix: ")
        message = f"{problem}. Allowed: {allowed}"
        if stated_fix:
            return {
                "file": "desks.json",
                "key": key,
                "message": message,
                "fix": stated_fix.rstrip("'\""),
            }
    match = re.search(r"no token `([^`]+)`", text)
    if match:
        key = match.group(1)
    if "no token" in message.lower() or "token" in key:
        fix = "Add the token to tokens.json, or point the reference at a key that exists."
    elif "err_module_not_found" in text.lower() and "playwright" in text.lower():
        fix = "Run npm ci in frontend; a worktree never symlinks another lane's node_modules."
    elif "extra" in message.lower() or "allowed" in message.lower():
        fix = "Remove the unknown key or add it to the typed contract."
    else:
        fix = "Give this key a valid typed value, as the other style rows do."
    return {"file": file_name, "key": key, "message": message, "fix": fix}


def png_size(path: Path) -> tuple[int, int]:
    """Native pixel size from the PNG header, without a second image dependency."""
    with path.open("rb") as source:
        header = source.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path.name}")
    return struct.unpack(">II", header[16:24])


def _cell(text: Any) -> str:
    return html.escape(str(text))


def render_page(
    out: Path,
    bundles: dict[str, dict[str, Any]],
    manifest: list[dict[str, Any]],
    rows: list[dict[str, Any]],
    routes: list[dict[str, Any]],
    errors: list[dict[str, str]],
    timings: dict[str, Any],
    frames: tuple[str, ...],
) -> str:
    checks = "\n".join(
        f"<tr><td>{_cell(row.get('day', ''))} {_cell(row.get('frame', ''))}</td>"
        f"<td>{_cell(row['check'])}</td><td class='{row['status'].lower()}'>{_cell(row['status'])}</td>"
        f"<td>{_cell(row['detail'])}</td></tr>"
        for row in rows
    )
    route_table = "\n".join(
        f"<tr><td>{_cell(row['day'])}</td><td>{_cell(row['frame'])}</td><td>{_cell(row['route'])}</td>"
        f"<td>{_cell(', '.join(row['reason_codes']))}</td><td class='{row['status'].lower()}'>{_cell(row['status'])}</td></tr>"
        for row in routes
    )
    error_table = (
        "\n".join(
            f"<tr><td>{_cell(e['file'])}</td><td>{_cell(e['key'])}</td><td>{_cell(e['message'])}</td>"
            f"<td>{_cell(e['fix'])}</td></tr>"
            for e in errors
        )
        or "<tr><td colspan='4'>none</td></tr>"
    )
    inline_errors = "".join(
        f"<aside class='err'><b>{_cell(e['file'])}</b> · {_cell(e['key'])} — "
        f"{_cell(e['message'])} · <i>{_cell(e['fix'])}</i></aside>"
        for e in errors
    )
    sections = []
    for day, bundle in sorted(bundles.items()):
        day_cells = [inline_errors]
        for frame in frames:
            entry = next(
                (one for one in manifest if one.get("day") == day and one.get("frame") == frame),
                None,
            )
            frame_data = next(
                (one for one in bundle["frames"] if one["frame"]["frame_id"] == frame), None
            )
            if not entry or not frame_data or not frame_data.get("plan"):
                day_cells.append(f"<h3>{_cell(frame)}</h3><p>no printed plan</p>")
                continue
            sheet = out / f"{day}-{frame}.png"
            grid = entry.get("grid") or {}
            if not grid.get("width"):
                day_cells.append(
                    f"<h3>{_cell(frame)}</h3><p>the shooter states no grid for this sheet</p>"
                )
                continue
            found = targets(frame_data["plan"])
            for name, index in found.items():
                if index is None:
                    day_cells.append(
                        f"<figure><figcaption>{_cell(name)}</figcaption><p>not printed</p></figure>"
                    )
                    continue
                sheet_w, sheet_h = png_size(sheet)
                pad = sheet_pad(
                    grid,
                    sheet=(sheet_w, sheet_h),
                    pages=int(entry.get("pages", 1)),
                    height_px=frame_data["frame"]["height_px"],
                )
                x, y, width, height = page_crop(grid, frame_data["frame"]["height_px"], index, pad)
                day_cells.append(
                    "<figure>"
                    f"<figcaption>{_cell(name)} · page {index + 1}</figcaption>"
                    f"<div class='crop' style='width:{width}px;height:{height}px'>"
                    f"<img src='{_cell(sheet.name)}' style='width:{sheet_w}px;height:{sheet_h}px;"
                    f"left:-{x}px;top:-{y}px'></div></figure>"
                )
        sections.append(
            f"<section><h2>{_cell(day)}</h2><div class='frames'>{''.join(day_cells)}</div></section>"
        )
    return f"""<!doctype html><html lang='en'><meta charset='utf-8'>
<meta http-equiv='refresh' content='3'>
<title>Art director's loop</title>
<style>
body{{background:#ddd8ce;color:#1b1a17;font:14px/1.4 system-ui;margin:20px}}
h1{{font:44px Georgia,serif;margin:0 0 4px}} h2{{font:24px Georgia,serif}}
table{{border-collapse:collapse;background:#fff;margin:8px 0 24px}}
td,th{{border:1px solid #bbb;padding:4px 8px;vertical-align:top}}
.pass{{color:#27632a}} .fail{{color:#9b1c1c;font-weight:bold}}
.frames{{display:flex;flex-wrap:wrap;gap:18px}} figure{{margin:0}}
figcaption{{font:12px system-ui;margin-bottom:4px}}
.crop{{position:relative;overflow:hidden;background:#fff}} .crop img{{position:absolute;max-width:none}}
.err{{background:#fff4f0;border-left:4px solid #9b1c1c;padding:6px 10px;margin:0 0 12px;max-width:760px}}
</style>
<h1>The art director's loop</h1>
<p>Style {_cell(timings.get("style_sha", "")[:12])} · save to page {_cell(timings.get("save_to_page_s", "?"))} s ·
compose {_cell(timings.get("compose_s", "?"))} s · {_cell(timings.get("built_at", "?"))}</p>
<table><tr><th>file</th><th>key</th><th>what is wrong</th><th>the fix</th></tr>{error_table}</table>
<h2>Checks</h2><table><tr><th>day · frame</th><th>check</th><th>status</th><th>detail</th></tr>{checks}</table>
<h2>Routes fired</h2><table><tr><th>day</th><th>frame</th><th>route</th><th>reason codes</th><th>status</th></tr>{route_table}</table>
{"".join(sections)}</html>"""


def handler_for(out: Path) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            name = (
                "index.html"
                if urlparse(self.path).path in ("/", "")
                else unquote(urlparse(self.path).path.lstrip("/"))
            )
            path = (out / name).resolve()
            if not path.is_relative_to(out.resolve()) or not path.is_file():
                self.send_error(404)
                return
            data = path.read_bytes()
            self.send_response(200)
            mime = (
                "text/html"
                if path.suffix == ".html"
                else "image/svg+xml"
                if path.suffix == ".svg"
                else "image/png"
            )
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return Handler


def resolve_days(days: list[str], corpora: list[Path]) -> dict[Path, list[str]]:
    groups: dict[Path, list[str]] = {}
    for day in days:
        found = next((corpus for corpus in corpora if (corpus / f"{day}.json").is_file()), None)
        if found is None:
            raise FileNotFoundError(f"no day {day!r} in {', '.join(str(c) for c in corpora)}")
        groups.setdefault(found, []).append(day)
    return groups


def build(args: argparse.Namespace, saved_ns: int | None = None) -> dict[str, Any]:
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    bundles: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, str]] = []
    # The watcher is long-lived: the style loader's cache would hide a saved bad key.
    _style_document.cache_clear()
    try:
        style_hash = style_sha256()
    except (ValueError, OSError) as error:
        errors.append(style_error(error, error_file(error)))
        style_hash = "invalid"
        # Keep the last good frames on the page; a bad key must not blank the wall.
        for day in args.days:
            previous = out / f"{day}.json"
            if previous.is_file():
                bundles[day] = json.loads(previous.read_text())
    for corpus, days in resolve_days(args.days, [Path(c).resolve() for c in args.corpus]).items():
        if style_hash == "invalid":
            break
        try:
            results, _, _ = reuse_or_compose(
                days,
                out=out,
                previous=out,
                corpus=corpus,
                measured=corpus.parent / "measured",
                engine_key=engine_key(extra=(Path(__file__).resolve(),)),
                style_hash=style_hash,
                workers=args.workers,
            )
            bundles.update({day: result["bundle"] for day, result in results.items()})
        except (ValueError, OSError) as error:
            errors.append(style_error(error, f"corpus/{corpus.name}"))
    manifest_path = out / "shoot-manifest.json"
    if bundles and style_hash != "invalid" and not args.no_shoot:
        command = [
            "node",
            str(HERE / "shoot.mjs"),
            "--bundles",
            str(out),
            "--out",
            str(out),
            "--cache",
            str(Path(args.cache).resolve()),
            "--tree",
            str(REPO),
            "--days",
            ",".join(sorted(bundles)),
            "--frames",
            ",".join(args.frames),
            "--port",
            str(free_port(int(args.port))),
        ]
        result = subprocess.run(command, cwd=REPO, capture_output=True, text=True)
        if result.returncode:
            errors.append(
                style_error(
                    RuntimeError((result.stderr.strip() or "shooter failed")[:600]), "picture-cache"
                )
            )
    # The shooter states its own grid in this file, whether it finished or not: the page
    # crops what was really shot, never a manifest an earlier run left behind.
    manifest: list[dict[str, Any]] = (
        json.loads(manifest_path.read_text()) if manifest_path.is_file() else []
    )
    reports = {
        day: {frame: routes_report(bundle, frame) for frame in args.frames}
        for day, bundle in bundles.items()
    }
    flat = {
        f"{day}·{frame}": report
        for day, frames in reports.items()
        for frame, report in frames.items()
    }
    try:
        style = load_style()
        watch_id = style.labels.get("plane.watch.look", "")
        watch = style.look(watch_id) if watch_id else None
        dark_plane = (
            {"stock": watch.stock, "accent": watch.accent or watch.accent_paper or ""}
            if watch is not None
            else None
        )
    except (ValueError, OSError) as error:
        # A bad key must reach the page as a typed line, never kill the watcher.
        errors.append(style_error(error, error_file(error)))
        dark_plane = None
    checks: list[dict[str, Any]] = []
    for day, bundle in bundles.items():
        for frame in args.frames:
            entry = next(
                (one for one in bundle["frames"] if one["frame"]["frame_id"] == frame), None
            )
            if entry and entry.get("plan"):
                for row in check_rows(entry["plan"], dark_plane):
                    checks.append({"day": day, "frame": frame, **row})
                for row in release_rows(entry["plan"], day, 1123 if frame == "a4" else 844):
                    checks.append({"day": day, "frame": frame, **row})
    shot = [one for one in manifest if one.get("pages")] if not args.no_shoot else []
    checks.extend(empty_picture_rows(manifest))
    checks.extend(picture_ink_rows(manifest))
    checks.append(
        {
            "day": "shooter",
            "frame": "a4+phone",
            "check": "fonts_loaded",
            "status": "SKIP"
            if args.no_shoot
            else "PASS"
            if shot and all(one.get("shot") == one.get("pages") for one in shot)
            else "FAIL",
            "detail": "--no-shoot: no browser run, so no font gate and no pixels"
            if args.no_shoot
            else f"document.fonts.status == 'loaded' gate in shoot.mjs; {len(shot)} frames shot",
        }
    )
    timings = {
        "style_sha": style_hash,
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "compose_s": round(time.perf_counter() - started, 1),
        "save_to_page_s": round((time.time_ns() - saved_ns) / 1e9, 1) if saved_ns else None,
    }
    (out / "index.html").write_text(
        render_page(
            out, bundles, manifest, checks, route_rows(flat), errors, timings, tuple(args.frames)
        )
    )
    (out / "loop-state.json").write_text(
        json.dumps(
            {"timings": timings, "checks": checks, "routes": route_rows(flat), "errors": errors},
            indent=2,
        )
        + "\n"
    )
    print(
        f"loop: {len(bundles)} days, compose {timings['compose_s']} s, "
        f"save to page {timings['save_to_page_s']} s -> {out / 'index.html'}"
    )
    return timings


def signature() -> tuple[tuple[str, int, int], ...]:
    return tuple(
        (path.name, path.stat().st_mtime_ns, path.stat().st_size)
        for path in sorted(STYLES.glob("*.json"))
    )


def watch(args: argparse.Namespace) -> None:
    from threading import Thread

    port = free_port(int(args.port))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler_for(Path(args.out).resolve()))
    Thread(target=server.serve_forever, daemon=True).start()
    print(f"loop page on http://127.0.0.1:{port}/ — watching {STYLES}")
    last = signature()
    build(args, time.time_ns())
    try:
        while True:
            time.sleep(0.25)
            current = signature()
            if current != last:
                time.sleep(0.2)
                changed = [
                    now[1] for now, before in zip(current, last, strict=True) if now != before
                ]
                last = current
                build(args, max(changed, default=time.time_ns()))
    except KeyboardInterrupt:
        server.shutdown()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", required=True, help="comma list of corpus day file stems")
    parser.add_argument("--frames", default=",".join(FRAMES))
    parser.add_argument(
        "--corpus",
        nargs="*",
        default=[
            str(REPO / "harness-local/corpus/nightly"),
            str(REPO / "harness-local/corpus/real"),
        ],
    )
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--cache", default=str(DEFAULT_CACHE))
    parser.add_argument("--port", default="4283")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--once", action="store_true", help="build one page and exit")
    parser.add_argument(
        "--no-shoot",
        action="store_true",
        help="compose and check only: no browser, no pictures, no crops (rows need no pixels)",
    )
    args = parser.parse_args(argv)
    args.days = [day for day in args.days.split(",") if day]
    args.frames = tuple(frame for frame in args.frames.split(",") if frame)
    if args.once:
        build(args, time.time_ns())
    else:
        watch(args)


if __name__ == "__main__":
    main()
