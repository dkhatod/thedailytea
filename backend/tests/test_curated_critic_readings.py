"""The form and cover readings join the one judge (design §4.2, falsifier F7).

A reading that cannot fail is decoration. Each test here changes one fact the judge can
see — a stamp, a stated layout, a repeated still — and asks the reading to say which check
failed with a structured reason. The two zero-case tests guard today's papers: a plan with
no forms and a plan with no cover are neutral, not failures.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.critic import cover_reading, form_reading
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import page, picture, plan_of, text

STYLE = load_style("magazine")
LEAD = "lead-1"
NEW_CODES = (
    "form_monumental",
    "form_crossing",
    "form_fill",
    "form_kicker",
    "cover_chosen",
    "cover_lead",
    "cover_unrepeat",
    "critic.sequence",
    "editor.lead_eligible",
    "layout.cover_admissible",
    "layout.judge_comparison",
)


def _marked(primitive: Primitive, route: str = "anime.grid", **values) -> Primitive:
    """One primitive carrying a form's stamp."""
    return primitive.model_copy(update={"form": FormMarks(route_id=route, form=route, **values)})


def _form_plan(*primitives: Primitive) -> PagePlan:
    return plan_of([page(1, list(primitives), role="body")])


def _reason(code: str, kind: str = "layout", **params) -> Reason:
    return Reason(kind=kind, code=code, params=params)  # type: ignore[arg-type]


def _cover_plan(
    primitives: list[Primitive],
    findings: tuple[Reason, ...] = (),
    body: Sequence[Page] = (),
) -> PagePlan:
    return plan_of([page(1, primitives, role="cover"), *body]).model_copy(
        update={"findings": list(findings)}
    )


def _cover_reasons() -> tuple[Reason, ...]:
    return (
        _reason(
            "layout.cover_admissible",
            name="picture-lead",
            family="cover",
            match="picture_lead",
        ),
        _reason(
            "editor.lead_eligible",
            kind="editor",
            item=LEAD,
            rule="feature",
            weight=1.0,
            minutes=4,
        ),
    )


def _cover_primitives() -> list[Primitive]:
    return [
        text(74, 30, w=646, h=88, role="masthead", words="The Daily Tea"),
        text(74, 130, w=646, h=200, role="title", item_id=LEAD, size=78, words="The lead"),
        text(74, 340, w=646, h=20, role="credit", item_id=LEAD, words="Iris Okafor"),
    ]


# --- the form reading -----------------------------------------------------------------
def test_a_plan_with_no_forms_is_neutral() -> None:
    plan = _form_plan(text(74, 107, w=306, h=24, item_id="a"))
    assert form_reading.score(plan) == 1.0
    assert form_reading.findings(plan) == ()


def test_one_stamped_form_with_no_crossing_passes() -> None:
    """A crossing is allowed, never demanded: the style may not declare one."""
    plan = _form_plan(
        _marked(
            text(74, 107, w=306, h=60, role="title", words="A lead"),
            monumental=True,
            fill_src="entry.picture",
            kicker="binge_drop",
        )
    )
    assert form_reading.findings(plan) == ()
    assert form_reading.score(plan) == 1.0


def test_a_second_monument_on_one_route_is_named() -> None:
    plan = _form_plan(
        _marked(
            text(74, 107, w=306, h=60, role="title", words="One"),
            monumental=True,
            fill_src="entry.picture",
            kicker="binge_drop",
        ),
        _marked(text(74, 300, w=306, h=60, role="title", words="Two"), monumental=True),
    )
    assert "form_monumental" in [row.code for row in form_reading.findings(plan)]
    assert form_reading.score(plan) < 1.0


def test_a_second_crossing_on_one_route_is_named() -> None:
    plan = _form_plan(
        _marked(
            text(74, 107, w=306, h=60, role="title", words="One"),
            monumental=True,
            cross=True,
            fill_src="entry.picture",
            kicker="binge_drop",
        ),
        _marked(text(74, 300, w=306, h=60, role="title", words="Two"), cross=True),
    )
    assert "form_crossing" in [row.code for row in form_reading.findings(plan)]


def test_a_form_with_no_fill_or_fallback_is_named() -> None:
    plan = _form_plan(
        _marked(
            text(74, 107, w=306, h=60, role="title", words="A lead"),
            monumental=True,
            kicker="binge_drop",
        )
    )
    assert "form_fill" in [row.code for row in form_reading.findings(plan)]


def test_a_form_with_no_kicker_is_named() -> None:
    plan = _form_plan(
        _marked(
            text(74, 107, w=306, h=60, role="title", words="A lead"),
            monumental=True,
            fill_src="entry.picture",
        )
    )
    assert "form_kicker" in [row.code for row in form_reading.findings(plan)]


def test_each_route_is_judged_on_its_own_marks() -> None:
    plan = _form_plan(
        _marked(
            text(74, 107, w=306, h=60, role="title", words="One"),
            route="anime.grid",
            monumental=True,
            fill_src="entry.picture",
            kicker="binge_drop",
        ),
        _marked(
            text(420, 107, w=306, h=60, role="title", words="Two"),
            route="anime.alt",
            monumental=True,
            fill_src="entry.picture",
            kicker="binge_drop",
        ),
    )
    assert form_reading.findings(plan) == ()
    assert form_reading.score(plan) == 1.0


# --- the cover reading ----------------------------------------------------------------
def test_a_plan_with_no_cover_is_neutral() -> None:
    plan = plan_of([page(1, [text(74, 107, w=306, h=24, item_id="a")], role="body")])
    assert cover_reading.score(plan) == 1.0
    assert cover_reading.findings(plan) == ()


def test_a_cover_without_a_stated_layout_fails() -> None:
    plan = _cover_plan(_cover_primitives())
    assert "cover_chosen" in [row.code for row in cover_reading.findings(plan)]
    assert cover_reading.score(plan) < 1.0


def test_a_stated_cover_with_one_dominant_lead_passes() -> None:
    plan = _cover_plan(_cover_primitives(), _cover_reasons())
    assert cover_reading.findings(plan) == ()
    assert cover_reading.score(plan) == 1.0


def test_a_rival_block_that_outranks_the_stated_lead_is_named() -> None:
    primitives = [
        *_cover_primitives(),
        text(74, 600, w=646, h=400, role="title", item_id="rival", words="Another story"),
    ]
    plan = _cover_plan(primitives, _cover_reasons())
    assert "cover_lead" in [row.code for row in cover_reading.findings(plan)]


def test_a_cover_picture_printed_again_inside_is_named() -> None:
    still = picture(74, 600, w=200, h=100).model_copy(update={"picture_item_id": "pic-1"})
    plan = _cover_plan(
        [*_cover_primitives(), still],
        _cover_reasons(),
        body=[page(2, [still], role="body")],
    )
    assert "cover_unrepeat" in [row.code for row in cover_reading.findings(plan)]


def test_a_rundown_cover_needs_no_lead_reason() -> None:
    plan = _cover_plan(
        [text(74, 30, w=646, h=88, role="masthead", words="The Daily Tea")],
        (_reason("layout.cover_admissible", name="quiet", family="cover", match="quiet"),),
    )
    assert cover_reading.findings(plan) == ()


def test_every_new_reason_code_has_a_style_sentence() -> None:
    for code in NEW_CODES:
        entry = STYLE.reason_text[code]
        assert entry.says and entry.control, code
