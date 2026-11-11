"""The paywall rule: a body prints only when it is the whole post (ADR-0070).

The vocabulary is `app.composition.paywall`; the three consumers are the pool
(`EditionReadRepo.load_pool`, proven in `test_paywall_pipeline.py`), the measure
step (`composition.items.block_item`) and the edition read
(`api.v1.edition_entries.item_entry`). This file pins the predicate they share and the two
gates that run without a database.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest

from app.api.v1.edition_entries import item_entry
from app.composition.items import block_item
from app.composition.paywall import (
    BodyState,
    PaywallState,
    Tally,
    Verdict,
    check,
    classify,
    printable,
)
from app.composition.pipeline import ItemRef
from app.repositories.editions import PoolCandidate

NOW = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)


def claim(state: str, body: str, audience: str | None = None) -> dict[str, object]:
    """A whole payload carrying one claim."""
    return {"title": "A post", "paywall": marked(state, body, audience)}


def marked(state: str, body: str, audience: str | None = None) -> dict[str, object]:
    """The claim itself, as a plugin stores it under `payload.paywall`."""
    return {"state": state, "body": body, "audience": audience}


def test_an_item_with_no_claim_prints() -> None:
    """Every type but a paywalled one writes no claim, and prints as before."""
    assert classify({"body": []}) is None
    assert printable({"body": []})


def test_an_explicit_null_claim_is_not_an_absence() -> None:
    """The key is present, so the item claims a paywall and says nothing readable.

    Treating `{"paywall": null}` as "no paywall" would let a bug in a writer
    turn into a printed body, which is the one direction that must not fail open.
    """
    facts = classify({"paywall": None})
    assert facts is not None
    assert facts.readable is False
    assert not printable({"paywall": None})


def test_a_free_post_prints() -> None:
    assert check(claim("free", "full", "everyone")) is Verdict.PRINTABLE


def test_a_paid_post_the_reader_can_read_prints() -> None:
    """The login path stores the whole post (ADR-0044). Refusing it would undo it."""
    assert check(claim("paid", "full", "only_paid")) is Verdict.PRINTABLE


def test_a_paid_preview_does_not_print() -> None:
    assert check(claim("paid", "preview", "only_paid")) is Verdict.REFUSED_PAID


def test_an_unproven_body_does_not_print() -> None:
    """The source could not say which shape this is: no proof, no print."""
    assert check(claim("unverified", "unknown")) is Verdict.REFUSED_UNVERIFIED


def test_free_is_not_a_proof_of_completeness() -> None:
    """A source that says free but stores a fragment still cannot prove the whole."""
    assert check(claim("free", "preview")) is Verdict.REFUSED_UNVERIFIED
    assert check(claim("free", "unknown")) is Verdict.REFUSED_UNVERIFIED


@pytest.mark.parametrize(
    "raw",
    [
        "full",  # not a mapping at all
        {"state": "gratis", "body": "full"},  # a state nobody defined
        {"state": "free", "body": "whole"},  # a body nobody defined
        {"body": "full"},  # no state
        {"state": "free"},  # no body
        {"state": ["free"], "body": ["full"]},  # unhashable, and a list is no claim
        None,  # present and null: malformed evidence, not an absence
    ],
)
def test_a_claim_that_cannot_be_read_is_not_a_proof(raw: object) -> None:
    """A drifted payload fails closed: it may refuse an item, never permit one."""
    assert classify({"paywall": raw}) is not None
    assert not printable({"paywall": raw})


def test_the_evidence_is_kept_but_never_decides() -> None:
    facts = classify(claim("paid", "full", "founding"))
    assert facts is not None
    assert facts.state is PaywallState.PAID
    assert facts.body is BodyState.FULL
    assert facts.audience == "founding"


def test_a_non_string_audience_is_dropped() -> None:
    facts = classify({"paywall": {"state": "paid", "body": "preview", "audience": 7}})
    assert facts is not None
    assert facts.audience is None


def test_the_tally_names_every_verdict_it_can_report() -> None:
    """A frozen count with a missing key would read as "nothing was refused"."""
    tally = Tally()
    assert not tally  # a source nothing classified stays out of the snapshot
    for one in (Verdict.PRINTABLE, Verdict.PRINTABLE, Verdict.REFUSED_PAID):
        tally.add(one)
    assert tally
    assert tally.to_json() == {
        "printable": 2,
        "refused_paid": 1,
        "refused_unverified": 0,
    }


# --- The second gate: a block never measures a body it cannot prove ----------


def article(text: str, paywall: dict[str, object] | None) -> dict[str, object]:
    one: dict[str, object] = {
        "summary": f"Deck of {text}",
        "author": "A Writer",
        "body": [{"kind": "paragraph", "text": f"Body of {text}."}],
    }
    if paywall is not None:
        one["paywall"] = paywall
    return one


def held(payload: dict[str, object]):
    """One candidate as a block holds it, with no source name to print."""
    return block_item(
        PoolCandidate(
            ref=ItemRef(
                item_id=uuid.uuid4(),
                item_version_id=uuid.uuid4(),
                canonical_url="https://a.example/p/one",
                published_at=NOW,
                first_seen_at=NOW,
                source_alias="alpha",
                kind="article",
            ),
            source_id=uuid.uuid4(),
            title="A post",
            url="https://a.example/p/one",
            payload=payload,
        ),
        {},
    )


def test_a_block_does_not_measure_a_body_it_cannot_prove() -> None:
    item = held(article("paid post", marked("paid", "preview")))
    assert item.text == "A post"  # the headline is public; the body is not
    assert item.blocks == ()
    assert item.summary is None


def test_a_block_still_measures_a_whole_body() -> None:
    item = held(article("free post", marked("free", "full")))
    assert "Body of free post." in item.text
    assert len(item.blocks) == 1
    assert item.summary == "Deck of free post"


# --- The last gate: the edition read hands over only a provable body ----------


def edition_row(payload: dict[str, object]) -> dict[str, object]:
    """One row shaped as the edition detail query returns it."""
    return {
        "section_key": "front",
        "position": 0,
        "type": "article",
        "title": "A post",
        "url": "https://a.example/p/one",
        "published_at": NOW,
        "payload": payload,
        "reasons": [],
        "frozen_sources": {},
        "page": "A1",
        "row": 1,
        "col": 1,
        "col_span": 6,
        "row_span": 4,
        "block_key": "lead",
        "role": "main",
        "part": None,
        "parts": None,
        "continues_on_page": None,
        "continued_from_page": None,
        "block_start": 0,
        "block_end": 1,
        "lines": 4,
        "display": None,
    }


def test_the_edition_read_never_hands_over_an_unprovable_body() -> None:
    """The browser is where a body actually escapes, so the read refuses it."""
    entry = item_entry(edition_row(article("paid post", marked("paid", "preview"))))
    assert entry.body is None
    # And an explicit null claim is refused the same way, not read as absent.
    assert item_entry(edition_row({**article("null", None), "paywall": None})).body is None
    # The deck and the headline are what the source publishes to everyone.
    assert entry.title == "A post"
    assert entry.summary == "Deck of paid post"


def test_the_edition_read_still_hands_over_a_whole_body() -> None:
    entry = item_entry(edition_row(article("free post", marked("free", "full"))))
    assert entry.body == [{"kind": "paragraph", "text": "Body of free post."}]
