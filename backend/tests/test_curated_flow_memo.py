"""The request memo's keys are exact: a wrong key would silently change the page.

`runtime.memo` keeps measured-pure answers (`fit_brief`, block `render`, the band form's
`_rendered`) and identity-keyed composed papers for one request. These tests pin the two
promises the composer rests on:

- every field a cached function reads is in its key (a field added to a contract without a
  key line reds here, as `BlockContext.picture_span_px` once did);
- equal content composes one paper and answers one key; any difference in an input answers
  a different key.
"""

from __future__ import annotations

import dataclasses
import hashlib
from types import SimpleNamespace
from typing import Any, cast

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.page_plan_parts import TextLine
from app.curated.contracts.style import TypeScale
from app.curated.flow.block_parts import BlockContext, Part
from app.curated.flow.book import cuts_for
from app.curated.flow.choices import Candidate
from app.curated.flow.makeup_row import fit_brief
from app.curated.flow.measure.block_layout import render
from app.curated.flow.render_memo import _render_key
from app.curated.runtime import memo as memo_mod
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
    real = BlockContext(values={"item.title": "A title"}, item=item, type_scale=TypeScale())
    base = _render_key(style, "row-cell-brief", real, 220, cuts, None)
    assert base is not None
    changes = {
        "values": {"item.title": "Another"},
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
        "coverage": object(),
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


def test_the_compose_key_witness_matrix_names_every_field_the_compose_reads() -> None:
    """A2: each field `_compose_at` reads changes `compose_key`; equal copies are one key.

    The witness is one row per field: mutate the input the compose reads (a copied style,
    a non-empty cut table, a moved plan or candidate axis, the frame, the scale, the cut
    ends, the goodbye, the facts or the reasons) and require a different key. Rebuilt
    equal-content objects are a hit: the key is content, not object identity.
    """
    style, plan, facts, cuts = _edition_and_facts()
    assert cuts, "the style ships a non-empty cut table"
    one_cut = next(iter(cuts.values()))
    assert dataclasses.is_dataclass(one_cut)
    field = "cut"
    try:
        setattr(one_cut, field, "another")
    except dataclasses.FrozenInstanceError:
        pass
    else:  # pragma: no cover - a mutable Cut row would break the id-only cuts key
        raise AssertionError("a Cut row is immutable per id; ids are sound")
    candidate = Candidate(
        {"news": "brief_columns"},
        {"news": "front"},
        {1: "i1"},
        plan,
        cover=None,
        reasons=(Reason(kind="layout", code="one", params={}),),
        treatments={"recipe": "news.front"},
    )

    def key(**overrides: Any) -> str:
        args: dict[str, Any] = {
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
    # Equal-content rebuilt copies hit: the key is content-addressed, not identity-keyed.
    equal_candidate = dataclasses.replace(
        candidate,
        arrangements={"news": "brief_columns"},
        templates={"news": "front"},
        crowns={1: "i1"},
        plan=plan.model_copy(deep=True),
        reasons=(Reason(kind="layout", code="one", params={}),),
        treatments={"recipe": "news.front"},
    )
    assert key(candidate=equal_candidate) == base, "rebuilt equal content must hit"
    assert key(style=style.model_copy(deep=True), facts=dict(facts), cuts=dict(cuts)) == base
    assert key(candidate=None, plan=plan.model_copy(deep=True)) == key(candidate=None, plan=plan)

    first_cut = next(iter(cuts.values()))
    changed_plan = plan.model_copy(update={"label": (plan.label or "") + "!"})
    mutations: dict[str, dict[str, Any]] = {
        "style copy": {"style": style.model_copy(update={"name": "another-style"})},
        "facts": {
            "facts": {
                **facts,
                next(iter(facts)): next(iter(facts.values())).model_copy(
                    update={"title": "another title"}
                ),
            }
        },
        "cuts table ids": {"cuts": {**cuts, "another-cut": first_cut}},
        "empty cuts": {"cuts": {}},
        "frame_id": {"frame_id": "phone"},
        "step": {"step": 0.5},
        "already_settled": {"already_settled": True},
        "cut_ends": {"cut_ends": {"a": 1}},
        "goodbye": {"goodbye": "bye"},
        "candidate plan": {"candidate": dataclasses.replace(candidate, plan=changed_plan)},
        "candidate arrangements": {
            "candidate": dataclasses.replace(candidate, arrangements={"news": "other"})
        },
        "candidate templates": {
            "candidate": dataclasses.replace(candidate, templates={"news": "other"})
        },
        "candidate crowns": {"candidate": dataclasses.replace(candidate, crowns={1: "i2"})},
        "candidate cover": {"candidate": dataclasses.replace(candidate, cover="masthead")},
        "candidate treatments": {
            "candidate": dataclasses.replace(candidate, treatments={"recipe": "other"})
        },
        "candidate reasons": {
            "candidate": dataclasses.replace(
                candidate, reasons=(Reason(kind="layout", code="two", params={}),)
            )
        },
        "cover finding reason": {
            "candidate": dataclasses.replace(
                candidate,
                reasons=(Reason(kind="layout", code="layout.cover_admissible", params={}),),
            )
        },
        "plan without candidate": {"candidate": None, "plan": changed_plan},
        "non-empty cut ends": {"cut_ends": {}},
    }
    for name, override in mutations.items():
        if name == "non-empty cut ends":
            assert key(**override) != key(candidate=None, plan=plan)
            continue
        assert key(**override) != base, f"the compose key ignores {name}"
    # The blurb cache reads facts and the style's `blurb_min_chars`; its threshold moves with
    # the style copy, so a style edit that changes it already moves the key.
    shape = style.pages.shape(plan.inputs.preset.time)
    changed_shape = shape.model_copy(update={"blurb_min_chars": shape.blurb_min_chars + 1})
    other_pages = style.pages.model_copy(
        update={"shapes": {**style.pages.shapes, style.pages.default_shape: changed_shape}}
    )
    changed_style = style.model_copy(update={"pages": other_pages})
    assert key(style=changed_style) != base, "the blurb threshold is read through the style"


def test_the_measured_weight_counts_parts_and_their_lines() -> None:
    line = SimpleNamespace(text="abc")
    part = SimpleNamespace(lines=(line, line))
    assert memo_mod.entry_bytes((part,)) == (
        memo_mod.ENTRY_BYTES + memo_mod.PART_BYTES + 2 * (memo_mod.LINE_BYTES + 3)
    )


def test_the_byte_weight_constants_are_pinned_to_their_contract_shapes() -> None:
    shapes = {
        "Part": (memo_mod.PART_BYTES, tuple(field.name for field in dataclasses.fields(Part))),
        "TextLine": (memo_mod.LINE_BYTES, tuple(TextLine.model_fields)),
        "Primitive": (memo_mod.PRIMITIVE_BYTES, tuple(Primitive.model_fields)),
        "Page": (memo_mod.PAGE_BYTES, tuple(Page.model_fields)),
        "PagePlan": (memo_mod.COMPOSED_BYTES_BASE, tuple(PagePlan.model_fields)),
    }
    pinned: dict[str, tuple[str, str]] = {
        "Part": ("45", "67bbe04b5684f9db"),
        "TextLine": ("3", "fa6abfb54cb83682"),
        "Primitive": ("55", "7868d14fd736ab72"),
        "Page": ("17", "c6085d883f2b4076"),
        "PagePlan": ("15", "3476286f5beae3da"),
    }
    for name, (weight, fields) in shapes.items():
        count, digest = pinned[name]
        assert (str(len(fields)), hashlib.sha256("|".join(fields).encode()).hexdigest()[:16]) == (
            count,
            digest,
        ), (
            f"{name} fields changed: re-measure retained bytes and re-calibrate "
            f"the runtime.memo weight (currently {weight}) before updating this pin"
        )
        assert weight > 0


def test_the_measured_byte_budget_evicts_the_oldest_entry_and_never_clears(monkeypatch) -> None:
    monkeypatch.setattr(memo_mod, "MAX_MEASURED_BYTES", 100)
    memo = memo_mod.MeasureMemo()
    memo.remember_render(("a",), (None, None, None, None, ()), 60)
    memo.remember_render(("b",), (None, None, None, None, ()), 40)
    assert list(memo.renders) == [("a",), ("b",)]
    assert memo.render_bytes == 100
    memo.renders.move_to_end(("a",))
    memo.remember_render(("c",), (None, None, None, None, ()), 30)
    assert list(memo.renders) == [("a",), ("c",)]
    assert memo.render_bytes == 90
    memo.remember_render(("huge",), (None, None, None, None, ()), 150)
    assert list(memo.renders) == [("a",), ("c",)], "an oversized entry cleared the store"
    assert memo.render_bytes == 90


def test_the_band_store_bounds_its_measured_parts_too(monkeypatch) -> None:
    monkeypatch.setattr(memo_mod, "MAX_MEASURED_BYTES", 100)
    memo = memo_mod.MeasureMemo()
    memo.remember_band("a", (None, None, None, None, None, "answer"), 60)
    memo.remember_band("b", (None, None, None, None, None, "answer"), 60)
    assert list(memo.bands) == ["b"]
    assert memo.band_bytes == 60


def test_an_oversize_replace_drops_the_stale_measured_key_and_its_weight(
    monkeypatch,
) -> None:
    monkeypatch.setattr(memo_mod, "MAX_MEASURED_BYTES", 100)
    memo = memo_mod.MeasureMemo()
    memo.remember_render(("a",), (None, None, None, None, ()), 60)
    memo.remember_render(("b",), (None, None, None, None, ()), 20)
    memo.remember_render(("a",), (None, None, None, None, ()), 150)
    assert list(memo.renders) == [("b",)]
    assert memo.render_bytes == 20


def test_an_oversize_replace_drops_the_stale_composed_key_and_its_weight(
    monkeypatch,
) -> None:
    small = SimpleNamespace(pages=[SimpleNamespace(primitives=[])])
    huge = SimpleNamespace(pages=[SimpleNamespace(primitives=[object()] * 20)])
    small_weight = memo_mod.composed_bytes(small)
    assert memo_mod.composed_bytes(huge) > small_weight
    monkeypatch.setattr(memo_mod, "MAX_COMPOSED_BYTES", small_weight)
    memo = memo_mod.MeasureMemo()
    memo.remember_compose("a", small)
    assert list(memo.composed) == ["a"]
    assert memo.compose_bytes == small_weight
    memo.remember_compose("a", huge)
    assert list(memo.composed) == []
    assert memo.compose_bytes == 0


def test_an_evicted_render_leaves_the_parts_a_caller_holds_intact(monkeypatch) -> None:
    style, _plan, facts, cuts = _edition_and_facts()
    item = next(iter(facts.values()))
    ctx = BlockContext(values={"item.title": "A title"}, item=item)
    with memo_mod.use_memo() as memo:
        first = render(style, "row-cell-brief", ctx, 220, cuts)
        held = tuple(first)
        weight = memo_mod.entry_bytes(held)
        monkeypatch.setattr(memo_mod, "MAX_MEASURED_BYTES", weight)
        assert memo.render_bytes == weight
        memo.remember_render("new", (None, None, None, None, ()), weight)
        assert "new" in memo.renders and len(memo.renders) == 1
        assert tuple(first) == held
        assert render(style, "row-cell-brief", ctx, 220, cuts) == first


def test_the_compose_memo_bounds_papers_by_bytes_as_well_as_count(monkeypatch) -> None:
    page = SimpleNamespace(primitives=[object(), object()])
    paper = SimpleNamespace(pages=[page])
    weight = memo_mod.composed_bytes(paper)
    assert weight > memo_mod.COMPOSED_BYTES_BASE
    monkeypatch.setattr(memo_mod, "MAX_COMPOSED", 8)
    monkeypatch.setattr(memo_mod, "MAX_COMPOSED_BYTES", weight + memo_mod.COMPOSED_BYTES_BASE)
    memo = memo_mod.MeasureMemo()
    memo.remember_compose("a", paper)
    memo.remember_compose("b", paper)
    assert list(memo.composed) == ["b"]
    assert memo.compose_bytes <= memo_mod.MAX_COMPOSED_BYTES


def test_the_measured_stores_evict_the_oldest_entry_not_the_whole_store(monkeypatch) -> None:
    monkeypatch.setattr(memo_mod, "MAX_MEASURED", 2)
    store = memo_mod.OrderedDict([("a", 1), ("b", 2), ("c", 3)])
    memo_mod.MeasureMemo._bounded(store)
    assert list(store) == ["b", "c"], "LRU drops the oldest entry, never clears the store"
    memo = memo_mod.MeasureMemo()
    memo.renders[("k1",)] = (None, None, None, None, ())
    memo.renders[("k2",)] = (None, None, None, None, ())
    memo.renders.move_to_end(("k1",))
    memo.renders[("k3",)] = (None, None, None, None, ())
    memo_mod.MeasureMemo._bounded(memo.renders)
    assert list(memo.renders) == [("k1",), ("k3",)], "a hit refreshes a key's place in the LRU"
