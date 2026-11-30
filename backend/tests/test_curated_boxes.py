"""Every primitive a page states stands inside the frame's content box.

The critic reads each primitive's box against the page's inset, and a box that leaves it is a
reader-visible defect: text drawn past the paper's right edge (lane C's census, round 11, found
two causes and both were ours - the end panel's Coming up column rendered at the content width
inside a half-width cell, and a pairing row's title measured at its natural text width inside a
column).

A page's *content box* is the frame's margins: the left edge plus the content width. Furniture
in the margins (the running head, the folio) is not part of it, so a primitive's box is judged
only when it stands in the flow.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.curated.dev.review import CORPUS, MEASURED
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "edition_reel"))
from compose_days import (  # noqa: E402
    DEFAULT_COMPOSE_CACHE,
    cached_compose,
    engine_key,
    style_sha256,
)

STYLE = load_style()
FRAMES = [frame.frame_id for frame in STYLE.frames]

#: The fixture editions, by the baseline's names.
KEYS = sorted(EDITIONS)


def _outside(plan, frame_id: str) -> list[tuple[int, str, int, int, str]]:
    """Every primitive whose box leaves the frame's content box: page, type, x, right edge."""
    frame = next(one for one in STYLE.frames if one.frame_id == frame_id)
    left = frame.margin_left_px
    right = left + frame.content_px
    out: list[tuple[int, str, int, int, str]] = []
    for page in plan.pages:
        for primitive in page.primitives:
            if primitive.y_px + primitive.h_px <= frame.margin_top_px:
                continue  # the running head stands in the band above the flow
            if primitive.role == "folio":
                continue
            if primitive.x_px < left or primitive.x_px + primitive.w_px > right:
                text = primitive.lines[0].text if primitive.lines else primitive.type
                out.append(
                    (
                        page.n,
                        primitive.type,
                        primitive.x_px,
                        primitive.x_px + primitive.w_px,
                        text[:40],
                    )
                )
    return out


@pytest.mark.parametrize("edition", KEYS)
@pytest.mark.parametrize("frame_id", FRAMES)
def test_no_primitive_leaves_the_content_box(edition: str, frame_id: str) -> None:
    """Every fixture edition, both frames: nothing is drawn past the paper's right edge."""
    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    composed = compose(style=STYLE, plan=plan_ed, facts=load_facts(), frame_id=frame_id)
    assert not _outside(composed, frame_id), f"{edition}/{frame_id}: (page, type, x, right, text)"


def _ink_over(plan, frame_id: str) -> list[tuple[int, str, int, int, str]]:
    """Every line whose ink is wider than the box its primitive states.

    A box inside the paper can still hold a line that draws past it: the pairing row the
    manager's review found ('Does climate activism need violence? | BBC Radical') was one
    unbroken span 40 px wider than the column it stood in.
    """
    out: list[tuple[int, str, int, int, str]] = []
    for page in plan.pages:
        for primitive in page.primitives:
            if not primitive.lines:
                continue
            for line in primitive.lines:
                if line.width_px > primitive.w_px + 1:  # a line is rounded up to a whole px
                    out.append(
                        (page.n, primitive.type, line.width_px, primitive.w_px, line.text[:40])
                    )
    return out


@pytest.mark.parametrize("edition", KEYS)
@pytest.mark.parametrize("frame_id", FRAMES)
def test_no_line_of_ink_is_wider_than_its_box(edition: str, frame_id: str) -> None:
    """Every fixture edition, both frames: no line draws past the box the plan gives it."""
    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    composed = compose(style=STYLE, plan=plan_ed, facts=load_facts(), frame_id=frame_id)
    assert not _ink_over(composed, frame_id), f"{edition}/{frame_id}: (page, type, ink, box, text)"


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
@pytest.mark.parametrize("frame_id", FRAMES)
def test_a_real_day_draws_nothing_past_the_paper(frame_id: str) -> None:
    """The real days too: cover bleeds to the sheet, body text stays in the content box.

    The cover's `ground`, `colour_field` and picture `field` are emitted at x=0..page
    width on purpose; judging them by the body margin reports a print defect that
    is not there. Only a body page owes the text measure its left/right margin.
    Bundles come from the shared compose cache: the first lane pays for a day, the rest
    read the same bytes until the engine, style or captured inputs change.
    """
    key = engine_key()
    style_hash = style_sha256()
    for path in sorted(CORPUS.glob("*.json")):
        name = path.stem
        bundle = cached_compose(
            name,
            corpus_dir=CORPUS,
            measured_dir=MEASURED,
            engine_sha=key,
            style_hash=style_hash,
            cache_dir=DEFAULT_COMPOSE_CACHE,
            desks=False,
        )["bundle"]
        frame = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == frame_id)
        if frame["plan"] is None:
            continue
        plan = frame["plan"]
        width = frame["frame"]["width_px"]
        left = frame["frame"]["margin_left_px"]
        right = left + frame["frame"]["content"]["w_px"]
        out = [
            (page["n"], primitive["type"], primitive["x_px"], primitive["x_px"] + primitive["w_px"])
            for page in plan["pages"]
            for primitive in page["primitives"]
            if primitive["x_px"] < (0 if page.get("section") == "cover" else left)
            or primitive["x_px"] + primitive["w_px"] > (
                width if page.get("section") == "cover" else right
            )
            if not (primitive["y_px"] + primitive["h_px"] <= frame["frame"]["margin_top_px"])
            if primitive["role"] != "folio"
        ]
        assert not out, f"{name}/{frame_id} (page, type, x, right): {out[:3]} of {width}"
        ink = [
            (page["n"], primitive["type"], line["width_px"], primitive["w_px"], line["text"][:40])
            for page in plan["pages"]
            for primitive in page["primitives"]
            for line in primitive.get("lines") or []
            if line["width_px"] > primitive["w_px"] + 1
        ]
        assert not ink, f"{name}/{frame_id} (page, type, ink, box, text): {ink[:3]}"
