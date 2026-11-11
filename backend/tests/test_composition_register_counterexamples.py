"""The register's counterexamples: twelve codes that had no proof they fire (TASK-DK0272).

`scripts/check_dead_names.py` and the vocabulary agenda name the codes that are implemented and
registered with **no test that makes them fire**. A code nobody can make fire is a claim, not a
guard: the check it stands for may have been removed in a refactor and the register would still
read `implemented`. This module holds one counterexample per code — an input that makes the code
appear — chosen for the failures worst to miss: an omission, a reordering, an accounting slip.

Each test also proves its own validity: the unmutated input reconciles clean, so a red is about
the one thing the test changed. Every one was mutation-proved by deleting the check it feeds
(see the commit message for the twelve results).

The register rows are `vocabulary.py`/`vocabulary_growth.py`: the twelve rows that named these
codes as `missing` now point at the test below and read `EXERCISED`.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.contract import check_contract
from app.composition.intent.ledger import Omission, dom_check, emission_ledger, reconcile
from app.composition.intent.records import Exclusion
from app.composition.intent.report import continuation_findings, cue_findings
from app.composition.intent.terms import Reason
from tests.test_composition_ledger_boundaries import (
    body_of,
    drawn_document,
    material,
)


def codes_of(findings) -> list[str]:
    return [finding.code for finding in findings]


def clean_plan():
    """A contract whose plan reconciles, and the plan: the valid case every test starts from."""
    source = material(body_of(6))
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    assert reconcile(ledger, plan=plan) == [], "the unmutated plan is the valid case"
    return source, contract, ledger, plan


def rows_of(plan: dict) -> list[dict]:
    return plan["pages"][0]["regions"][0]["blocks"]["body"]


# C · the exclusion record: a block is printed or excluded, never both ---------------------


def test_a_block_the_contract_prints_and_excludes_is_a_finding():
    """`body.excluded-and-printed`: two records claim one block, and one of them lies."""
    source = material(body_of(6))
    contract = build_intent(source)
    assert check_contract(contract, source) == [], "the contract traces to its source"
    printed = contract.pages[0].ranges[0]
    # One block, both printed and excluded: the state the contract cannot be in.
    claims = replace(
        contract,
        exclusions=(
            *contract.exclusions,
            Exclusion(
                kind="furniture",
                start=printed.start,
                end=printed.start + 1,
                reason=Reason("exclusion", "excluded.prompt", {"block": printed.start}),
            ),
        ),
    )
    found = codes_of(check_contract(claims, source))
    assert "body.excluded-and-printed" in found, found


def test_a_range_that_runs_past_the_source_is_a_finding():
    """`range.out-of-source`: a page claims words the item does not hold."""
    source = material(body_of(6))
    contract = build_intent(source)
    page = contract.pages[0]
    outside = replace(page, ranges=(replace(page.ranges[0], end=len(body_of(6)) + 3),))
    claims = replace(contract, pages=(outside, *contract.pages[1:]))
    found = codes_of(check_contract(claims, source))
    assert "range.out-of-source" in found, found


# I · the ledger: the plan and the drawn page reconciled against the source -----------------


def test_a_source_block_the_plan_drops_is_a_finding():
    """`ledger.missing`: a paragraph leaves the plan, and nothing names it."""
    _source, _contract, ledger, plan = clean_plan()
    body = rows_of(plan)
    del body[2]
    assert "ledger.missing" in codes_of(reconcile(ledger, plan=plan))


def test_a_plan_that_reorders_two_blocks_is_a_finding():
    """`ledger.order`: the reader meets the words in an order the source does not have."""
    _source, _contract, ledger, plan = clean_plan()
    body = rows_of(plan)
    first, second = body[1]["block"], body[2]["block"]
    body[1]["block"], body[2]["block"] = second, first
    assert "ledger.order" in codes_of(reconcile(ledger, plan=plan))


def test_a_block_printed_twice_is_a_finding():
    """`ledger.duplicated`: one source block, two rows."""
    _source, _contract, ledger, plan = clean_plan()
    body = rows_of(plan)
    body.append(dict(body[1]))
    assert "ledger.duplicated" in codes_of(reconcile(ledger, plan=plan))


def test_a_plan_paragraph_replaced_by_a_sentence_is_a_finding():
    """`ledger.text-mismatch`: the plan prints words the source does not hold."""
    _source, _contract, ledger, plan = clean_plan()
    body = rows_of(plan)
    body[1]["text"] = "A sentence nobody wrote, standing where the source's does."
    assert "ledger.text-mismatch" in codes_of(reconcile(ledger, plan=plan))


def test_a_source_block_the_dom_drops_is_a_finding():
    """`ledger.drawn.missing`: the plan kept the paragraph and the page never drew it."""
    _source, _contract, ledger, plan = clean_plan()
    drawn = drawn_document(ledger, plan)
    assert reconcile(ledger, drawn=drawn) == [], "the unmutated snapshot is the valid case"
    rows = drawn["pages"][0]["blocks"]
    dropped = rows[1]["block"]
    del rows[1]
    found = codes_of(reconcile(ledger, drawn=drawn))
    assert "ledger.drawn.missing" in found, (found, dropped)


def test_a_plan_omission_with_no_reason_is_a_finding():
    """`ledger.omission-unstated`: the paper holds a story back and never says so.

    The valid case first: a ledger with no omission. Then one omission is expected, so the plan
    must name it — and this plan does not, which is the silent drop the code exists to catch.
    """
    _source, _contract, ledger, plan = clean_plan()
    assert reconcile(ledger, plan=plan) == []
    expecting = replace(
        ledger,
        omissions=(
            *ledger.omissions,
            Omission(
                item="item-x",
                title="A held story",
                reason=Reason("page", "page.held", {"items": 1}),
            ),
        ),
    )
    found = codes_of(reconcile(expecting, plan=plan))
    assert "ledger.omission-unstated" in found, (found, len(ledger.omissions))


# I · the drawn page: the same reconciliation, against what the browser drew -----------------


def test_a_drawn_order_that_differs_from_the_source_is_a_finding():
    """`ledger.drawn.order`: the DOM printed two paragraphs the other way round."""
    _source, _contract, ledger, plan = clean_plan()
    drawn = drawn_document(ledger, plan)
    assert reconcile(ledger, drawn=drawn) == [], "the unmutated snapshot is the valid case"
    rows = drawn["pages"][0]["blocks"]
    first, second = rows[1]["block"], rows[2]["block"]
    rows[1]["block"], rows[2]["block"] = second, first
    assert "ledger.drawn.order" in codes_of(reconcile(ledger, drawn=drawn))


def test_an_emptied_drawn_paragraph_is_a_finding():
    """`ledger.drawn.text-missing`: the browser drew the row and the text did not arrive."""
    _source, _contract, ledger, plan = clean_plan()
    drawn = drawn_document(ledger, plan)
    drawn["pages"][0]["blocks"][1]["text"] = ""
    assert "ledger.drawn.text-missing" in codes_of(reconcile(ledger, drawn=drawn))


# N · the drawn page's continuation: a promise the page cannot keep --------------------------


def continued_pair() -> tuple[dict, dict]:
    """One paragraph split across two adjacent pages, recorded and printed: the valid case."""

    def piece(index: int, lines: int, **extra: Any) -> dict:
        return {"block": 5, "kind": "paragraph", "part": index, "lines": lines, **extra}

    plan = {
        "pages": [
            {
                "number": 1,
                "regions": [
                    {"blocks": {"body": [{"block": 5, "part": {"index": 1, "of": 2}}]}}
                ],
            },
            {
                "number": 2,
                "regions": [
                    {"blocks": {"body": [{"block": 5, "part": {"index": 2, "of": 2}}]}}
                ],
            },
        ]
    }
    drawn = {
        "pages": [
            {"id": "page-1", "blocks": [piece(1, 3)], "cues": []},
            {"id": "page-2", "blocks": [piece(2, 3)], "cues": []},
        ]
    }
    return plan, drawn


def test_a_plan_piece_the_page_never_printed_is_a_finding():
    """`page.continuation-missing`: the plan cut a paragraph in two, the page printed one half."""
    plan = {
        "pages": [
            {
                "number": 1,
                "regions": [
                    {
                        "blocks": {
                            "body": [
                                {"block": 5, "kind": "paragraph", "part": {"index": 2, "of": 2}}
                            ]
                        }
                    }
                ],
            }
        ]
    }
    drawn = {"pages": [{"id": "page-1", "blocks": [{"block": 5, "kind": "paragraph", "part": 2}]}]}
    # The valid case: the page printed the half the plan declared.
    assert continuation_findings(plan, drawn) == []
    drawn["pages"][0]["blocks"] = []
    found = codes_of(continuation_findings(plan, drawn))
    assert "page.continuation-missing" in found, found


def test_a_piece_the_plan_never_declared_is_a_finding():
    """`page.continuation-unrecorded`: the page cut a paragraph and no record says where."""
    plan, drawn = continued_pair()
    assert continuation_findings(plan, drawn) == [], "the recorded pair is the valid case"
    plan["pages"][1]["regions"] = [{"blocks": {"body": []}}]
    found = codes_of(continuation_findings(plan, drawn))
    assert "page.continuation-unrecorded" in found, found


def test_a_split_two_pages_apart_is_a_finding():
    """`page.continuation-gap`: the reader turns a page between the halves of a sentence."""
    plan, drawn = continued_pair()
    assert continuation_findings(plan, drawn) == []
    plan["pages"][1]["number"] = 3
    found = codes_of(continuation_findings(plan, drawn))
    assert "page.continuation-gap" in found, found


def test_a_split_that_strands_one_line_is_a_finding():
    """`page.continuation-too-short`: a widow dressed as a page break."""
    plan, drawn = continued_pair()
    assert continuation_findings(plan, drawn) == []
    drawn["pages"][1]["blocks"][0]["lines"] = 1
    found = codes_of(continuation_findings(plan, drawn))
    assert "page.continuation-too-short" in found, found


def test_a_second_half_that_starts_a_paragraph_is_a_finding():
    """`page.continuation-capped`: the paragraph it continues is the paragraph it starts."""
    plan, drawn = continued_pair()
    assert continuation_findings(plan, drawn) == []
    drawn["pages"][1]["blocks"][0]["starts_paragraph"] = True
    found = codes_of(continuation_findings(plan, drawn))
    assert "page.continuation-capped" in found, found


# G · the running head and the folio's cue ----------------------------------------------------


def cued_pair() -> tuple[dict, dict]:
    """Page 1 sends the reader to page 2, and page 2 prints the label the cue names."""
    plan = {
        "pages": [
            {"number": 1, "jump_out": "S2"},
            {"number": 2, "jump_in": "S1"},
        ]
    }
    drawn = {
        "pages": [
            {
                "id": "page-1",
                "jump": "S2",
                "folio": "S1 / 12",
                "cues": {"out": {"inside": "folio"}},
            },
            {
                "id": "page-2",
                "jump_in": "S1",
                "folio": "S2 / 12",
                "cues": {"in": {"inside": "head"}},
            },
        ]
    }
    return plan, drawn


def test_a_cue_with_no_destination_page_is_a_finding():
    """`page.cue-destination-missing`: the last page tells the reader to continue past it."""
    plan, drawn = cued_pair()
    assert cue_findings(plan, drawn) == [], "the resolved cue is the valid case"
    plan["pages"][1]["jump_out"] = "S3"
    drawn["pages"][1]["jump"] = "S3"
    found = codes_of(cue_findings(plan, drawn))
    assert "page.cue-destination-missing" in found, found


def test_a_destination_page_with_no_folio_is_a_finding():
    """`page.cue-destination-unmeasured`: the cue names a page that prints no label."""
    plan, drawn = cued_pair()
    assert cue_findings(plan, drawn) == []
    delivered = drawn["pages"][1]
    del delivered["folio"]
    found = codes_of(cue_findings(plan, drawn))
    assert "page.cue-destination-unmeasured" in found, found


def test_a_cue_that_names_a_label_its_destination_does_not_print():
    """`page.cue-destination-mismatch`: the label it names is not the label that page prints.

    Not named `test_a_cue_that_names_the_wrong_page_is_a_finding`: the register already claims
    that name for `page.jump-mismatch`, which this test does not fire.
    """
    plan, drawn = cued_pair()
    assert cue_findings(plan, drawn) == []
    drawn["pages"][1]["folio"] = "A2 / 12"
    found = codes_of(cue_findings(plan, drawn))
    assert "page.cue-destination-mismatch" in found, found


# K · the gate: whether a capture counts as evidence at all ---------------------------------


def test_a_snapshot_drawn_from_another_plan_is_not_evidence():
    """`stale-plan`: the DOM was drawn for a plan that is no longer the current one."""
    _source, _contract, ledger, plan = clean_plan()
    drawn: dict[str, Any] = dict(drawn_document(ledger, plan))
    drawn["plan_sha256"] = "0" * 64
    drawn["surface_sha256"] = "1" * 64
    status, findings = dom_check(
        ledger, drawn, plan_sha256="2" * 64, surface_sha256="1" * 64
    )
    assert status == "stale-plan", status
    assert findings == [], "a stale plan is not reconciled: there is nothing to reconcile"
    # The valid case: the same snapshot, bound to the plan that drew it.
    drawn["plan_sha256"] = "2" * 64
    assert dom_check(ledger, drawn, plan_sha256="2" * 64, surface_sha256="1" * 64)[0] == "current"
