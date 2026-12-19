"""S6 READING FRONT: the second department enters through style data.

The two red tests below use real corpus days and the house style with one added
News route. They fail at the base because a route counts only entries, no recipe
exists, and a routed day replaces the whole paper after More was computed.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.edition_plan import make_plan
from app.curated.flow import compose, cuts_for
from app.curated.styles import style_document
from tests.curated_editor_fixtures import edition, facts, styled_direction
from tests.test_curated_editor_corpus import requires_corpus

ROUTE: dict[str, Any] = {
    "route_id": "news.front",
    "shape": "story",
    "desk_id": "news",
    "form": "news.front",
    "format": "feature",
    "head_block": "lead-head",
    "predicates": [{"path": "facts.kind", "op": "eq", "value": "article"}],
    "rungs": [
        {
            "min_entries": 1,
            "max_entries": 3,
            "form": "news.lead",
            "floor_px": {"band": 180},
            "band_sort": [],
        },
        {
            "min_entries": 4,
            "max_entries": None,
            "form": "news.front",
            "floor_px": {"band": 180},
            "band_sort": [],
        },
    ],
    "slots": [],
    "grammar": {
        "plane": "plane.reading",
        "fill": "fill.reading",
        "scale": "scale.reading",
        "palette_rule": "palette.reading",
        "kicker_rule": "kicker.reading",
    },
    "body_source": "feature_cut",
    "count_from": "facts",
    "drawer": "news.front",
    "cut_role": "featured",
    "page_owner": "one_feature",
    "kicker_code": "reading_featured",
    "kicker_predicate": {"path": "facts.kind", "op": "eq", "value": "article"},
}

RECIPE: dict[str, Any] = {
    "recipe_id": "news.front",
    "owner": "one_feature",
    "lead_max_pages": 2,
    "feature_max_pages": 1,
    "requires": [{"path": "facts.kind", "op": "eq", "value": "article"}],
    "fallback": "shared",
    "crop_target_aspect": "3:2",
    "kicker_type": "label",
    "lead_stock": False,
}


def reading_style() -> Any:
    """The house style with the News department's data, never a Python branch."""
    from app.curated.contracts.style import Style

    document = style_document()
    # The house style states this route and its recipe; this fixture only adds the reading
    # department's own plane, fill, scale and palette tokens. Replacing the recipe table
    # dropped `anime.grid`, and `select_routes` then refused the house's own watching route
    # (`route.unknown_recipe`) before any test body ran.
    document["form_recipes"] = {**document["form_recipes"], "news.front": copy.deepcopy(RECIPE)}
    form_tokens = {
        name: values.model_dump(by_alias=True)
        for name, values in document["tokens"]["form"].root.items()
    }
    form_tokens.update(
        {
            "plane.reading": {
                "order": ["atmosphere", "art", "type"],
                "cross": {"element": "figure", "from": "art", "to": "type"},
                "art_area_pct": 0.34,
                "bleed": False,
                "rhythm": ["landscape", "quiet"],
                "max_bands": 3,
            },
            "fill.reading": {
                "source": "facts.picture",
                "colour": None,
                "fallback": {"tone": "chalk", "edge_px": 0.4},
            },
            "scale.reading": {
                "roles": ["display", "small"],
                "floor_px": {"title": 20},
                "title_max_chars": 120,
            },
            "palette.reading": {
                "key": "facts.lead_colour",
                "contrast_floor": 4.5,
                "spread": 0.05,
            },
            "kicker.reading": {
                "vocabulary": ["reading_featured"],
                "labels": {"reading_featured": "Reading / News · featured"},
                "limit_code": "limit.no_data",
            },
        }
    )
    document["tokens"]["form"] = form_tokens
    document["reason_text"].update(
        {
            "form.recipe_page": {
                "says": "A {shape} story owns its page in form {form}.",
                "control": "Design",
            },
            "crop.gave_back": {
                "says": "The {shape} picture kept its whole frame in form {form}.",
                "control": "Design",
            },
            "form.next_best_shape_after_photo": {
                "says": (
                    "Form {form} kept the next-best shape because the picture's crop "
                    "could not be trusted."
                ),
                "control": "Design",
            },
        }
    )
    return Style.model_validate(document)


def test_an_article_form_counts_printed_facts() -> None:
    """A story route counts article facts; articles state no entries."""
    items = [
        facts("i1", title="The council voted", minutes=6, words=900, ways=6),
        facts("i2", title="The library reopened", minutes=5, words=800, ways=5),
    ]
    plan = make_plan(
        edition(*items, source_desks={"src1": "news"}),
        cut_rule=HOUSE_RULE,
        style=reading_style(),
    )
    route = plan.art.route
    assert route is not None, "a News day has no route"
    assert route.route_id == "news.front"
    assert route.count_from == "facts"
    assert route.entries == 2
    assert route.rung == 0
    assert "route.rung" in [reason.code for reason in route.reasons]


def _corpus_day(name: str) -> tuple[Any, dict[str, Any]]:
    from app.curated.probes.review import real_day_plans

    plan, pool = next((plan, pool) for found, plan, pool in real_day_plans() if found == name)
    return plan, {item.item_id: item for item in pool}


def _with_style(plan: Any, pool: dict[str, Any], style: Any) -> Any:
    """The editor's art decision for the style under test, with its style-order seed."""
    return plan.model_copy(update={"art": styled_direction(plan, pool, style)})


@requires_corpus
@pytest.mark.parametrize(
    "day",
    [
        "live-2026-11-28-desks",
        "live-2026-11-16-desks",
        "fullstory-2026-11-16-desks",
    ],
)
def test_the_routed_news_paper_keeps_more_and_the_colophon(day: str) -> None:
    """A form is a page source inside composition, not a whole-paper overwrite."""
    plan, pool = _corpus_day(day)
    style = reading_style()
    composed = compose(
        style=style,
        plan=_with_style(plan, pool, style),
        facts=pool,
        cuts=cuts_for(style),
        frame_id="a4",
    )
    assert any(page.section == "more" for page in composed.pages), "More was dropped"
    assert any(page.section == "colophon" for page in composed.pages), "the colophon was dropped"


@requires_corpus
def test_one_news_story_owns_its_page_and_states_its_kicker() -> None:
    """The approved lead grammar: a feature per page, with a desk marker on the print."""
    plan, pool = _corpus_day("live-2026-11-28-desks")
    style = reading_style()
    composed = compose(
        style=style,
        plan=_with_style(plan, pool, style),
        facts=pool,
        cuts=cuts_for(style),
        frame_id="a4",
    )
    ids = {feature.item_id for feature in plan.features}
    news_pages = [page for page in composed.pages if ids.intersection(page.feats)]
    assert news_pages, "the routed paper printed no News feature page"
    assert all(len(ids.intersection(page.feats)) == 1 for page in news_pages)
    kickers = [
        primitive
        for page in composed.pages
        for primitive in page.primitives
        if primitive.form is not None and primitive.form.kicker == "reading_featured"
    ]
    assert kickers, "the kicker mark never reached the reader's plan"
    assert any("Reading / News" in line.text for primitive in kickers for line in primitive.lines)
    for page in news_pages:
        assert (
            sum(
                1
                for primitive in page.primitives
                if primitive.form is not None and primitive.form.kicker == "reading_featured"
            )
            <= 1
        ), f"page {page.n} printed the kicker twice"
