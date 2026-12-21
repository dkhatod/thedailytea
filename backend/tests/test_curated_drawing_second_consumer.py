"""The second consumer: the same drawing vocabulary, on a second host, with data only.

`land.sh` refuses a lane without a second consumer, and the reason is in the law: a form that one
desk can use is a feature, a form another desk gets for free is an engine. This file takes the
atelier plate's own rows — a picture, its subject-mask cut-out at `z: 2`, a screentone panel, and
a data series — and draws them for **two different hosts of the same night** (two real articles
on the news desk's reading form). The block is the same text; only the facts differ.

Nothing here names the vocabulary in code: the rows are dictionaries, the two hosts are items
from the corpus, and the composer's own `render_primitives` / `compile_effects` do the measuring.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry, EntryTitles, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.shapes import Metric
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.composition_effects import compile_effects
from app.curated.flow.measure.block_layout import render_primitives
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style, style_document
from tests.curated_editor_fixtures import edition, styled_direction

STYLE = load_style()
CUTS = cuts_for(STYLE)
CORPUS = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "measured"

#: The plate's own rows, as the atelier definition states them (a layer: art, then its cut-out).
PLATE_ROWS: tuple[dict[str, object], ...] = (
    {
        "type": "layer",
        "source": "picture",
        "anchor": "picture.frame",
        "children": [
            {"type": "picture", "source": "picture", "min_px": 240, "max_px": 240},
            {"type": "picture", "source": "picture", "clip": {"by": "mask"}, "z": 2},
            {
                "type": "text",
                "style": "label",
                "text": "{kicker}",
                "stroke_only": True,
                "stroke_px": 1.2,
                "z": 3,
            },
        ],
    },
    {
        "type": "shape",
        "series": {"source": "entries", "code": "duration", "mark": "ring", "step_px": 2},
        "aspect": 1.0,
    },
)

#: A second host's own rows: the same vocabulary over a *different* picture and a bar series.
SECOND_ROWS: tuple[dict[str, object], ...] = (
    {
        "type": "picture",
        "source": "picture",
        "clip": {"by": "mask"},
        "z": 2,
        "min_px": 240,
        "max_px": 240,
    },
    {
        "type": "shape",
        "series": {"source": "metrics", "code": "pages", "mark": "bar", "step_px": 6},
        "aspect": 0.4,
    },
    {
        "type": "picture",
        "source": "picture",
        "filter": {"kind": "screentone", "ink": "ink", "pitch_px": 2.5, "angle_deg": 45},
        "min_px": 120,
        "max_px": 120,
    },
)


def _style_with(rows: tuple[dict[str, object], ...]) -> Style:
    """The shipped style plus a fixture block that states these rows: data, no code."""
    document = style_document("magazine")
    document["blocks"] = {
        **document["blocks"],
        "consumer-probe": {"needs": [], "primitives": list(rows)},
    }
    return Style.model_validate(document)


def _hosts() -> tuple[ItemFacts, ItemFacts]:
    """Two real hosts of one night, each with a picture whose subject the model measured."""
    if not (CORPUS / "day-2026-11-28.json").is_file():
        pytest.skip("the corpus day is not in this checkout")
    day = one_day_edition("day-2026-11-28", directory=CORPUS, desks=True)
    wanted: dict[str, ItemFacts] = {}
    for one in day.pool:
        facts_of_picture = one.picture.facts if one.picture is not None else None
        subject = facts_of_picture.capacity.subject if facts_of_picture is not None else None
        if subject is None or not subject.mask:
            continue
        wanted.setdefault(one.source_id, one)
    assert len(wanted) >= 2, "the night states two hosts with a measured subject"
    first, second = list(wanted.items())[:2]
    return first[1], second[1]


def _page(item: ItemFacts, style: Style, entries: tuple[Entry, ...]) -> list[Primitive]:
    """One host's rows, measured and compiled exactly as the composer does it.

    The host's own picture and its measured subject are untouched; only the *rows* the series
    reads are the fixture's, so the second consumer proves the procedure and not a number.
    """
    item = item.model_copy(
        update={
            "entries": entries,
            "metrics": tuple(
                Metric(
                    metric="pages", value=one, unit="pages", as_of=datetime(2026, 12, 1, tzinfo=UTC)
                )
                for one in (4.0, 7.0, 3.0)
            ),
        }
    )
    ctx = BlockContext(values={"kicker": "Ep 09"}, item=item, picture=item.picture)
    # 240 px is inside the u2netp mask's stated 256 px hold: the vocabulary prints, and a
    # wider box would (correctly) refuse the clip with `clip.mask_too_small`.
    parts = render_primitives(
        style, style.blocks["consumer-probe"].primitives, ctx, 240, CUTS
    ).parts
    direction = _direction(style, item)
    plans: list[Primitive] = []
    for part in parts:
        if part.source is None:
            continue
        plans.append(
            compile_effects(
                part.source,
                part,
                style=style,
                direction=direction,
                frame=style.frames[0],
                entry=entries[0] if entries else None,
            )
        )
    return plans


def test_second_consumer_the_clip_and_z_stack_draws_a_second_host() -> None:
    """The atelier's break-out rows draw two news articles on the news desk's reading form."""
    host_a, host_b = _hosts()
    style = _style_with(PLATE_ROWS)
    first = _page(host_a, style, _entries("duration", 2.51))
    second = _page(host_b, style, _entries("duration", 3.1))

    for plans, host in ((first, host_a), (second, host_b)):
        clipped = [one for one in plans if one.clip is not None and one.z == 2]
        assert clipped, f"{host.source_id}: the cut-out row states its mask clip and its order"
        clip = clipped[0].clip
        assert clip is not None and clip.mask and clip.holds_px == 256
        outlined = [one for one in plans if one.stroke_only]
        assert outlined and outlined[0].z == 3, "the outline stands above the cut-out"
        rings = [one for one in plans if one.type == "shape"]
        assert rings and rings[0].shape, "the series drew its marks"
        assert {round(mark.r or 0, 1) for mark in rings[0].shape} != set(), (
            "a ring per stated duration"
        )

    # The two hosts drew the same *vocabulary* and different *material*: the clips name
    # different masks, and the plans differ in the facts they carry.
    clip_a = next(one.clip for one in first if one.clip is not None)
    clip_b = next(one.clip for one in second if one.clip is not None)
    assert clip_a is not None and clip_b is not None
    assert clip_a.mask != clip_b.mask, "each host's own subject cut its own figure"


def test_second_consumer_the_series_draws_rings_or_bars_from_the_hosts_own_numbers() -> None:
    """One procedure, two marks: a duration ring from a show, a bar from a stated count."""
    host, _other = _hosts()
    style = _style_with(SECOND_ROWS)
    plans = _page(host, style, _entries("duration", 2.5))
    shapes = [one for one in plans if one.type == "shape"]
    assert shapes and shapes[0].shape, "the bar series drew its marks"
    assert all(mark.kind == "polygon" for mark in shapes[0].shape), "a bar is a polygon"
    assert len(shapes[0].shape) == 3, "one mark per stated value"
    # The screentone travelled with the second host's own picture, resolved to its inks.
    treated = [one for one in plans if one.filter is not None]
    assert treated, "the treatment is on the plan"
    assert treated[0].filter is not None and treated[0].filter.ink_hex


def _entries(code: str, value: float) -> tuple[Entry, ...]:
    from app.curated.contracts.facts import Measure

    return (
        Entry(
            entry_id="anilist:1:1",
            series="A show",
            series_id="anilist:1",
            episode=1,
            airs_at=datetime(2026, 11, 27, 9, 0, tzinfo=UTC),
            titles=EntryTitles(),
            measures=(Measure(code=code, value=value, unit="min"),),
        ),
        Entry(
            entry_id="anilist:1:2",
            series="A show",
            series_id="anilist:1",
            episode=2,
            airs_at=datetime(2026, 11, 28, 9, 0, tzinfo=UTC),
            titles=EntryTitles(),
            measures=(Measure(code=code, value=value + 0.6, unit="min"),),
        ),
        Entry(
            entry_id="anilist:1:3",
            series="A show",
            series_id="anilist:1",
            episode=3,
            airs_at=datetime(2026, 11, 29, 9, 0, tzinfo=UTC),
            titles=EntryTitles(),
            measures=(Measure(code=code, value=value + 1.2, unit="min"),),
        ),
    )


def _direction(style: Style, item: ItemFacts) -> FormDirection:
    by_id = {item.item_id: item}
    plan = make_plan(
        edition(item, source_desks={item.source_id: "news"}, day=date(2026, 11, 28)),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    art = styled_direction(plan, by_id, style)
    assert art.forms
    return art.forms[0]
