"""S1g/3: how strong a closing label is, and what it may delete (TASK-DK0270).

A closing run's extent is a **boundary** claim: the platform's marker, plus every block up to the
next structure. It says where a run starts and ends, and nothing about the blocks inside it —
`long-read` item-0's run at `5-6` carries the item's own photograph, and the run at `43-49` carries
four blurb lines. So the disposition is per block, and the decision is a **confidence**:

* `certain` — the whole block is a prompt (`CLOSING_PROMPT`) or a list of names (`LINK_LINE`).
  Only this confidence may exclude a block; the record is `excluded.closing-furniture`.
* `ambiguous` — a prompt-shaped **prefix**, or a two-part pipe list. The shape found the boundary
  and says nothing more: the block prints and is named `exclusion.unresolved`.

The three cases the review reproduced, and which the first two rules got wrong: a party label at
the head of a story is not its photograph, `Share prices fell 12%…` is a sentence, and
`In her natural habitat | Getty` is a caption. Each has a test below, in both directions.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest

from app.composition.intent import (
    build_intent,
    check_contract,
    emission_ledger,
    surface_plan,
)
from app.composition.intent.contract import reconciled
from app.composition.intent.segments import EXCLUSION_CODES, KIND_CLOSING
from app.composition.intent.trailer import (
    AMBIGUOUS,
    CERTAIN,
    CLOSING_MARKER,
    CLOSING_PROMPT,
    LINK_LINE,
    prompt_evidence,
)
from tests import test_composition_segments as base

ROOT = Path(__file__).resolve().parents[2]
#: The real frozen corpus and its invented twin, both git-ignored or tracked as noted.
FROZEN = ROOT / "harness-local" / "freeze"
FIXTURES = ROOT / "scripts" / "slice" / "fixtures"


def _material(snapshot: str) -> dict | None:
    """The material for a snapshot: the frozen corpus when present, else the tracked fixture."""
    frozen = FROZEN / snapshot / "material.json"
    if frozen.exists():
        return json.loads(frozen.read_text())
    fixture = FIXTURES / f"{snapshot}.json"
    if fixture.exists():
        return json.loads(fixture.read_text())
    return None


def _corpus(snapshot: str) -> dict:
    """The material, or a skip that says what is missing and why the test cannot run."""
    material = _material(snapshot)
    if material is None:
        pytest.skip(
            f"harness-local/freeze/{snapshot}/material.json and scripts/slice/fixtures/"
            f"{snapshot}.json are both absent: the private corpus is git-ignored, so this "
            f"measurement has no input here"
        )
    return material


def _lead_item(corpus: dict, item_id: str = "item-00") -> dict:
    """The material with one item, so the item under test is the lead."""
    item = next(row for row in corpus["items"] if row["id"] == item_id)
    return {**corpus, "items": [item]}


def _blocks(page: dict) -> set[int]:
    ranges = page.get("ranges") or ()
    return {index for span in ranges for index in range(span["start"], span["end"])}


def _printed(plan: dict) -> set[int]:
    return {index for page in plan["pages"] for index in _blocks(page)}


def _disposition(contract) -> dict[int, str]:
    """Block -> "excluded: <code>", "unresolved: <code>", or that it prints and says nothing."""
    # The segmentation partitions every block of the payload, so its last end is the block count.
    total = max(row.end for row in contract.segmentation.segments)
    found = dict.fromkeys(range(total), "printed")
    for gap in contract.segmentation.gaps:
        if gap.reason.kind == "exclusion":
            found[gap.at] = f"unresolved: {gap.reason.code}"
    for row in contract.exclusions:
        for index in row.blocks:
            found[index] = f"excluded: {row.reason.code}"
    return found


def test_the_whole_block_is_proof_and_a_prefix_is_only_a_place_to_look():
    """The review's six cases, in both directions, on the rule itself."""
    certain = [
        "Share",
        "Subscribe now",
        "Leave a comment",
        "Give a gift subscription",
        "share.",
        "  LIKE & SUBSCRIBE  ",
        "YouTube | Apple | Spotify | RSS | NPR",
    ]
    ambiguous = [
        "Share prices fell 12% after the announcement.",
        "Check out the old oak at the edge of the village.",
        "In her natural habitat | Getty",
        "Regrettable circumstances | Getty",
        "Send us a tip if you liked the walk.",
        "Subscribe to our newsletter for more of this, every week.",
    ]
    prompts = [text for text in certain + ambiguous if not LINK_LINE.match(text)]
    for text in certain:
        evidence = prompt_evidence(text)
        assert evidence is not None, text
        assert evidence.confidence == CERTAIN, (text, evidence)
    for text in ambiguous:
        evidence = prompt_evidence(text)
        assert evidence is not None, text
        assert evidence.confidence == AMBIGUOUS, (text, evidence)
    assert prompt_evidence("The harbour clock is wrong on purpose.") is None
    # The two anchors are one vocabulary: the proof anchor is the locator with a whole-block end.
    assert CLOSING_PROMPT.pattern.endswith(r"[\s.!\u2026]*$")
    assert CLOSING_PROMPT.pattern.startswith(CLOSING_MARKER.pattern[:-2]), (
        "a block that is proof of furniture is also a boundary; the reverse is not true"
    )
    for text in prompts:
        assert CLOSING_MARKER.search(text.strip()), f"the locator must still fire on {text!r}"


def test_only_certain_evidence_may_exclude_a_block():
    """End to end: the six cases in one closing run, two dispositions, one record each."""
    body = [
        base.paragraph("The harbour clock is wrong on purpose, and the town keeps it that way."),
        base.paragraph("Share"),
        base.paragraph("Share prices fell 12% after the announcement."),
        base.paragraph("Subscribe now"),
        base.paragraph("In her natural habitat | Getty"),
        base.heading("The keeper of the dial"),
        base.paragraph("He has had the key since the ferry stopped running in the spring."),
    ]
    payload = base.material()
    payload["items"] = [base.item("item-00", "The clock that is wrong on purpose", body)]
    contract = build_intent(payload)
    dispositions = _disposition(contract)
    assert dispositions[1] == "excluded: excluded.closing-furniture"
    assert dispositions[3] == "excluded: excluded.closing-furniture"
    for index in (2, 4):
        assert dispositions[index] == "unresolved: exclusion.unresolved", dispositions[index]
    plan = surface_plan(contract)
    printed = _printed(plan)
    assert {2, 4} <= printed, "an ambiguous shape prints"
    assert not ({1, 3} & printed), "a certain prompt does not"
    # The record carries the confidence and the shape that fired, so a reader of the record can
    # tell "not furniture" from "furniture, unproven".
    named = {gap.at: gap.reason.params for gap in contract.segmentation.gaps
             if gap.reason.kind == "exclusion"}
    assert named[2]["confidence"] == AMBIGUOUS and named[2]["shape"] == "boundary.closing"
    assert named[4]["confidence"] == AMBIGUOUS
    assert named[4]["shape"] == "boundary.closing-link-line"
    assert 2 not in {index for row in contract.exclusions for index in row.blocks}


def test_a_separator_line_needs_a_fact_about_its_parts():
    """Separator count is a shape. Deletion needs a second fact, and both are named here."""
    for text in (
        "Paris \u00b7 France \u00b7 1944",  # a dateline
        "The sea | The sky | The shore",  # a caption
        "Politics | Money | Sport",  # a three-part heading
        "In her natural habitat | Getty",  # one pipe: a photo credit
        "Apple | Pear | Plum",  # names, and not platforms
    ):
        assert LINK_LINE.match(text), f"the shape must fire on {text!r}"
        decision = prompt_evidence(text)
        assert decision is not None and decision.confidence == AMBIGUOUS, (text, decision)
    strip = "YouTube | Apple | Spotify | RSS | NPR"
    decision = prompt_evidence(strip)
    assert decision is not None and decision.confidence == CERTAIN, strip
    # Fact 1: every part is a target, whatever the words are.
    dateline = [{"text": "Paris"}, {"text": "France"}, {"text": "1944"}]
    decision = prompt_evidence("Paris \u00b7 France \u00b7 1944", dateline)
    assert decision is not None and decision.confidence == CERTAIN
    # A partial covering is not a covering.
    decision = prompt_evidence("Paris \u00b7 France \u00b7 1944", dateline[:2])
    assert decision is not None and decision.confidence == AMBIGUOUS


def test_both_captions_of_long_read_item_26_print():
    """The frozen captions, composed as the lead: `8` and `11` are the item's, not furniture."""
    corpus = _corpus("long-read")
    payload = _lead_item(corpus, "item-26")
    contract = build_intent(payload, shape="a4")
    dispositions = _disposition(contract)
    plan = surface_plan(contract)
    printed = _printed(plan)
    assert "| Getty" in corpus["items"][3]["body"][8]["text"]
    assert "| Getty" in corpus["items"][3]["body"][11]["text"]
    for index in (8, 11):
        assert dispositions[index] == "unresolved: exclusion.unresolved", dispositions[index]
        assert index in printed, f"caption {index} is the item's picture credit, and it prints"
        assert index not in {i for row in contract.exclusions for i in row.blocks}
    # The run still has furniture at its end, and that block is certain.
    assert dispositions[13] == "excluded: excluded.closing-furniture"



#: Hand-written from the frozen material, block by block: what must happen to each, and why a human
#: says so. The plan is the thing under test; this table is the witness. Nothing in it is derived
#: from the plan, so a rule that deletes the wrong block cannot satisfy it by agreeing with itself.
DISPOSITIONS: Final[tuple[tuple[str, str, int, str, str], ...]] = (
    ("item-00", "excluded", 5, "Give a gift subscription", "a UI prompt"),
    ("item-00", "excluded", 43, "Leave a comment", "a UI prompt"),
    ("item-00", "excluded", 45, "Subscribe now", "a UI prompt"),
    ("item-00", "unresolved", 46, "Understand and resist Broke Behavior.", "a headline"),
    (
        "item-00",
        "unresolved",
        49,
        "Check out our newly launched Swaggy Parents Intel Zone.",
        "a promo sentence, not a prompt",
    ),
    ("item-00", "printed", 6, "", "the item's own photograph: prints, and no rule excludes it"),
    ("item-26", "printed", 8, "In her natural habitat | Getty", "a caption: one pipe, no proof"),
    ("item-26", "printed", 11, "Regrettable circumstances | Getty", "a caption"),
)


#: Hand-written, from what a reader meets in the wild: a navigation strip the platform prints, and
#: three separator lines that are a sentence's citation or a picture's. Not derived from the rule.
NAVIGATION: Final[tuple[tuple[str, str], ...]] = (
    ("YouTube | Apple | Spotify | RSS | NPR", "excluded"),
    ("Paris \u00b7 France \u00b7 1944", "unresolved"),
    ("The sea | The sky | The shore", "unresolved"),
    ("Politics | Money | Sport", "unresolved"),
)


def test_a_separator_line_in_a_run_is_decided_by_this_table(tmp_path: Path):
    """The table is the witness: the strip leaves; the dateline, caption and heading print."""
    lines = [text for text, _expected in NAVIGATION]
    lede = "The harbour clock is wrong on purpose, and the town keeps it that way."
    body = [base.paragraph(lede)]
    body.append(base.paragraph("Share"))  # opens the run; every line below it is inside it
    body += [base.paragraph(text) for text in lines]
    payload = base.material()
    payload["items"] = [base.item("item-00", "The clock that is wrong on purpose", body)]
    written = tmp_path / "navigation.json"
    written.write_text(json.dumps(surface_plan(build_intent(payload, shape="a4"))))
    plan = json.loads(written.read_text())
    printed = _printed(plan)
    excluded = {
        index: row["reason"]["code"]
        for row in plan["exclusions"]
        for index in range(row["start"], row["end"])
    }
    named = {row["at"] for row in plan["unresolved"] if row["reason"]["kind"] == "exclusion"}
    for offset, (text, expected) in enumerate(NAVIGATION):
        block = 2 + offset
        assert body[block]["text"] == text, "the table names the block by its words"
        if expected == "excluded":
            assert excluded.get(block) == "excluded.closing-furniture", (text, excluded.get(block))
            assert block not in printed, text
        else:
            assert block in printed, (text, "must print")
            assert block in named, (text, "must be named")
            assert block not in excluded, text


def test_the_plan_matches_hand_written_dispositions(tmp_path: Path):
    """The table is the witness; the plan, built here, is the thing under test — both ways.

    Forwards: each named block has the disposition a human gave it. Backwards: every block the
    plan excludes as closing furniture has text the vocabulary proves is a prompt, so a prose
    block cannot leave the paper without this test failing.
    """
    for item_id in ("item-00", "item-26"):
        corpus = _corpus("long-read")
        payload = _lead_item(corpus, item_id)
        written = tmp_path / f"{item_id}-a4.json"
        written.write_text(json.dumps(surface_plan(build_intent(payload, shape="a4"))))
        plan = json.loads(written.read_text())
        printed = _printed(plan)
        excluded = {
            index: row["reason"]["code"]
            for row in plan["exclusions"]
            for index in range(row["start"], row["end"])
        }
        named = {row["at"] for row in plan["unresolved"] if row["reason"]["kind"] == "exclusion"}
        body = next(row for row in corpus["items"] if row["id"] == item_id)["body"]
        rows = [row for row in DISPOSITIONS if row[0] == item_id]
        assert rows, "the table names this item"
        for _owner, expected, block, words, why in rows:
            if words:
                assert words in str(body[block].get("text") or ""), (block, words, "not this block")
            if expected == "excluded":
                assert excluded.get(block) == "excluded.closing-furniture", (block, expected, why)
                assert block not in printed, (block, "excluded and printed", why)
            elif expected == "unresolved":
                assert block in named, (block, "the rules must say they cannot decide", why)
                assert block in printed, (block, "named but not printed", why)
                assert block not in excluded, (block, "named and excluded", why)
            else:
                # "printed, no exclusion": it may still be *named* — a picture inside a run
                # prints and says the marker is no evidence about it (`unresolved`) — but nothing
                # may take it off the paper.
                assert block in printed, (block, "printed", why)
                assert block not in excluded, (block, "excluded", why)
        # Consistency, not independence: this asks the production predicate whether the block it
        # excluded was certain, so it approves whatever the predicate approves. The table above is
        # the independent witness; this line only refuses an exclusion with no stated evidence.
        for block, code in excluded.items():
            if code != "excluded.closing-furniture":
                continue
            evidence = prompt_evidence(str(body[block].get("text") or ""))
            assert evidence is not None and evidence.confidence == CERTAIN, (
                block,
                body[block].get("text"),
                "excluded as a prompt, and its own text does not prove it one",
            )


def test_the_page_carrying_the_wetlands_picture_states_the_item():
    """P1b: a page that prints preserved material is not headed "closing matter"."""
    corpus = _corpus("long-read")
    item = next(row for row in corpus["items"] if row["id"] == "item-00")
    title = str(item["title"])
    plan = surface_plan(build_intent(_lead_item(corpus), shape="a4"))
    picture_page = next(page for page in plan["pages"] if 6 in _blocks(page))
    # The picture no longer claims a sheet of its own: it joins the piece the page holds, so the
    # page is headed with the section it opens. P1b's claim is that the page states the item's
    # material and never the platform's label (TASK-DK0285 filled the page the picture was cut to).
    assert picture_page["running_title"] != "closing matter", picture_page["running_title"]
    assert picture_page["segment"] is not None, "the page states the piece it opens"
    assert picture_page["section"] or picture_page["running_title"], "the page names its source"
    for region in picture_page.get("regions") or ():
        # A continuation states its head in the running title, not in the region.
        assert region["blocks"]["title"] in ("", title, picture_page["segment"]["title"])
        assert region["blocks"]["label"] is None, "the item's own page prints no furniture chip"
    tail = next(page for page in plan["pages"] if 46 in _blocks(page))
    # A trailer joins the page it belongs to (TASK-DK0286), so the page is headed with the section
    # it opens. P1b's claim, ratified: never the platform's label.
    assert tail["running_title"] != "closing matter", "the tail prints under the item's material"
    headings = {page["running_title"] for page in plan["pages"] if page.get("ranges")}
    assert "closing matter" not in headings, (
        "no page is headed with the platform's label while it prints the item's material"
    )


def test_counts_never_float_off_the_source():
    material_payload = base.material()
    contract = build_intent(material_payload, shape="a4")
    ledger = emission_ledger(contract)
    assert [row.block for row in ledger.excluded] == [4, 5, 6, 13]
    assert reconciled(contract, plan=surface_plan(contract)) == []
    assert check_contract(contract, material_payload) == []
    assert not [row for row in ledger.reading if row.block in {4, 5, 6, 13}], (
        "an excluded block is never also printed"
    )


def test_long_read_block_6_still_prints_and_block_5_is_named():
    """The measured counterexample: item 0's first run is `5-6`, and block 6 is a picture."""
    corpus = _corpus("long-read")
    item = next(row for row in corpus["items"] if row["id"] == "item-00")
    assert item["image"]["url"] == item["body"][6]["url"], "block 6 is the item's own picture"
    payload = _lead_item(corpus)
    contract = build_intent(payload, shape="a4")
    printed = _printed(surface_plan(contract))
    assert 6 in printed, "the wetlands picture prints: a boundary label is not authority to omit"
    row = next(row for row in contract.exclusions if row.start == 5)
    assert (row.start, row.end) == (5, 6), "block 5 is excluded on its own text"
    assert row.reason.code in EXCLUSION_CODES
    assert 5 not in printed
    assert 6 not in {index for row in contract.exclusions for index in row.blocks}
    assert contract.accounting[KIND_CLOSING] == {"source": 9, "printed": 5, "excluded": 4}


def test_every_block_of_the_tail_has_its_own_disposition():
    """The seven-block tail: each block answers for itself, and the marker cannot speak for it."""
    corpus = _corpus("long-read")
    contract = build_intent(_lead_item(corpus), shape="a4")
    dispositions = _disposition(contract)
    tail = range(43, 50)
    assert set(tail) <= set(dispositions)
    assert len({dispositions[index] for index in tail}) > 1, "the tail is not one judgement"
    for index in tail:
        code = dispositions[index].partition(": ")[2]
        if code:
            assert code in EXCLUSION_CODES, (index, dispositions[index])
    # 43-45 are the platform's prompts, and each is the whole block.
    assert {dispositions[index] for index in (43, 44, 45)} == {
        "excluded: excluded.closing-furniture"
    }
    # The blurb lines are not proven by the marker: 46-48 carry no shape at all, and 49 starts with
    # `check out`, which locates the run and proves nothing about the sentence. All four print.
    for index in (46, 47, 48, 49):
        assert dispositions[index] == "unresolved: exclusion.unresolved", dispositions[index]
    named = {gap.at: gap.reason.params for gap in contract.segmentation.gaps
             if gap.reason.kind == "exclusion"}
    assert named[49]["shape"] == "boundary.closing"
    assert named[49]["marker"] == 43, "the boundary it arrived under is still named"
    assert named[46]["confidence"] == "none", "no shape fired on it at all"
    printed = _printed(surface_plan(contract))
    assert {46, 47, 48, 49} <= printed, "the named blocks are printed, not held back"
    assert not ({43, 44, 45} & printed)


def test_the_dispositions_account_for_every_block_of_the_run():
    """A disposition per block, nothing in both columns, nothing in neither.

    A story held whole has no column to be in: the edition prints no page of it, and the `held`
    record is what names it (TASK-DK0300). The one-item corpus for both shapes is the case: A4
    prints the story, the phone's cannot finish in the pages the paper has.
    """
    corpus = _corpus("long-read")
    payload = _lead_item(corpus)
    for shape in ("a4", "phone"):
        contract = build_intent(payload, shape=shape)
        if contract.held:
            (held,) = contract.held
            assert held.reason.code == "held.needs-block", shape
            assert not [page for page in contract.pages if page.blocks], (
                f"{shape}: no page prints a story that is held"
            )
            continue
        excluded = {index for row in contract.exclusions for index in row.blocks}
        # The plan of the contract's own shape. `surface_plan(contract)` defaults to a4, so
        # the phone case was never exercised: a shape silently tested while the test claimed both.
        printed = _printed(surface_plan(contract, shape=shape))
        assert not (excluded & printed), (shape, sorted(excluded & printed))
        findings = {finding.code for finding in check_contract(contract, payload)}
        assert "body.omitted" not in findings, "a block in neither column is a finding"
        assert "body.excluded-and-printed" not in findings
        runs = [row for row in contract.segmentation.segments if row.kind == KIND_CLOSING]
        assert runs, "the payload carries closing runs"
        # `contract.unresolved` is the settled list (TASK-DK0290): a held block's seam does
        # not stand, and the plan's own `unresolved` list reads the same one.
        seams = {gap.at for gap in contract.unresolved if gap.reason.kind == "exclusion"}
        for run in runs:
            assert set(run.blocks) <= (excluded | printed), (shape, run.start, run.end)
            assert set(run.blocks) & printed == set(run.blocks) & seams, (
                f"{shape}: a block in a closing run prints without the record saying why "
                f"{sorted(set(run.blocks) & printed)}"
            )


def test_no_plan_prints_certain_furniture(tmp_path: Path):
    """The plan, built here from the material, for every snapshot and both shapes.

    Bound to this revision by construction: nothing is read from `harness-local/slice/out/`, so a
    concurrent rebuild cannot move the evidence under the assertion. The plans are written to
    `tmp_path` and asserted as JSON, which is what the surface draws.
    """
    measured: list[str] = []
    for snapshot in ("synthetic", "long-read", "sparse", "image-heavy"):
        corpus = _material(snapshot)
        if corpus is None:
            continue
        measured.append(snapshot)
        for shape in ("a4", "phone"):
            contract = build_intent(corpus, shape=shape)
            plan = surface_plan(contract, shape=shape)
            page_items = {page.number: page.item for page in contract.pages}
            written = tmp_path / f"{snapshot}-{shape}.json"
            written.write_text(json.dumps(plan, sort_keys=True))
            drawn = json.loads(written.read_text())
            # Per item: two items share block indices, so a flat set compares item A's exclusion
            # with item B's page (TASK-DK0291). The claim - furniture never prints, and a named
            # seam does - is the same, checked against the body it belongs to.
            for page in drawn["pages"]:
                item = page_items[page["number"]]
                mine = {
                    row["block"]
                    for region in page.get("regions") or ()
                    for row in (region.get("blocks") or {}).get("body") or ()
                }
                gone = {
                    index
                    for row in drawn["exclusions"]
                    if (row.get("item") or "") == item
                    and row["reason"]["code"] == "excluded.closing-furniture"
                    for index in range(row["start"], row["end"])
                }
                assert not (mine & gone), (snapshot, shape, page["number"], sorted(mine & gone))
            named = {
                row["at"]
                for row in drawn["unresolved"]
                if row["reason"]["kind"] == "exclusion"
            }
            printed = {
                row["block"]
                for page in drawn["pages"]
                for region in page.get("regions") or ()
                for row in (region.get("blocks") or {}).get("body") or ()
            }
            assert named <= printed, (snapshot, shape, sorted(named - printed))
    assert measured, "no material is present, so this asserts nothing"
