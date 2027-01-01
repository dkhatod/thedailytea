"""The magazine style, and the seven mockup editions, against the contracts.

This is step 0's proof: the style validates and satisfies its own rules, and every
edition's editorial plan validates against the same facts and style. The fixture
is the converted mockup (`curated_fixture/convert.mjs`), so a schema that only fits
one hand-written example fails here.

The last test is deliberately red until step 1: the font width tables do not exist
yet, and naming the gap here is better than a silent pass.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.curated.contracts.editorial import Feature, RundownGroup
from app.curated.contracts.rules import (
    ContractError,
    check_block_needs,
    check_editorial_references,
    check_style_body_kinds,
    check_style_fonts,
    check_style_sections,
)
from app.curated.contracts.style import Block, Primitive, Style, TypeScale, TypeSpec
from app.curated.styles import load_style, style_document
from tests.curated_fixture import load_editions, load_expectations, load_facts

#: The width tables the server measures the curated cuts with (plan §2.6, step 1).
TABLES = Path(__file__).parents[1] / "app" / "curated" / "typeset" / "metrics"


def test_the_magazine_style_validates() -> None:
    """The pages of page kit §2 to §7 are data, and the data is a `Style`."""
    style = load_style()
    assert style.name == "magazine"
    assert [frame.frame_id for frame in style.frames] == ["a4", "phone"]


def test_the_loader_reads_any_named_style_not_only_the_magazine() -> None:
    """The phone style of step 8 is a second directory; the loader takes its name."""
    assert load_style("magazine") == load_style()
    with pytest.raises(FileNotFoundError):
        load_style("no-such-style")


def test_the_magazine_frames_are_the_page_kits() -> None:
    """A4 is 306 + 34 + 306 inside 646; the phone is one column, no design polish."""
    a4, phone = load_style().frames
    assert (a4.width_px, a4.height_px, a4.line_px) == (794, 1123, 24)
    assert a4.columns_px == [306, 306] and a4.gutter_px == 34
    assert a4.height_px - a4.margin_top_px - a4.margin_bottom_px == 912
    # Re-pinned by the token sheet's phone grid (D11): the phone margins are 22/22 and its
    # one column is 346 px inside them (phone-reader.html's own measure), not 342 at 24/24.
    assert phone.columns_px == [346] and len(phone.columns_px) == 1
    assert (phone.margin_left_px, phone.margin_right_px) == (22, 22)


def test_the_style_satisfies_its_own_rules() -> None:
    """Every cut is named, every body kind prints, every section names real blocks."""
    style = load_style()
    check_style_fonts(style)
    check_style_body_kinds(style)
    check_style_sections(style)


def test_every_page_kit_label_is_in_the_style() -> None:
    """Page kit §4 fixes the words; a label the style lacks cannot be printed."""
    labels = load_style().labels
    for key in ("sections.read", "rundown.head", "labels.body_cut.tail", "continue.on", "sample"):
        assert key in labels


def test_every_fit_move_carries_the_page_kits_step() -> None:
    """Five moves, one per step of page kit §7.5, and the slack limit is 152 px."""
    fit = load_style().fit
    assert [move.step for move in fit.moves] == [1, 2, 3, 4, 5]
    assert fit.slack_max_px == 152


def test_the_fixture_has_seven_mockup_editions_and_a_rundown() -> None:
    """Two presets from `material.js`, five days from `days.js`, and one rundown edition.

    The rundown edition is the fixture's own (§8.0): no mockup has one, and the flow's rundown
    path needs a plan that a test can compose without the private corpus.
    """
    editions = load_editions()
    rundown = [plan for plan in editions if plan.kind == "rundown"]
    assert len(editions) == 8
    assert [plan.edition_id for plan in rundown] == ["days-quiet-rundown"]
    assert len(load_facts()) > 50


@pytest.mark.parametrize("edition", load_editions(), ids=lambda plan: plan.edition_id)
def test_an_edition_and_the_style_agree(edition) -> None:
    """Every feature has a section whose block the item's facts can fill."""
    style = load_style()
    facts = load_facts()
    check_editorial_references(edition, facts)
    check_block_needs(style, edition, facts)


def test_the_step_2_expectations_are_kept_out_of_the_contracts() -> None:
    """`days.js` hand placements and statements are a test oracle, not a field."""
    expectations = load_expectations()
    assert set(expectations["editions"]) == {
        "days-reading",
        "days-watching",
        "days-quiet",
        "days-heavy",
        "days-nopix",
    }
    assert expectations["statements"]["material-morning"].startswith("Five")


def test_a_style_that_names_a_cut_with_no_table_is_refused() -> None:
    """The negative control, run against the real magazine style rather than a toy."""
    document = dict(style_document())
    fonts = dict(document["fonts"])
    del fonts["fraunces-600-opsz96"]
    document["fonts"] = fonts
    # A face row is named by the roles that resolve to it, so the house hand re-points the
    # role before the row leaves (`contracts/faces.py`); the refusal under test is the
    # missing width table, which only a type role that prints the cut can raise.
    faces = dict(document["faces"])
    faces["roles"] = {
        scope: {
            role: ("fraunces-600-opsz44" if cut == "fraunces-600-opsz96" else cut)
            for role, cut in mapping.items()
        }
        for scope, mapping in faces["roles"].items()
    }
    document["faces"] = faces
    broken = Style.model_validate(document)
    with pytest.raises(ContractError, match="fraunces-600-opsz96"):
        check_style_fonts(broken)


def test_a_section_with_no_head_and_no_stream_is_refused() -> None:
    """A section that prints nothing would take a page and leave it empty."""
    style = load_style()
    sections = dict(style.sections)
    sections["mixed"] = sections["mixed"].model_copy(update={"stream": False})
    with pytest.raises(ContractError, match="neither a head nor a stream"):
        check_style_sections(style.model_copy(update={"sections": sections}))


def test_a_feature_the_facts_lack_is_refused() -> None:
    """The editorial plan cannot name an item the pool does not hold."""
    plan = load_editions()[0]
    broken = plan.model_copy(
        update={
            "features": [
                Feature(
                    item_id="nobody",
                    mode="preview",
                    weight=1,
                    reasons=plan.features[0].reasons,
                )
            ],
            "lead": "nobody",
            "order": ["nobody"],
            "rundown": [],
            "pairings": [],
            "coming_up": [],
        }
    )
    with pytest.raises(ContractError, match="nobody"):
        check_editorial_references(broken, load_facts())


def test_an_episode_without_its_series_is_refused() -> None:
    """A feature notice's head needs the series it prints as a label (page kit §5).

    `model_copy` skips validation, which is deliberate here: the point is the
    cross-contract rule, so the fact is made to lack a field it would normally hold.
    """
    style = load_style()
    facts = dict(load_facts())
    plan = next(p for p in load_editions() if p.edition_id == "material-weekend")
    feature = next(f for f in plan.features if f.item_id == "m-e1")
    facts[feature.item_id] = facts[feature.item_id].model_copy(update={"series": None})
    with pytest.raises(ContractError, match="series"):
        check_block_needs(style, plan, facts)


def test_the_rundown_holds_only_non_features() -> None:
    """Page kit §1: a feature is never repeated in the rundown."""
    plan = load_editions()[1]
    feature_ids = {feature.item_id for feature in plan.features}
    rows = {item for group in plan.rundown for item in group.item_ids}
    assert not feature_ids & rows
    assert isinstance(plan.rundown[0], RundownGroup)


def test_every_cut_has_a_committed_width_table() -> None:
    """§2.6: the server must measure the cut the reader draws, from a real table.

    Green since step 1. `scripts/instance_curated_fonts.py` makes each cut and its
    table together; `backend/tests/test_curated_width_tables.py` binds the two.
    """
    for cut, font in load_style().fonts.items():
        assert (TABLES / f"{font.metrics_id}.json").is_file(), f"no committed table for {cut}"


# --- the cover blocks are their own fragment (DK0392) -----------------------------------


def test_the_covers_fragment_extends_the_block_map() -> None:
    """`covers.json` adds the covers' blocks to `blocks.json`'s, in both directions.

    The earlier fragment's blocks survive the merge, and every block the covers fragment
    states is in the loaded style. Both halves matter: a plain dict update would drop the
    seventy-four blocks of `blocks.json` the moment a later fragment speaks about `blocks`.
    """
    import json

    from app.curated.style_packs import STYLES

    base = json.loads((STYLES / "magazine" / "blocks.json").read_text())["blocks"]
    covers = json.loads((STYLES / "magazine" / "covers.json").read_text())["blocks"]
    style = load_style()
    assert set(base) <= set(style.blocks)
    assert [entry["id"] for entry in covers] == [
        entry["id"] for entry in covers if entry["id"] in style.blocks
    ]
    assert covers, "the covers fragment states at least one block"
    assert (
        load_style().blocks["cover-lead"]
        == Style.model_validate(style_document()).blocks["cover-lead"]
    )


def test_a_block_id_stated_twice_is_refused_by_name() -> None:
    """A fragment that restates a block id is a silent overwrite, so the loader names it."""
    import json

    from app.curated.style_packs import STYLES, merge_fragment

    covers = json.loads((STYLES / "magazine" / "covers.json").read_text())["blocks"]
    stated = next(one for one in covers if one["id"] == "cover-lead")
    block = {key: value for key, value in stated.items() if key != "id"}
    document: dict[str, object] = {"blocks": {"cover-lead": block}}
    with pytest.raises(ValueError, match="cover-lead"):
        merge_fragment(document, "covers", {"blocks": [{"id": "cover-lead", **block}]})


def test_a_list_in_a_later_fragment_extends_the_earlier_list() -> None:
    """The loader's other extending rule: two lists of the same key join, in fragment order."""
    from app.curated.style_packs import merge_fragment

    document: dict[str, object] = {"moves": [1]}
    merge_fragment(document, "covers", {"moves": [2, 3]})
    assert document["moves"] == [1, 2, 3]


def test_the_covers_lane_owns_its_blocks() -> None:
    """The cover, the running head, the folio and the end panel live in `covers.json`, not
    `blocks.json`, so one designer owns them in one file. The loader joins them, so the
    style still holds every block and the same count.
    """
    import json

    from app.curated.style_packs import STYLES

    base = json.loads((STYLES / "magazine" / "blocks.json").read_text())["blocks"]
    covers = json.loads((STYLES / "magazine" / "covers.json").read_text())["blocks"]
    lane = {one["id"] for one in covers}
    moved = ("cover", "end-panel", "folio", "running-head")
    assert not [name for name in base if name.startswith(moved)]
    assert {
        "cover-head",
        "cover-lead",
        "cover-line",
        "cover-end",
        "folio",
        "running-head",
        "end-panel",
    } <= lane
    assert len(load_style().blocks) == len(base) + len(lane)


# --- a type role may state small caps and tracking (DK0392, plan §8.0) -------------------


def test_a_type_role_states_small_caps_and_tracking_and_the_style_round_trips_them() -> None:
    """`caps` and `tracking_px` are the style's to state, so they survive a document.

    The owner's decision (17 November): the cover's date labels and the folio print as tracked
    small caps because the block says so, not because the reader guesses by role.
    """
    style = load_style()
    date = style.types["cover-date"]
    assert date.caps is True
    assert date.tracking_px == pytest.approx(1.0)
    document = style_document()
    document["types"]["cover-date"] = {
        **document["types"]["cover-date"],
        "caps": False,
        "tracking_px": None,
    }
    again = Style.model_validate(document)
    assert again.types["cover-date"].caps is False
    assert again.types["cover-date"].tracking_px is None
    # A role that states neither keeps the contract's defaults: no caps, no tracking.
    assert style.types["body"].caps is False
    assert style.types["body"].tracking_px is None


@pytest.mark.parametrize("tracking_px", [-40.0, 40.0])
def test_absurd_tracking_is_refused_by_the_role_that_states_it(tracking_px: float) -> None:
    """Wider than the type is a gap, not tracking — whichever way it points.

    Re-pinned by the token sheet (decision 74): the display scale tracks CLOSED (-.02em is
    real type: the masthead's -1.76 px, the cover lead's -0.62), so a negative value is legal
    while the old "tracking opens, never closes" rule contradicted every display role in the
    mockups. The bound is the type's own size in both directions.
    """
    document = style_document()
    document["types"]["cover-date"] = {
        **document["types"]["cover-date"],
        "caps": True,
        "tracking_px": tracking_px,
    }
    with pytest.raises(ValidationError, match="cover-date"):
        Style.model_validate(document)


def test_a_type_role_that_takes_the_page_states_its_reader_role() -> None:
    """A role the reader's table does not know prints as a label, and a label draws gold.

    That is how the type-only cover's 78 px headline printed in the accent (round 4, the
    shoot): `cover-big-title` had no row in `ROLE_BY_TYPE`, so the reader drew a title as a
    furniture label. The style's small furniture roles are labels on purpose (`cover-date`,
    `head-label`, `contents-number`, ...); a role that is a headline or a body line is not,
    and must say so here.
    """
    from app.curated.flow.block_parts import ROLE_BY_TYPE

    for role in ("cell-title", "row-summary", "cover-big-title", "cover-title", "cover-line-title"):
        assert ROLE_BY_TYPE.get(role) in ("title", "heading", "body"), role


#: The slots that print the paper's own prose, on a body block or a cover. A deck, a summary
#: and a code snippet are editorial copy: the page's ink, never the furniture's accent.
EDITORIAL_SLOTS = (
    "{item.deck}",
    "{item.description}",
    "{item.summary}",
    "{block.text}",
    "{feature.deck}",
)


def _text_parts(node: object):
    if isinstance(node, dict):
        if node.get("type") == "text":
            yield node
        for value in node.values():
            yield from _text_parts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _text_parts(value)


def test_no_editorial_copy_prints_in_the_furniture_colour() -> None:
    """Gold is furniture. A deck, a summary and a body line print in the page's ink.

    The colour is resolved the way the flow resolves it (`block_text._text_role`): the part's
    own `tone` when it states one, else the tone of its reader role, and a role the table does
    not state is `UNKNOWN_ROLE` — ink, because the words a block set are read. That fallback is
    ink only since round 5: while it was `label` the live day's code blocks and contents decks
    printed gold (Terra r5, live A4 pp. 5-6 and 12). So an editorial slot states its role here:
    ink that comes from the fallback is ink by accident, one palette decision from furniture.
    """
    from app.curated.flow.block_parts import ROLE_BY_TYPE, TONE_BY_ROLE, UNKNOWN_ROLE

    document = style_document()
    blocks = {**document["blocks"], **document["body_blocks"]}
    faults: list[tuple[str, str, str, str]] = []
    for block_id, block in blocks.items():
        for part in _text_parts(block):
            if part.get("text") not in EDITORIAL_SLOTS:
                continue
            stated, tone = part.get("style") or "body", part.get("tone")
            if tone is None:
                tone = TONE_BY_ROLE[ROLE_BY_TYPE.get(stated, UNKNOWN_ROLE)]
                if stated not in ROLE_BY_TYPE:
                    faults.append((block_id, stated, part["text"], "role unstated: fallback ink"))
            if tone == "accent":
                faults.append((block_id, stated, part["text"], "accent: furniture, not ink"))
    assert faults == []


def test_the_cover_rows_carry_their_mass_against_the_masthead() -> None:
    """A cover row is the edition's material, not a caption under the paper's name.

    Every cover shape that lists the day prints its rows in `cover-line-title`. At 19 px it
    was a fifth of the 96 px masthead, and Terra's r5 shoot read the briefing, rundown and
    sections covers as a masthead over isolated small lines. A row that names the material
    is a display line: it takes a quarter of the masthead at the least (the size the style
    already gives a band title), and it sets on a line no shorter than its type.
    """
    style = load_style()
    masthead = style.types["masthead"].size_px
    row = style.types["cover-line-title"]
    assert row.size_px >= masthead * 0.25, (row.size_px, masthead)
    assert row.line_px >= row.size_px, (row.line_px, row.size_px)
    # The credit under a row is a line of the row, not a caption under it: at `meta`'s 13 px
    # it floated as an isolated small line (Terra r5, the quiet rundown). A cover is not a
    # caption surface: no line of a cover row sets below the body's own size.
    document = style_document()
    # Re-pinned by the token sheet (D4/D7): a cover row's own line is `cover-line-title` (24),
    # and the credit under it is a caption at the sheet's `row-summary` (12.5) — the reference
    # cover's own credit (mixed.html `.lines .c`). The old law compared the credit with the
    # body's size, which the News body's 15 -> 18 (decision 77) turned into a 5 px demand on a
    # furniture line. What the law protects is the row's mass, and that is the first line.
    for block_id in ("cover-line", "cover-rundown-row"):
        lines = list(_text_parts(document["blocks"][block_id]))
        assert style.types[lines[0]["style"]].size_px >= masthead * 0.25, block_id
        for part in lines[1:]:
            size = style.types[part["style"]].size_px
            assert size >= style.types["row-summary"].size_px, (block_id, part["style"], size)


# --- no type role may emit below the floor, at any frame's scale (A5) -------------------


def _render_a_role(style: Style, role: str, scale: TypeScale, cuts) -> list[float]:
    """The sizes the renderer actually emits for one style role at one frame's scale.

    A throwaway block with one word makes every role observable, including roles no shot day
    happens to print. The renderer -- not a copy of its arithmetic -- states the size.
    """
    from app.curated.flow.block_parts import BlockContext
    from app.curated.flow.measure.block_layout import render

    block = Block(needs=[], primitives=[Primitive(type="text", style=role, text="Sample")])
    styled = style.model_copy(update={"blocks": {**style.blocks, "type-floor-probe": block}})
    parts = render(styled, "type-floor-probe", BlockContext(values={}, type_scale=scale), 342, cuts)
    return [part.size_px for part in parts if part.type == "text"]


#: The furniture roles: the paper uses them to FIND a page, so they carry the 10.5 floor
#: (`tokens.furniture_floor_px`), not the 11 px floor a line of reading text carries.
FURNITURE_ROLES = frozenset(
    {
        "label",
        "folio",
        "cover-date",
        "picture-label",
        "more-figure",
        "more-link",
        "more-source",
        "up-label",
        "head-label",
    }
)


def test_no_phone_type_role_emits_below_the_style_floor() -> None:
    """Each role's phone cell comes from the sheet, and neither floor is crossed.

    Re-pinned by the token sheet (Q3, the two floors): a phone is no longer A4 x 0.93/0.75,
    it is its own cell per role, so the old "the scale holds the floor" law becomes "the
    cell holds the floor it belongs to". A reading role is never under `read_floor_px` (11);
    a furniture role (a label, a folio, a figure line) is never under `furniture_floor_px`
    (10.5). A number under either is a defect even on an unshot day.
    """
    from app.curated.flow.book import cuts_for

    style = load_style()
    phone = next(frame for frame in style.frames if frame.frame_id == "phone")
    cuts = cuts_for(style)
    offenders = [
        (role, size, floor)
        for role in style.types
        for size in _render_a_role(style, role, phone.type_scale, cuts)
        for floor in [
            style.tokens.furniture_floor_px if role in FURNITURE_ROLES else style.tokens.floor_px
        ]
        if size < floor
    ]
    assert offenders == []


def test_a_type_role_set_at_the_floor_is_allowed() -> None:
    """The boundary control: a role measured exactly at the floor is legitimate, not an error."""
    from app.curated.flow.book import cuts_for

    style = load_style()
    floor = style.tokens.floor_px
    role = "floor-control"
    styled = style.model_copy(
        update={
            "types": {
                **style.types,
                role: TypeSpec(cut="newsreader-400-opsz16", size_px=floor, line_px=floor + 2),
            }
        }
    )
    assert _render_a_role(styled, role, TypeScale(), cuts_for(style)) == [floor]
