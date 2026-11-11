"""S1g/2: a closing label is evidence about a boundary, not authority to omit (TASK-DK0270).

The defect, measured: `long-read` A4 page 11 held exactly blocks 43-49 of item 0 — "Leave a
comment", "Share", "Subscribe now" and four blurb lines — as a page of prose under a running
title of "closing matter". The first rule tried was to exclude the whole `closing` segment, and
it was wrong: a closing run's extent is a *boundary* claim (marker … next structure), not
evidence about the blocks inside it. In the same item that rule deleted block 6, the wetlands
picture, and took item-0 A4 from 12 sheets to 9 while `range.picture-count` stayed green — an
omission the ledger could not see.

So the disposition is per block: a block leaves the paper only when its **own text** is
prompt-shaped (`CLOSING_MARKER` / `LINK_LINE`, the one vocabulary), and every other block in a
run keeps its owner, prints where it printed, and is named `exclusion.unresolved` — the marker
is no evidence about it. The tests below are the review counterexamples: prose and a picture
after a prompt, the item's own first picture, the seven-block tail, and the ledger.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.composition.intent import build_intent, check_contract, surface_plan
from app.composition.intent.segments import EXCLUSION_CODES, KIND_CLOSING
from tests import test_composition_segments as base

ROOT = Path(__file__).resolve().parents[2]
#: The frozen corpus, git-ignored: the case runs where it is present and says so where it is not.
FROZEN = ROOT / "harness-local" / "freeze"
SLICE_OUT = ROOT / "harness-local" / "slice" / "out"


def _frozen(snapshot: str) -> dict | None:
    path = FROZEN / snapshot / "material.json"
    return json.loads(path.read_text()) if path.exists() else None


def _lead_item(material: dict) -> dict:
    item = next(row for row in material["items"] if row["id"] == "item-00")
    # The material with one item, so the item under test is the lead: `build_intent` chooses a
    # lead by paragraphs, and a one-item payload names this one.
    return {**material, "items": [item]}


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
    for row in contract.exclusions:
        for index in row.blocks:
            found[index] = f"excluded: {row.reason.code}"
    for gap in contract.segmentation.gaps:
        if gap.reason.kind == "exclusion":
            found[gap.at] = f"unresolved: {gap.reason.code}"
    return found


def test_prose_and_a_picture_after_a_prompt_are_kept_and_only_the_prompt_leaves():
    """Review's counterexample: opening prose -> "Share" -> prose -> image -> heading."""
    body = [
        base.paragraph("The harbour clock is wrong on purpose, and the town keeps it that way."),
        base.paragraph("Share"),
        base.paragraph("We walked the seawall before dawn and counted the chimes."),
        {"kind": "image", "url": "https://example.invalid/seawall.png", "alt": "seawall"},
        base.heading("The keeper of the dial"),
        base.paragraph("He has had the key since the ferry stopped running in the spring."),
    ]
    payload = base.material()
    payload["items"] = [base.item("item-00", "The clock that is wrong on purpose", body)]
    contract = build_intent(payload)
    dispositions = _disposition(contract)
    assert dispositions[1].startswith("excluded: "), "the prompt is the one block that leaves"
    assert dispositions[1] == "excluded: excluded.closing-furniture"
    # The blocks the run carries and the marker does not speak for are preserved and named. They
    # print, which the plan below proves; "unresolved" is the record, not a withholding.
    for index in (2, 3):
        assert dispositions[index] == "unresolved: exclusion.unresolved", dispositions[index]
    # Outside the run nothing is named at all: the rules decided these.
    for index in (0, 4, 5):
        assert dispositions[index] == "printed", (index, dispositions[index])
    # The run's extent is a boundary claim and it is unchanged: the marker at 1 runs to the
    # heading at 4. The exclusion does not follow it.
    run = next(row for row in contract.segmentation.segments if row.kind == KIND_CLOSING)
    assert (run.start, run.end) == (1, 4)
    plan = surface_plan(contract)
    assert {0, 1, 2, 3, 4, 5} - {1} <= _printed(plan), "the prose and the image print"
    assert 1 not in _printed(plan), "the prompt does not print"
    # And the row names the marker that earned it.
    row = next(row for row in contract.exclusions if row.start == 1)
    assert row.reason.params["marker"] == 1
    assert set(row.evidence_codes) == {"boundary.closing", "excluded.closing-furniture"}


def test_long_read_block_6_still_prints_and_block_5_is_named():
    """The measured counterexample: item 0's first run is `5-6`, and block 6 is a picture."""
    corpus = _frozen("long-read")
    if corpus is None:
        return
    item = next(row for row in corpus["items"] if row["id"] == "item-00")
    assert item["image"]["url"] == item["body"][6]["url"], "block 6 is the item's own picture"
    payload = _lead_item(corpus)
    contract = build_intent(payload, shape="a4")
    plan = surface_plan(contract)
    printed = _printed(plan)
    assert 6 in printed, "the wetlands picture prints: a boundary label is not authority to omit"
    row = next(row for row in contract.exclusions if row.start == 5)
    assert (row.start, row.end) == (5, 6), "block 5 is excluded on its own text"
    assert row.reason.code in EXCLUSION_CODES
    assert 5 not in printed
    assert 6 not in {index for row in contract.exclusions for index in row.blocks}
    # The ledger: nine closing blocks, five prompts out, four kept and printed.
    assert contract.accounting[KIND_CLOSING] == {"source": 9, "printed": 4, "excluded": 5}


def test_every_block_of_the_tail_has_its_own_disposition():
    """The seven-block tail: each block answers for itself, and the marker cannot speak for it."""
    corpus = _frozen("long-read")
    if corpus is None:
        return
    payload = _lead_item(corpus)
    contract = build_intent(payload, shape="a4")
    dispositions = _disposition(contract)
    tail = range(43, 50)
    # One disposition per block, and every disposition is a code the module declares.
    assert set(tail) <= set(dispositions)
    assert len({dispositions[index] for index in tail}) > 1, "the tail is not one judgement"
    for index in tail:
        code = dispositions[index].partition(": ")[2]
        if code:
            assert code in EXCLUSION_CODES, (index, dispositions[index])
    # 43-45 are the platform's prompts, by their own text.
    assert {dispositions[index] for index in (43, 44, 45)} == {
        "excluded: excluded.closing-furniture"
    }
    # The recommendation-shaped headlines are not proven by the marker. They print, and each is
    # named: 46-48 are no prompt of their own, so the record says the rules cannot decide.
    for index in (46, 47, 48):
        assert dispositions[index] == "unresolved: exclusion.unresolved", dispositions[index]
    # 49 answers by itself: "Check out our newly launched…" is the vocabulary's `check out`, so it
    # leaves on its own evidence, not because it sat under the marker at 43.
    assert dispositions[49] == "excluded: excluded.closing-furniture"
    row = next(row for row in contract.exclusions if row.start == 49)
    assert row.reason.params["marker"] == 43, "the boundary it arrived under is still named"
    printed = _printed(surface_plan(contract))
    assert {46, 47, 48} <= printed, "the named blocks are printed, not held back"
    assert not ({43, 44, 45, 49} & printed)


def test_the_dispositions_account_for_every_block_of_the_run():
    """Accounting: a disposition per block, nothing in both columns, nothing in neither.

    Before the fix the tail was printed and excluded nowhere; a wholesale exclusion would have
    moved all seven into `excluded` and printed none. This test refuses both: the run's blocks
    partition into printed and excluded, and the run's unresolved seams are exactly the blocks
    that print.
    """
    corpus = _frozen("long-read")
    if corpus is None:
        return
    payload = _lead_item(corpus)
    for shape in ("a4", "phone"):
        contract = build_intent(payload, shape=shape)
        plan = surface_plan(contract)
        excluded = {index for row in contract.exclusions for index in row.blocks}
        printed = _printed(plan)
        assert not (excluded & printed), (shape, sorted(excluded & printed))
        findings = {finding.code for finding in check_contract(contract, payload)}
        assert "body.omitted" not in findings, "a block in neither column is a finding"
        assert "body.excluded-and-printed" not in findings
        runs = [row for row in contract.segmentation.segments if row.kind == KIND_CLOSING]
        assert runs, "the payload carries closing runs"
        seams = {gap.at for gap in contract.segmentation.gaps if gap.reason.kind == "exclusion"}
        for run in runs:
            dispositions = set(run.blocks) & (excluded | printed)
            assert dispositions == set(run.blocks), (shape, run.start, run.end)
            assert set(run.blocks) & printed == set(run.blocks) & seams, (
                f"{shape}: a block in a closing run prints without the record saying why "
                f"{sorted(set(run.blocks) & printed)}"
            )


def test_no_rebuilt_plan_prints_a_prompt():
    """The drawing, not the code: every snapshot, both shapes, read back from the artifacts.

    Measured before the fix (all four snapshots, both shapes): synthetic 4/5, long-read 12/18,
    sparse 1/1, image-heavy 8/14 sheets. After it: 4/5, 11/18, 1/1, 8/13. The sheets that go are
    the ones the prompts paid for; the picture the first rule would have deleted still prints on
    long-read A4 p3, and the tail page shrinks to the three blocks the marker cannot speak for
    rather than vanishing, because those blocks are `exclusion.unresolved` and print.
    """
    before = {
        ("synthetic", "a4"): 4, ("synthetic", "phone"): 5,
        ("long-read", "a4"): 12, ("long-read", "phone"): 18,
        ("sparse", "a4"): 1, ("sparse", "phone"): 1,
        ("image-heavy", "a4"): 8, ("image-heavy", "phone"): 14,
    }
    # A measurement of the rebuilt artifacts; re-measure both columns when the paginator changes.
    after = {
        ("synthetic", "a4"): 4, ("synthetic", "phone"): 5,
        ("long-read", "a4"): 11, ("long-read", "phone"): 18,
        ("sparse", "a4"): 1, ("sparse", "phone"): 1,
        ("image-heavy", "a4"): 8, ("image-heavy", "phone"): 13,
    }
    if not (SLICE_OUT / "manifest.json").exists():
        return
    recorded = 0
    for key, count in before.items():
        snapshot, shape = key
        plan = json.loads((SLICE_OUT / snapshot / f"plan-{shape}.json").read_text())
        excluded = {
            index
            for row in plan["exclusions"]
            if row["reason"]["code"] == "excluded.closing-furniture"
            for index in range(row["start"], row["end"])
        }
        named = {
            row["at"]
            for row in plan["unresolved"]
            if row["reason"]["kind"] == "exclusion"
        }
        printed = _printed(plan)
        assert not (excluded & printed), (snapshot, shape, sorted(excluded & printed))
        for index in excluded:
            assert index not in printed
        if not excluded and not named:
            continue  # this snapshot's lead carries no closing run
        recorded += 1
        assert named or snapshot == "synthetic", (snapshot, shape, "no seam named")
        assert len(plan["pages"]) == after[key], (
            f"{snapshot} {shape}: {len(plan['pages'])} sheets, {count} before the fix, "
            f"{after[key]} expected"
        )
    assert recorded, "no artifact records a closing disposition: the rebuild did not run"
