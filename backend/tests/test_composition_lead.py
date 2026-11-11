"""Which item leads the paper: one author, and the disagreement recorded.

`harness-local/answers.md` Q103 §1. Two rules could name the item that opens the paper —
`contract._choose_lead` (the most paragraphs) and the sequence's own page one — and nothing said
which won, so the answer depended on whether a caller happened to pass a sequence. Decision row 1
of `docs/studies/composition-decisions.md` had no falsifier for exactly that reason.

The rule is symmetric with the roles: **the sequence wins when it supplied one**, the heuristic is
the fallback for the callers that compose with none, and when the two disagree the contract records
the heuristic's pick in `lead.overridden`. A silent override would be a third author; a recorded one
is a sentence a reviewer can read.

These tests are the row's falsifiers: byte-identical with no sequence, the sequence's item wins when
one is supplied, and the disagreement is named instead of resolved in silence.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace

from app.composition.intent.contract import build_intent
from app.composition.intent.pages import PlannedPage, plan_sequence
from app.composition.intent.profile import profile_material
from app.composition.intent.terms import Reason
from app.composition.stance import ARCHETYPES, STANCE_DIR, load_stance

BROADSIDE = load_stance(STANCE_DIR / "broadside.toml")
ALL_PAGES = replace(BROADSIDE, pages=tuple(ARCHETYPES))


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def story(ident: str, *, blocks: int) -> dict:
    return {
        "id": ident,
        "title": f"Story {ident}",
        "source": "A Source",
        "byline": "A Source",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            paragraph(f"Block {n} of {ident}, long enough to be a paragraph.")
            for n in range(blocks)
        ],
    }


def material(*items: dict) -> dict:
    return {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}


def opens(role: str, item: str) -> PlannedPage:
    """A planned page that opens `item`, so the test states the sequence instead of guessing it."""
    return PlannedPage(
        number=1,
        role=role,
        items=(item,),
        gesture=False,
        score=0,
        reason=Reason("page", "page.close", {"why": "stated by the test"}),
    )


def test_no_sequence_leads_with_the_most_paragraphs_and_records_only_that():
    """Byte-identical for the 176 callers that pass no sequence: one reason, no `overridden`."""
    day = material(story("short", blocks=4), story("long", blocks=20))
    contract = build_intent(day)

    assert contract.lead.item == "long", "the heuristic's own rule, unchanged"
    lead = contract.as_dict()["lead"]
    assert lead["reason"]["code"] == "lead.most-paragraphs"
    assert "overridden" not in lead, "nothing was overridden, so nothing is claimed"


def test_the_sequence_names_the_item_that_opens_the_paper():
    """The pass that decides what each page is for also decides who leads."""
    day = material(story("short", blocks=4), story("long", blocks=20))
    sequence = plan_sequence(profile_material(day), ALL_PAGES, pages=2)
    sequence = replace(sequence, pages=(opens("front", "short"), *sequence.pages[1:]))

    contract = build_intent(day, sequence=sequence)

    assert contract.lead.item == "short", "the sequence's page one, not the longest story"
    assert contract.pages[0].segment is not None
    lead = contract.as_dict()["lead"]
    assert lead["reason"] == {
        "kind": "source",
        "code": "sequence",
        "params": {"page_one": "short"},
    }


def test_the_heuristic_it_displaced_is_named():
    """A silent override is a third author: the contract says which rule it displaced, and with
    what, so a reader can see the two answers rather than only the winner."""
    day = material(story("short", blocks=4), story("long", blocks=20))
    sequence = plan_sequence(profile_material(day), ALL_PAGES, pages=2)
    sequence = replace(sequence, pages=(opens("front", "short"), *sequence.pages[1:]))

    lead = build_intent(day, sequence=sequence).as_dict()["lead"]

    assert lead["overridden"] == {"code": "most-paragraphs", "item": "long"}, (
        "the story that would have led says so, beside the one that does"
    )


def test_agreement_records_no_override():
    """Both rules naming the same item is not a disagreement, and a record of one would be noise."""
    day = material(story("long", blocks=20), story("short", blocks=4))
    sequence = plan_sequence(profile_material(day), ALL_PAGES, pages=2)
    sequence = replace(sequence, pages=(opens("front", "long"), *sequence.pages[1:]))

    lead = build_intent(day, sequence=sequence).as_dict()["lead"]

    assert lead["item"] == "long"
    assert "overridden" not in lead


#: The whole contract a caller with no sequence gets, for the two-story day below. Pinned as a
#: digest of every field of every page, on purpose: the claim is byte identity, not three fields
#: of the lead (Q108 §3). A diff here is a change to what 176 callers receive, and the commit that
#: makes it says so. It moved for TASK-DK0291 (the day's second story prints) and again for
#: DK0299: a page's head is the words it DRAWS, not the item's words, so a page that opens a piece
#: mid-edition states a title and no deck or byline. It moved for TASK-DK0300 because the two rules
#: that decide a page changed: a story is placed whole, so the page it takes may be shorter than
#: the front page's target and the contract says `pagination.front-short`, and every record a
#: story earns now names the page the edition prints it on. It moved for TASK-DK0314 because a
#: publisher's promotional run before a story's first section is held: the contract carries one
#: more exclusion, with the position that decided it, and the front page prints the story instead.
#: It moved again for TASK-DK0317: a page that ends with more than `SHORT_SHARE` of its room free
#: states `page.short-for-material`, so the contract carries the statement as well as the page.
#: It moved for TASK-DK0326: the page box states the 15px body it draws rather than 18px, so every
#: estimated block height and line count in the contract is the drawn one.
#: It moved for TASK-DK0330: every conspicuous short page now also states the step of the four-step
#: order it reached and that step's code, so the hole can be argued with instead of noticed.
#: It moved for TASK-DK0339: the plan states its `geometry.picture_floor_px`, and the floor a
#: picture may be reduced to is now 200px on the phone and 210.4px on A4 rather than 140/184.1,
#: so the height every page declares for its pictures moved with it.
#: It moved for TASK-DK0341 turn C: a page states why it carries no opening
#: (`opening_refused`) and the two sheets of a mixed page state the move (`opening_shared`,
#: `opening_handed`), which is the same paper saying more rather than paginating differently.
#: It moved for TASK-DK0347, and this one is a **defect** leaving the record: this day's page 2
#: takes the second story's opening, and the accounting priced those three rows against the first
#: story's segments — `printed 21 / excluded 3` on a paper where every one of the 24 blocks prints.
#: It now reads `24 / 0`, and a placement's `head` states its own words rather than two shapes for
#: one field (a title, and a `(opens, title)` pair).
NO_SEQUENCE = "a130837a1ca7a722adad1dd7ae97e27b7b74ccde562e7b071f844780c7ff46e3"


def test_no_sequence_is_the_whole_contract_a_caller_without_one_already_got():
    """The whole record, not the lead's three fields: a byte comparison is the claim.

    Comparing `lead.item`, `reason` and `overridden` was a hope. This pins the contract, so an
    additive field on the no-sequence path fails here rather than sliding in as "just a record".
    """
    day = material(story("short", blocks=4), story("long", blocks=20))
    record = json.dumps(build_intent(day).as_dict(), sort_keys=True)

    assert hashlib.sha256(record.encode()).hexdigest() == NO_SEQUENCE, (
        "the contract a caller with no sequence receives changed; if that is intended, say so in "
        "the commit and update this digest"
    )
