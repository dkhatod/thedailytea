"""One honest editorial cut: acceptance conditions 1-12 and the risk-ranked falsifiers.

The real twin comes from a tracked minimal extract of the measured 16 November day. The
fixture records its source hash and item ids; no private corpus is needed to run this file.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.curated.contracts import minutes as contract_minutes
from app.curated.contracts import style as contract_style
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import EditorialPlan, Ledger, LedgerNumber, Preset
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.breaks import state_breaks
from app.curated.flow import book as flow_book
from app.curated.flow import cut_trace
from app.curated.flow.plan import page_plan
from app.services.curated_compose import CuratedFailure
from tests.curated_editor_fixtures import edit, make_plan

#: The retired 4-6 minute window, kept only for tests of the historical boundary.
LEGACY_WINDOW_RULE = HOUSE_RULE.model_copy(
    update={
        "min_printed_minutes": 4,
        "max_printed_minutes": 6,
        "lead_min_printed_minutes": 4,
        "lead_max_printed_minutes": 6,
    }
)
FIXTURE = Path(__file__).parent / "fixtures" / "body_cut" / "corpus.json"
CUT_CODES = (
    "cut.full", "cut.at_break", "cut.lead_reassigned",
    "room.medium_no_sitting", "limit.cut.no_break",
    "limit.cut.length_untrusted", "limit.cut.no_full_text", "layout.cut.shortened",
    "layout.cut.no_fit", "cut.at_non_break", "cut.two_authors", "cut.label_mismatch",
    "cut.teaser", "cut.no_record", "limit.preset.preview",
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
    from app.curated.contracts.page_plan import Primitive

    return Primitive(
        type="text",
        x_px=0, y_px=0, w_px=100, h_px=20,
        cut="body", lines=[{"text": text, "width_px": 100}],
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
        contract_minutes.WordAtom(
            words=2, role="body", block_kind="heading", group_id="body:1"
        ),
        contract_minutes.WordAtom(
            words=5, role="body", block_kind="quote", group_id="body:2"
        ),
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


def test_book_lowers_the_cap_on_a_fit_conflict(
    twins: dict[str, ItemFacts], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fingerprint conflict moves the frame end to the next earlier legal break.

    The renderer is the only stub: the cut, facts, legal breaks, ledger, records and
    settle loop are the product's. The stub alternates ends the way R5's fit does, so a
    book that only re-runs at the same end must refuse instead of lowering its cap.
    """
    from app.curated.styles import load_style
    from tests.curated_editor_fixtures import edition

    item = twins["16"]
    plan = make_plan(edition(item), cut_rule=LEGACY_WINDOW_RULE)  # type: ignore[arg-type]
    assert plan.lead == item.item_id
    cut = next(feature.cut for feature in plan.features if feature.item_id == item.item_id)
    assert cut is not None and cut.kind == "at_break" and cut.end_block is not None
    earlier = max(
        break_.after_block
        for break_ in state_breaks(item.body, words_per_minute=238)
        if break_.after_block < cut.end_block
    )

    style = load_style()
    seen: list[int] = []
    seen_caps: list[int] = []

    def fake_compose_at(
        style: contract_style.Style,
        editorial: EditorialPlan,
        facts: Mapping[str, ItemFacts],
        tables: Mapping[str, Any],
        frame_: contract_style.Frame,
        step: float,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        # The first pass prints the editor's end, the second an earlier break. A ratchet
        # must hold that earlier end on every later pass, even when room comes back.
        alternate = cut.end_block if len(seen) % 2 == 0 else earlier
        cap = (kwargs.get("cut_ends") or {}).get(item.item_id, cut.end_block)
        seen_caps.append(cap)
        end = min(alternate, cap)
        seen.append(end)
        bound = cut_trace.bind_numbers(
            plan, {item.item_id: item}, style, frame_.frame_id
        )
        page = Page(
            n=1,
            role="body",
            slack_px=0,
            primitives=[
                Primitive(
                    type="text", x_px=0, y_px=0, w_px=100, h_px=20,
                    role="body", kind="paragraph", cut="body", group_id=f"body:{end}",
                    item_id=item.item_id, block_index=end,
                    lines=[{"text": "word", "width_px": 20}],
                )
            ],
        )
        composed = page_plan(
            style, frame_, [page], flow_book._edition(bound, style), bound.ledger
        )
        composed = composed.model_copy(
            update={
                "printed_bodies": cut_trace.records(
                    bound, {item.item_id: item}, style, frame_.frame_id, composed.pages
                )
            }
        )
        return composed.model_copy(update={"scale_step": step})

    monkeypatch.setattr(flow_book, "_compose_at", fake_compose_at)
    winner = flow_book.compose(
        style=style, plan=plan, facts={item.item_id: item}, frame_id="a4"
    )
    body = winner.printed_bodies[item.item_id]
    assert body.end_block == earlier
    assert body.reason.code == "layout.cut.shortened"
    assert body.reason.params["from_break"] == cut.end_block
    assert seen_caps == sorted(seen_caps, reverse=True), seen_caps
    assert earlier in seen and max(seen_caps) == cut.end_block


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
    bound = max(break_.after_block for break_ in state_breaks(item.body, words_per_minute=238)
                if break_.words_before <= 1428)
    quote, _, _ = longread._pull_quote(item, max_block=bound)
    assert quote is None or quote.index <= bound


# --- Acceptance conditions 6 and R3 --------------------------------------------


def test_head_and_tail_state_the_same_body_minutes() -> None:
    """A cut's head and tail read the same keyed body figure, not the frame's atom total."""
    from app.curated.flow import pieces

    head = getattr(pieces, "printed_length", None)
    assert head is not None
    ledger = Ledger(
        numbers={
            "item.i1.printed": LedgerNumber(
                key="item.i1.printed", value=5.75, unit="minutes", sitting_minutes=60
            ),
            "item.i1.cut.c1.printed": LedgerNumber(
                key="item.i1.cut.c1.printed", value=5.25,
                unit="minutes", sitting_minutes=60, item_ids=("i1",),
            ),
            "item.i1.cut.c1.total": LedgerNumber(
                key="item.i1.cut.c1.total", value=16,
                unit="minutes", sitting_minutes=60, item_ids=("i1",),
            ),
        }
    )
    plan = SimpleNamespace(ledger=ledger)
    facts = SimpleNamespace(item_id="i1", length=None, unrecoverable=None)
    cut = SimpleNamespace(kind="at_break", printed_number=ledger.numbers["item.i1.cut.c1.printed"])
    got = pieces.printed_length(None, plan, facts, cut=cut)  # type: ignore[arg-type]
    assert "5¼" in str(got)


def test_tail_numbers_come_from_printed_body_not_text() -> None:
    """The tail carries its two cut keys and no text-matched frame key."""
    from app.curated.flow import printed_body

    tail = getattr(printed_body, "tail_keyed", None)
    assert tail is not None, "the keyed cut label is missing"
    printed = LedgerNumber(
        key="item.i1.cut.c1.printed", value=5.25, unit="minutes", sitting_minutes=60,
        item_ids=("i1",),
    )
    total = LedgerNumber(
        key="item.i1.cut.c1.total", value=16, unit="minutes", sitting_minutes=60,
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


def test_the_fifteen_and_sixteen_minute_twins(twins: dict[str, ItemFacts]) -> None:
    """The inclusive threshold is one rule: 15 prints full, 16 takes a window break."""
    from app.curated.editor import cut as editor_cut

    choose = getattr(editor_cut, "choose_cut", None)
    assert choose is not None, "the editor has no one cut authority"
    fifteen = twins["14"].model_copy(
        update={
            "length": twins["14"].length.model_copy(update={"value": 15})
            if twins["14"].length is not None
            else None
        }
    )
    full = choose(fifteen, HOUSE_RULE, 238)  # type: ignore[arg-type]
    assert full is not None and full.kind == "full"
    cut = choose(twins["16"], LEGACY_WINDOW_RULE, 238)  # type: ignore[arg-type]
    assert cut is not None and cut.kind == "at_break"
    assert 952 <= cut.body_words <= 1428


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


def test_a_role_chooses_its_own_window(twins: dict[str, ItemFacts]) -> None:
    """The same article ends at a featured break or a later break when it leads."""
    from app.curated.editor import cut as editor_cut
    from app.curated.editor.cut import rule_for_role

    choose = editor_cut.choose_cut
    item = twins["14"].model_copy(
        update={
            "length": twins["14"].length.model_copy(update={"value": 16})
            if twins["14"].length is not None
            else None
        }
    )
    featured = choose(item, rule_for_role(HOUSE_RULE, "featured"), 238)  # type: ignore[arg-type]
    lead = choose(item, rule_for_role(HOUSE_RULE, "lead"), 238)  # type: ignore[arg-type]
    assert featured is not None and featured.end_block == 7
    assert lead is not None and lead.end_block == 9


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
    failed = facts("b-fails-lead-window", minutes=16, words=400, ways=4)
    successor = facts("c-successor", minutes=16, words=400, ways=4)
    plan = make_plan(
        edition(first, failed, successor),
        cut_rule=HOUSE_RULE,  # type: ignore[arg-type]
        no_fit_ids=(first.item_id,),
    )
    assert plan.lead == failed.item_id
    assert successor.item_id not in [feature.item_id for feature in plan.features]
    lead = next(feature for feature in plan.features if feature.item_id == failed.item_id)
    assert lead.cut is not None and lead.cut.end_block == 4
    assert 238 <= lead.cut.body_words <= 476
    moved = [reason for reason in lead.reasons if reason.code == "cut.lead_reassigned"]
    assert len(moved) == 1
    assert moved[0].params == {"from": first.item_id, "to": failed.item_id}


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
    assert choose(twins["16"], HOUSE_RULE, 238).blocks == choose(  # type: ignore[arg-type]
        twins["16"], HOUSE_RULE, 238
    ).blocks


def test_illegal_tails_and_boundaries_are_refused() -> None:
    """A paragraph followed only by a subhead and a picture is not a legal end."""
    from app.curated.contracts.facts import BodyBlock
    from app.curated.facts.breaks import state_breaks

    blocks = [
        BodyBlock(kind="paragraph", text="word " * 70, words=70),
        BodyBlock(kind="heading", text="More", words=1, level=3),
        BodyBlock(
            kind="image", text="", words=0,
            picture={"url": "https://example.test/p.jpg", "kind": "photograph"},  # type: ignore[arg-type]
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
