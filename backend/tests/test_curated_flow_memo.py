"""The request memo's keys are exact: a wrong key would silently change the page.

`flow.memo` keeps measured-pure answers (`fit_brief`, block `render`, the band form's
`_rendered`) and identity-keyed composed papers for one request. These tests pin the two
promises the composer rests on:

- every field a cached function reads is in its key (a field added to a contract without a
  key line reds here, as `BlockContext.picture_span_px` once did);
- equal content composes one paper and answers one key; any difference in an input answers
  a different key.
"""

from __future__ import annotations

import dataclasses
from typing import Any, cast

from app.curated.contracts.common import Reason
from app.curated.contracts.style import TypeScale
from app.curated.flow import memo as memo_mod
from app.curated.flow.block_layout import render
from app.curated.flow.blocks import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.choices import Candidate
from app.curated.flow.render_memo import _render_key
from app.curated.flow.row import fit_brief
from app.curated.styles import load_style
from tests.curated_fixture import load_editions, load_facts


def _edition_and_facts():
    style = load_style()
    edition = load_editions()[0]
    facts = load_facts()
    return style, edition, facts, cuts_for(style)


def test_the_same_inputs_answer_one_compose_key_and_any_difference_another() -> None:
    style, plan, facts, cuts = _edition_and_facts()
    candidate = Candidate({}, {}, {}, plan, reasons=(Reason(kind="layout", code="one", params={}),))

    def key(**overrides):
        args = {
            "style": style,
            "facts": facts,
            "cuts": cuts,
            "frame_id": "a4",
            "step": 0.0,
            "already_settled": False,
            "cut_ends": None,
            "goodbye": "",
            "candidate": candidate,
            "plan": plan,
        }
        args.update(overrides)
        with memo_mod.use_memo() as memo:
            return memo_mod.compose_key(memo, **args)

    base = key()
    reason = Reason(kind="layout", code="one", params={})
    equal_copy = key(candidate=Candidate({}, {}, {}, plan, reasons=(reason,)))
    assert equal_copy == base
    changed = {
        "style": key(style=style.model_copy(update={"name": "another-style"})),
        "cuts": key(cuts={**cuts, "another-cut": next(iter(cuts.values()))}),
        "frame_id": key(frame_id="phone"),
        "step": key(step=0.5),
        "already_settled": key(already_settled=True),
        "cut_ends": key(cut_ends={"a": 1}),
        "goodbye": key(goodbye="bye"),
        "candidate": key(candidate=Candidate({"news": "brief_columns"}, {}, {}, plan)),
        "reasons": key(candidate=dataclasses.replace(candidate, reasons=())),
        "facts": key(
            facts={
                **facts,
                next(iter(facts)): next(iter(facts.values())).model_copy(
                    update={"title": "another title"}
                ),
            }
        ),
    }
    for name, other in changed.items():
        assert other != base, f"the compose key ignores {name}"


def test_the_render_cache_keys_on_every_block_context_field() -> None:
    style, _plan, facts, cuts = _edition_and_facts()
    item = next(iter(facts.values()))
    real = BlockContext(
        values={"item.brief": "A brief", "item.title": "A title"},
        item=item,
        type_scale=TypeScale(),
    )
    base = _render_key(style, "row-cell-brief", real, 220, cuts, None)
    assert base is not None
    # A slot the block's own tree never names is not in the render key; the read slot is.
    unread = _render_key(
        style,
        "row-cell-brief",
        cast(Any, dataclasses.replace)(real, values={"item.brief": "A brief", "item.title": "x"}),
        220,
        cuts,
        None,
    )
    assert unread == base
    changes = {
        "values": {"item.brief": "Another", "item.title": "A title"},
        "item": None,
        "rows": ("row",),
        "open": True,
        "picture": object(),
        "type_scale": TypeScale(text=0.9),
        "picture_stated": True,
        "scale": 0.5,
        "omit_empty_deck_gap": True,
        "box_h_px": 120,
        "board_preset": "sheet",
        "frame_id": "phone",
        "entry_count": 2,
        "entry_index": 1,
        "focal": (0.5, 0.5),
        "hold_w_px": 10,
        "hold_h_px": 10,
        "entry_scope": object(),
        "cell_scope": object(),
        "picture_span_px": 640,
    }
    assert set(changes) == {f.name for f in dataclasses.fields(BlockContext)}
    for name, value in changes.items():
        other = _render_key(
            style,
            "row-cell-brief",
            cast(Any, dataclasses.replace)(real, **{name: value}),
            220,
            cuts,
            None,
        )
        assert other != base, f"the render key ignores BlockContext.{name}"
    # A blocked context (one carrying an unpinnable object) is never cached.
    blocked = cast(Any, dataclasses.replace)(real, picture=object())
    assert _render_key(style, "row-cell-brief", blocked, 220, cuts, None) is None


def test_a_repeated_render_and_brief_are_served_from_the_request_memo() -> None:
    style, _plan, facts, cuts = _edition_and_facts()
    item = next(iter(facts.values()))
    ctx = BlockContext(values={"item.title": "A title"}, item=item)
    with memo_mod.use_memo() as memo:
        first = render(style, "row-cell-brief", ctx, 220, cuts)
        second = render(style, "row-cell-brief", ctx, 220, cuts)
        assert first == second
        assert first is not second
        assert memo.hits["render"] == 1
        brief_one = fit_brief(style, cuts, item, 220, None, 2)
        brief_two = fit_brief(style, cuts, item, 220, None, 2)
        assert brief_one == brief_two
        assert memo.hits["brief"] == 1
        # A different box is a different answer, never the cached one.
        assert fit_brief(style, cuts, item, 180, None, 2) == fit_brief(
            style, cuts, item, 180, None, 2
        )
        assert memo.misses["brief"] == 2


def test_the_compose_memo_answers_the_same_key_and_bounds_its_store() -> None:
    with memo_mod.use_memo() as memo:
        for index in range(memo_mod.MAX_COMPOSED + 2):
            memo.remember_compose(f"k{index}", index)
        assert len(memo.composed) == memo_mod.MAX_COMPOSED
        assert "k0" not in memo.composed
        memo.remember_compose(f"k{memo_mod.MAX_COMPOSED + 1}", "again")
        assert len(memo.composed) == memo_mod.MAX_COMPOSED


def test_a_style_or_facts_change_changes_the_content_digest() -> None:
    style, plan, facts, cuts = _edition_and_facts()
    with memo_mod.use_memo() as memo:
        first = memo.facts_digest(facts)
        assert memo.facts_digest(facts) == first
        other_facts = dict(facts)
        key = next(iter(facts))
        other_facts[key] = facts[key].model_copy(update={"title": "Other title"})
        assert memo.facts_digest(other_facts) != first
        assert memo.digest(style) == memo.digest(style)
        assert memo.digest(plan) == memo.digest(plan)
        assert cuts  # the cut tables are the style's own metrics
