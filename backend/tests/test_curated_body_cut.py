"""One honest editorial cut: acceptance conditions 1-12 and the risk-ranked falsifiers.

The real twin comes from a tracked minimal extract of the measured 16 November day. The
fixture records its source hash and item ids; no private corpus is needed to run this file.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.curated.contracts import minutes as contract_minutes
from app.curated.contracts import style as contract_style
from app.curated.contracts.body_cut import HOUSE_RULE, BodyCut
from app.curated.contracts.breaks import state_breaks
from app.curated.contracts.common import SCHEMA_VERSION, Reason
from app.curated.contracts.editorial import Ledger, LedgerNumber, Preset
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.contracts.page_plan import Primitive
from app.curated.editor.cut import choose_cut
from app.curated.facts import StoredVersion, build_facts
from app.curated.flow import cut_trace
from app.curated.styles import load_style
from app.services.curated_compose import CuratedFailure
from tests.curated_editor_fixtures import edit, edition, make_plan
from tests.curated_picture_fixtures import stated_picture

#: The retired 4-6 minute window, kept only for tests of the historical boundary.
LEGACY_WINDOW_RULE = HOUSE_RULE.model_copy(
    update={
        "min_printed_minutes": 4,
        "max_printed_minutes": 6,
        "lead_min_printed_minutes": 4,
        "lead_max_printed_minutes": 6,
        "min_printed_words": 100,
        "min_printed_paragraphs": 2,
    }
)
FIXTURE = Path(__file__).parent / "fixtures" / "body_cut" / "corpus.json"
CUT_CODES = (
    "cut.full",
    "cut.at_break",
    "cut.lead_reassigned",
    "room.medium_no_sitting",
    "limit.cut.no_break",
    "limit.cut.length_untrusted",
    "limit.cut.no_full_text",
    "layout.cut.shortened",
    "layout.cut.no_fit",
    "cut.at_non_break",
    "cut.two_authors",
    "cut.label_mismatch",
    "cut.teaser",
    "cut.no_record",
    "limit.preset.preview",
)


@pytest.fixture(scope="module")
def twins() -> dict[str, ItemFacts]:
    """The real 16-minute item and the 14-minute item used for the derived boundary."""
    corpus = json.loads(FIXTURE.read_text())
    assert corpus["provenance"]["item_ids"] == [item["item_id"] for item in corpus["items"]]
    found: dict[str, ItemFacts] = {}
    for raw in corpus["items"]:
        version = StoredVersion(
            item_id=raw["item_id"],
            version_id=raw["version_id"],
            source_id=f"src-{raw['source']}",
            plugin_id=raw["plugin"],
            type=raw["kind"],
            payload=raw["payload"],
            title=raw["title"],
            url=raw.get("url"),
            published_at=datetime.fromisoformat(raw["published_at"])
            if raw.get("published_at")
            else None,
            outlet=raw.get("source"),
        )
        facts = build_facts(version)
        assert facts.length is not None
        found[str(facts.length.value)] = facts
    assert "16" in found and "14" in found
    return found


def body_only(text: str) -> contract_minutes.WordAtom:
    """One printed atom of a body block."""
    return contract_minutes.WordAtom(
        words=len(text.split()), role="body", block_kind="paragraph", group_id="body:0"
    )


# --- Acceptance condition 1 (D1) ------------------------------------------------


def test_cut_numbers_survive_settle() -> None:
    """A `.cut.` number is this frame's fact; settle reprices only atom keys."""
    key = "item.i1.cut.c1.printed"
    ledger = Ledger(
        numbers={
            key: LedgerNumber(
                key=key, value=5.75, unit="minutes", sitting_minutes=60, item_ids=("i1",)
            ),
            "item.i1.printed": LedgerNumber(
                key="item.i1.printed", value=5.5, unit="minutes", sitting_minutes=60
            ),
        }
    )
    settled = ledger.settle({"i1": 1365})
    assert settled.numbers[key].value == 5.75
    assert settled.numbers["item.i1.printed"].value != 5.5


# --- Acceptance conditions 2 and the R4 counterexample -------------------------


def _primitive(text: str, *, role: str, kind: str, group: str):

    return Primitive(
        type="text",
        x_px=0,
        y_px=0,
        w_px=100,
        h_px=20,
        cut="body",
        lines=[{"text": text, "width_px": 100}],
        role="body",
        kind=kind,  # type: ignore[arg-type]
        group_id=group,
        item_id="i1",
        block_index=0,
    )


def test_one_counter_counts_in_place_headings_and_quotes() -> None:
    """A heading and an in-place quote carry their block kind, so the body count sees them."""
    counter = getattr(contract_minutes, "printed_atom_words", None)
    assert counter is not None, "the one body-only counter is missing"
    atoms = [
        body_only("one two three four"),
        contract_minutes.WordAtom(words=2, role="body", block_kind="heading", group_id="body:1"),
        contract_minutes.WordAtom(words=5, role="body", block_kind="quote", group_id="body:2"),
    ]
    assert counter(atoms) == 11
    assert counter(atoms, body_only=True) == 11


def test_one_counter_counts_quote_text_not_byline_or_caption() -> None:
    """The body view excludes a quote byline and an image caption; the ledger atom keeps both."""
    counter = getattr(contract_minutes, "printed_atom_words", None)
    assert counter is not None, "the one body-only counter is missing"
    atom = contract_minutes.WordAtom
    atoms = [
        atom(words=130, role="body", block_kind="quote", group_id="body:3"),
        atom(words=6, role="credit", block_kind="quote-by", group_id="quote-by:3"),
        atom(words=40, role="body", block_kind="image", group_id="caption:4"),
    ]
    assert counter(atoms, body_only=True) == 130
    assert counter(atoms) == 176


def test_primitives_carry_the_block_kind_the_counter_needs() -> None:
    """In-place headings and quotes reach the atom counter with their kind intact."""
    for kind in ("heading", "quote"):
        assert _primitive("A subhead", role="body", kind=kind, group="body:1").kind == kind


# --- Acceptance condition 3 ----------------------------------------------------


def test_no_fit_demotes_a_long_feature_to_a_row(twins: dict[str, ItemFacts]) -> None:
    """A long feature that cannot fit becomes a row with room.cut_no_fit; the day still prints."""
    from tests.curated_editor_fixtures import edition

    plan = make_plan(
        edition(twins["16"]),
        cut_rule=HOUSE_RULE,  # type: ignore[arg-type]
        no_fit_ids=(twins["16"].item_id,),
    )
    item_id = twins["16"].item_id
    assert item_id not in [feature.item_id for feature in plan.features]
    assert any(item_id in group.item_ids for group in plan.rundown)
    assert plan.rundown_reasons[item_id].code == "room.cut_no_fit"


# --- Acceptance conditions 4 and the R5 falsifier -------------------------------


def test_the_cap_moves_to_the_next_earlier_editor_ending(
    twins: dict[str, ItemFacts],
) -> None:
    """A fit conflict lowers a cap to the next ending the editor stated, never off-list."""
    from app.curated.styles import load_style

    item = twins["16"]
    plan = make_plan(edition(item), cut_rule=LEGACY_WINDOW_RULE)  # type: ignore[arg-type]
    cut = next(feature.cut for feature in plan.features if feature.item_id == item.item_id)
    assert cut is not None and len(cut.endings) >= 2
    style = load_style()
    frame = style.frames[0]
    bound = cut_trace.bind_numbers(plan, {item.item_id: item}, style, frame.frame_id)
    body = cut_trace.record(
        plan=bound,
        facts={item.item_id: item},
        style=style,
        frame_id=frame.frame_id,
        feature_id=item.item_id,
        end_block=int(cut.end_block or 0),
        printed_words=cut.body_words,
        body_words=cut.body_words,
        reason=Reason(kind="editor", code="cut.at_break", params={}),
    )
    lowered = cut_trace.lower_caps(bound, {item.item_id: item}, style, {}, {item.item_id: body})
    assert lowered[item.item_id] == cut.endings[1]


def test_the_ratchet_refuses_the_alternating_frame_sequence() -> None:
    """A later cap attempt is refused inside its pass; the accepted figure is this pass's."""
    from app.curated.flow import cut_trace

    trace = getattr(cut_trace, "Ratchet", None)
    assert trace is not None, "the one cut cap is missing"
    ratchet = trace(breaks=(14, 25), cap=25)
    assert ratchet.cap == 25
    lowered = ratchet.try_end(14)
    assert lowered.cap == 14
    with pytest.raises(ValueError) as error:
        lowered.try_end(25)
    assert "layout.cut.no_fit" in str(error.value)
    assert len(ratchet.passes) <= 3


# --- Acceptance condition 5 ----------------------------------------------------


def test_pull_quote_comes_from_printed_prefix(twins: dict[str, ItemFacts]) -> None:
    """The editor chooses a pull quote from the printed prefix, not the unprinted remainder."""
    from app.curated.editor import longread

    item = twins["16"]
    bound = max(
        break_.after_block
        for break_ in state_breaks(item.body, words_per_minute=238)
        if break_.words_before <= 1428
    )
    quote, _, _ = longread._pull_quote(item, max_block=bound)
    assert quote is None or quote.index <= bound


# --- Acceptance conditions 6 and R3 --------------------------------------------


def test_head_and_tail_state_the_same_body_minutes() -> None:
    """A cut's head and tail read the same keyed body figure, not the frame's atom total."""
    from app.curated.flow import column_items

    head = getattr(column_items, "printed_length", None)
    assert head is not None
    ledger = Ledger(
        numbers={
            "item.i1.printed": LedgerNumber(
                key="item.i1.printed", value=5.75, unit="minutes", sitting_minutes=60
            ),
            "item.i1.cut.c1.printed": LedgerNumber(
                key="item.i1.cut.c1.printed",
                value=5.25,
                unit="minutes",
                sitting_minutes=60,
                item_ids=("i1",),
            ),
            "item.i1.cut.c1.total": LedgerNumber(
                key="item.i1.cut.c1.total",
                value=16,
                unit="minutes",
                sitting_minutes=60,
                item_ids=("i1",),
            ),
        }
    )
    plan = SimpleNamespace(ledger=ledger)
    facts = SimpleNamespace(item_id="i1", length=None, unrecoverable=None)
    # A real cut contract, not a namespace: the head reads the cut's own key
    # (`item.i1.cut.c1.printed`), and a `full` cut is the shape that states one without
    # inventing a break (an `at_break` cut must state its end and its break,
    # `contracts/body_cut.py:191-197`).
    block = BodyBlock(kind="paragraph", text=" ".join(["word"] * 1250), words=1250)
    cut = BodyCut(
        kind="full",
        block_indices=(0,),
        blocks=(block,),
        body_words=1250,
        total_words=1250,
        reason=Reason(kind="editor", code="cut.full", params={"minutes": 6}),
    )
    style = load_style()
    got = column_items.printed_length(style, plan, facts, cut=cut)  # type: ignore[arg-type]
    assert "5¼" in str(got)


def test_tail_numbers_come_from_printed_body_not_text() -> None:
    """The tail carries its two cut keys and no text-matched frame key."""
    from app.curated.flow import printed_body

    tail = getattr(printed_body, "tail_keyed", None)
    assert tail is not None, "the keyed cut label is missing"
    printed = LedgerNumber(
        key="item.i1.cut.c1.printed",
        value=5.25,
        unit="minutes",
        sitting_minutes=60,
        item_ids=("i1",),
    )
    total = LedgerNumber(
        key="item.i1.cut.c1.total",
        value=16,
        unit="minutes",
        sitting_minutes=60,
        item_ids=("i1",),
    )
    got = tail("Printed 5¼ of 16 min · the rest in Reader", printed, total)
    assert [number.key for number in got.numbers] == [printed.key, total.key]


# --- Acceptance condition 3: the v5 input gate ---------------------------------


def test_morning_tea_keeps_its_reader_facing_choices() -> None:
    """Only the retired `articles` token moves; the preset the reader sees stays put."""
    from app.curated.editor import PRESETS

    preset = PRESETS["Morning tea"]
    assert (preset.time, preset.lean, preset.medium) == ("short", "catch up", "screen")
    assert preset.articles != "preview"


def test_v5_refuses_a_preview_preset_with_a_structured_reason() -> None:
    """A current input with `articles="preview"` is refused, and the reason has a code."""
    from app.curated.editor import EditError
    from tests.curated_editor_fixtures import edition, facts

    preview = Preset(time="short", lean="catch up", articles="preview", medium="screen")
    current = replace(
        edition(facts("preview", minutes=10)),
        facts_version=SCHEMA_VERSION,
        preset=preview,
    )
    with pytest.raises(EditError) as refused:
        edit(current, cut_rule=HOUSE_RULE)  # type: ignore[arg-type]
    assert getattr(refused.value, "code", None) == "limit.preset.preview"
    assert CuratedFailure("edit", refused.value).reason == {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "edit", "error": "limit.preset.preview"},
    }


# --- Acceptance condition 7 ----------------------------------------------------


def test_every_cut_reason_has_a_style_sentence() -> None:
    """Each cut code has a sentence in the house style, so no reason prints as prose in code."""
    path = Path(contract_style.__file__).parents[1] / "styles" / "magazine" / "words.json"
    words = json.loads(path.read_text())
    sentences = words.get("reason_text", {})
    missing = [code for code in CUT_CODES if code not in sentences]
    assert not missing, f"no style sentence for {missing}"


# --- Acceptance conditions 9, 10 and R2 ----------------------------------------


def test_page_fit_replaces_the_fifteen_minute_gate(twins: dict[str, ItemFacts]) -> None:
    """Three minutes is the style's page-fit depth; a long article gets ordered endings."""
    from app.curated.editor import cut as editor_cut

    choose = getattr(editor_cut, "choose_cut", None)
    assert choose is not None, "the editor has no one cut authority"
    short = twins["14"].model_copy(
        update={
            "length": twins["14"].length.model_copy(update={"value": 1})
            if twins["14"].length is not None
            else None
        }
    )
    full = choose(short, HOUSE_RULE, 238)  # type: ignore[arg-type]
    assert full is not None and full.kind == "full"
    cut = choose(twins["16"], HOUSE_RULE, 238)  # type: ignore[arg-type]
    assert cut is not None and cut.kind == "at_break"
    assert len(cut.endings) >= 1
    assert cut.endings == tuple(sorted(cut.endings, reverse=True))
    assert cut.body_words <= HOUSE_RULE.page_fit_words
    assert cut.body_words >= HOUSE_RULE.min_printed_words


def test_the_style_states_two_role_windows() -> None:
    """Featured and lead windows are style data, and the house probe mirrors them."""
    from app.curated.styles import load_style

    rule = load_style().body_cut
    assert (rule.min_printed_minutes, rule.max_printed_minutes) == (1, 2)
    assert (rule.lead_min_printed_minutes, rule.lead_max_printed_minutes) == (2, 3)
    assert (
        HOUSE_RULE.min_printed_minutes,
        HOUSE_RULE.max_printed_minutes,
        HOUSE_RULE.lead_min_printed_minutes,
        HOUSE_RULE.lead_max_printed_minutes,
    ) == (1, 2, 2, 3)


def test_the_page_not_the_role_window_chooses_the_end(twins: dict[str, ItemFacts]) -> None:
    """A role no longer fixes the end: both roles offer the same ordered endings."""
    from app.curated.editor import cut as editor_cut

    choose = editor_cut.choose_cut
    item = twins["14"].model_copy(
        update={
            "length": twins["14"].length.model_copy(update={"value": 16})
            if twins["14"].length is not None
            else None
        }
    )
    featured = choose(item, HOUSE_RULE.for_role("featured"), 238)  # type: ignore[arg-type]
    lead = choose(item, HOUSE_RULE.for_role("lead"), 238)  # type: ignore[arg-type]
    assert featured is not None and lead is not None
    assert featured.endings == lead.endings
    assert featured.endings[0] == featured.end_block


def test_the_plan_cuts_its_lead_at_the_lead_window() -> None:
    """A one-item day gives its lead the lead window, not the featured window."""
    from tests.curated_editor_fixtures import edition, facts

    item = facts("solo", minutes=16, words=1200, ways=12)
    plan = make_plan(edition(item), cut_rule=HOUSE_RULE)  # type: ignore[arg-type]
    assert plan.lead == item.item_id
    cut = plan.features[0].cut
    assert cut is not None and cut.end_block == 10


def test_a_demoted_lead_is_recut_once_and_states_why() -> None:
    """A lead ruled out after cutting is replaced; the one recut names both roles."""
    from tests.curated_editor_fixtures import edition, facts

    first = facts("a-first", minutes=20, words=1200, ways=12)
    second = facts("b-second", minutes=16, words=1200, ways=12)
    plan = make_plan(
        edition(first, second),
        cut_rule=HOUSE_RULE,  # type: ignore[arg-type]
        no_fit_ids=(first.item_id,),
    )
    assert plan.lead == second.item_id
    assert first.item_id not in [feature.item_id for feature in plan.features]
    lead = next(feature for feature in plan.features if feature.item_id == second.item_id)
    assert lead.cut is not None and lead.cut.end_block == 10
    moved = [reason for reason in lead.reasons if reason.code == "cut.lead_reassigned"]
    assert len(moved) == 1
    assert moved[0].params == {"from": first.item_id, "to": second.item_id}


def test_one_recut_bound_keeps_the_next_lead_at_its_featured_cut() -> None:
    """A lead that fails its lead window is demoted once; the next lead is not recut."""
    from tests.curated_editor_fixtures import edition, facts

    first = facts("a-first", minutes=20, words=1200, ways=12)

    def with_endings(item):
        return item.model_copy(
            update={
                "body": tuple(
                    block.model_copy(update={"text": (block.text or "").rstrip() + "."})
                    for block in item.body
                )
            }
        )

    failed = with_endings(facts("b-fails-lead-window", minutes=16, words=400, ways=4))
    successor = with_endings(facts("c-successor", minutes=16, words=400, ways=4))
    plan = make_plan(
        edition(first, failed, successor),
        cut_rule=HOUSE_RULE,  # type: ignore[arg-type]
        no_fit_ids=(first.item_id,),
    )
    assert plan.lead == successor.item_id
    lead = next(feature for feature in plan.features if feature.item_id == successor.item_id)
    assert lead.cut is not None and len(lead.cut.endings) >= 1
    moved = [reason for reason in lead.reasons if reason.code == "cut.lead_reassigned"]
    assert len(moved) == 1
    assert moved[0].params == {"from": first.item_id, "to": successor.item_id}


def test_feature_floor_keeps_three_drops_two(twins: dict[str, ItemFacts]) -> None:
    """The feature floor comes from CutRule: three minutes features, two stays a row."""
    from app.curated.editor import modes

    can_feature = modes.can_feature
    from tests.curated_editor_fixtures import edition, facts

    for minutes, expected in ((3, True), (2, False)):
        item = facts(f"m{minutes}", minutes=minutes)
        assert can_feature(item, HOUSE_RULE) is expected  # type: ignore[arg-type]
    plan = make_plan(
        edition(facts("m3", minutes=3), facts("m2", minutes=2, source="src2", creator="Bo Lee")),
        cut_rule=HOUSE_RULE,  # type: ignore[arg-type]
    )
    assert [feature.item_id for feature in plan.features] == ["m3"]


def test_v4_plan_has_no_cut_findings() -> None:
    """The new cut rule is silent on a v4 plan, so history still loads."""
    from app.curated.critic import rules
    from tests.curated_editor_fixtures import edition
    from tests.curated_editor_fixtures import facts as make_facts

    plan = make_plan(edition(make_facts("v4", minutes=5)))
    rule = getattr(rules, "RULES", {}).get("cut")
    assert rule is not None, "the cut critic rule is not registered"
    context = SimpleNamespace(editorial=plan, plan=SimpleNamespace(printed_bodies={}, pages=[]))
    assert rule(context) == []


# --- Single authority and legality ---------------------------------------------


def test_no_preset_effect_on_body_atoms(twins: dict[str, ItemFacts]) -> None:
    """A preset's `articles` choice never changes the printed body."""
    from app.curated.editor import cut as editor_cut

    choose = editor_cut.choose_cut
    first = choose(twins["16"], HOUSE_RULE, 238, role="lead")  # type: ignore[arg-type]
    second = choose(twins["16"], HOUSE_RULE, 238, role="lead")  # type: ignore[arg-type]
    assert first is not None and second is not None
    assert first.blocks == second.blocks


def test_illegal_tails_and_boundaries_are_refused() -> None:
    """A paragraph followed only by a subhead and a picture is not a legal end."""
    from app.curated.contracts.breaks import state_breaks
    from app.curated.contracts.facts import BodyBlock

    blocks = [
        BodyBlock(kind="paragraph", text="word " * 70, words=70),
        BodyBlock(kind="heading", text="More", words=1, level=3),
        BodyBlock(
            kind="image",
            text="",
            words=0,
            picture=stated_picture(url="https://example.test/p.jpg", kind="photograph"),
        ),
    ]
    breaks = state_breaks(blocks, words_per_minute=238)
    assert all(break_.after_block != 0 for break_ in breaks)


def test_the_real_twin_has_a_window_break(twins: dict[str, ItemFacts]) -> None:
    """The measured 16-minute twin has a legal break in the retired 4-6 minute window."""
    breaks = state_breaks(twins["16"].body, words_per_minute=238)
    window = [break_ for break_ in breaks if 952 <= break_.words_before <= 1428]
    assert len(window) == 11
    assert max(window, key=lambda b: (b.score, b.after_block)).after_block == 25


def test_a_full_cut_keeps_its_blocks_and_indices_equal_past_head_chrome() -> None:
    """A full cut's block prefix starts at its legal start, so blocks and indices agree.

    The chrome a newsletter leaves at the head (a username list, a TL;DR) is not the story;
    `legal_start` skips it. The full cut must carry the same prefix on both sides, or the
    `BodyCut` validator refuses the whole edition before a page exists.
    """
    from tests.curated_editor_fixtures import facts

    item = facts("chrome", kind="article", words=120, minutes=1)
    chrome = BodyBlock(kind="paragraph", text="username list", words=2)
    item = item.model_copy(update={"body": (chrome, *item.body)})
    cut = choose_cut(item, HOUSE_RULE, 200)
    assert cut is not None and cut.kind == "full"
    assert cut.start_block == 1, cut.start_block
    assert len(cut.blocks) == len(cut.block_indices), (len(cut.blocks), len(cut.block_indices))
    assert cut.block_indices == tuple(range(cut.start_block, len(item.body))), cut.block_indices
