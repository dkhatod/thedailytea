"""S1 reproduces from a tracked fixture, with no private article text.

The slice's first revision lived entirely under git-ignored `harness-local/`, so no
other checkout could run it. This test builds the tracked fixture end to end — contract,
ledger, both plans — and reconciles them, so a clean run here means the slice is
reproducible from the repository alone.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.composition.intent import (
    build_intent,
    check_contract,
    emission_ledger,
    surface_plan,
)
from app.composition.intent.contract import reconciled
from app.composition.intent.terms import asset_identity

FIXTURE = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "fixtures" / "synthetic.json"
SURFACE = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "surface"


def fixture() -> dict:
    return json.loads(FIXTURE.read_text())


def test_the_fixture_is_tracked_and_invented():
    assert FIXTURE.exists(), "the slice must be reproducible without harness-local/"
    material = fixture()
    urls = [item["url"] for item in material["items"]]
    assert all(url.startswith("https://example.invalid/") for url in urls)
    assert "invented" in material["blurb"].lower()


def test_the_fixture_slice_reconciles_on_both_shapes():
    material = fixture()
    for shape in ("a4", "phone"):
        # The ledger is per shape: a display repeat prints only where the page made room for
        # it, so the format decides whether the repeat is used at all.
        contract = build_intent(material, shape=shape)
        assert check_contract(contract, material) == []
        findings = reconciled(contract, plan=surface_plan(contract, shape=shape))
        assert findings == [], f"{shape}: {[finding.code for finding in findings]}"


def test_the_fixture_repeats_emphasis_without_replacing_paragraphs():
    material = fixture()
    contract = build_intent(material)
    plan = surface_plan(contract)

    assert {repeat.device for repeat in emission_ledger(contract).repeats} == {
        "pull_quote",
        "figure",
    }
    bodies = {str(i["id"]): i["body"] for i in material["items"]}
    own = {p.number: p.item for p in contract.pages}
    for page in plan["pages"]:
        for region in page.get("regions", ()):
            body = bodies[region.get("item") or own[page["number"]]]
            for block in region.get("blocks", {}).get("body", ()):
                if block["kind"] == "paragraph":
                    assert block["text"] == body[block["block"]]["text"], "a whole block prints"
    repeats = [region for p in plan["pages"] for region in p.get("regions", ())]
    assert any(region.get("repeat") is True for region in repeats)


def test_the_fixture_prints_each_picture_once_and_records_the_divider():
    """The tracked fixture carries the picture rule as a real edition does: two pictures print
    and the third body copy of the first one is a divider, deleted with its own record.

    The fixture states the divider's own evidence (`alt`: "Divider rule between sections"), the
    way a publisher's separator artwork carries one, because identity alone never suppresses
    anything (stock-taking §4.1). No shape reaches the fixture in a clean checkout, so an `alt` is
    the evidence a test can rely on without a render. The evidence is about that occurrence, so
    the copy is deleted whether or not an earlier copy printed (Q24).
    """
    material = fixture()
    contract = build_intent(material)
    ledger = emission_ledger(contract)

    occurrences = [row.occurrence for row in ledger.pictures]
    assert occurrences == [0, 1], "each printed picture numbered by its place in the item"
    assert len({row.url for row in ledger.pictures}) == 2, "two identities, two pictures"
    assert len({asset_identity(str(row.url)) for row in ledger.pictures}) == 2, (
        "the fixture's URLs carry `%23`; the two printed pictures must still be two identities"
    )
    rows = [row for row in contract.exclusions if row.reason.code == "separator.divider"]
    assert [row.blocks for row in rows] == [(21,)]
    assert rows[0].reason.params == {
        "identity": asset_identity(str(material["items"][0]["body"][2]["url"])),
        "block": 21,
        "height_px": None,
        "ratio": None,
        "evidence": "alt",
    }, "the copy carries the same asset identity as the picture it repeats, and the source's words"
    assert contract.identity_uncertain == (), (
        "nothing printed on identity alone: the fixture's repeats carry their own evidence"
    )


def test_a_picture_that_already_printed_is_a_repeat_exclusion_not_a_second_print(tmp_path):
    """The adopted image policy (Q33, amendment 03): one print per article, later copies suppressed.

    This occurrence, its divider `alt` removed, printed and counted in `identity_uncertain`:
    identity alone was not evidence of intent, so the reader got the picture twice. It is now a
    `picture.repeat` exclusion naming the block that printed first, and the gate stays green.
    """
    from app.composition.intent import slice_report
    from app.composition.intent.report import blocking

    material = fixture()
    body = material["items"][0]["body"]
    body[21] = {"kind": "image", "url": body[21]["url"]}
    report = slice_report(
        material,
        snapshot="synthetic",
        origin="",
        out_dir=tmp_path,
        surface_dir=SURFACE,
        reconcile_dom=False,
    )
    for shape in ("a4", "phone"):
        assert report["identity_uncertain"][shape]["count"] == 0, "nothing prints on identity alone"
    contract = build_intent(material)
    excluded = next(row for row in contract.exclusions if row.start == 21)
    assert excluded.reason.code == "picture.repeat"
    assert excluded.reason.params["block"] == 21
    assert excluded.reason.params["first_printed_at_block"] == 2, (
        "the record names the copy that printed, so a reader can find it"
    )
    assert blocking(report["findings"]) == [], "an exclusion, not a refusal: the gate stays green"


def test_the_fixture_holds_an_item_and_says_so():
    # Items print now (TASK-DK0291) until the ceiling stops them: the claim is unchanged.
    material = fixture()  # a lead that fills the ceiling: the item after it is held
    body = material["items"][0]["body"] = [{"kind": "paragraph", "text": "A. " * 14}] * 320
    lead = {**material["items"][0], "body": body}
    ledger = emission_ledger(build_intent({**material, "items": [lead, *material["items"][1:]]}))
    assert [row.item for row in ledger.omissions] == ["item-00"]
    assert ledger.omissions[0].reason.code == "held.needs-block"
