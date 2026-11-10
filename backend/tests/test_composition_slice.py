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
    reconcile,
    surface_plan,
)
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
        findings = reconcile(emission_ledger(contract), plan=surface_plan(contract, shape=shape))
        assert findings == [], f"{shape}: {[finding.code for finding in findings]}"


def test_the_fixture_repeats_emphasis_without_replacing_paragraphs():
    material = fixture()
    contract = build_intent(material)
    plan = surface_plan(contract)
    body = material["items"][0]["body"]

    assert {repeat.device for repeat in emission_ledger(contract).repeats} == {
        "pull_quote",
        "figure",
    }
    drawn = {
        block["block"]: block["text"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
        if block["kind"] == "paragraph"
    }
    for index, text in drawn.items():
        assert text == body[index]["text"], "a drawn paragraph is the whole source block"
    assert any(
        region.get("repeat") is True for page in plan["pages"] for region in page.get("regions", ())
    )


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
    body = material["items"][0]["body"]
    assert rows[0].reason.params == {
        "identity": asset_identity(str(body[2]["url"])),
        "block": 21,
        "height_px": None,
        "ratio": None,
        "evidence": "alt",
    }, "the copy carries the same asset identity as the picture it repeats, and the source's words"
    assert contract.repeats_kept == (), (
        "nothing printed on identity alone: the fixture's repeats carry their own evidence"
    )


def test_the_build_report_counts_each_kept_repeat_per_snapshot(tmp_path):
    """`picture.repeat-kept` is visible where an exclusion is visible, and it never refuses.

    The policy changes what a reader sees — a second photograph may print — so the build report
    carries the count per snapshot, per shape, with one row per occurrence. The code is recorded,
    not blocking: the gate stays green with the record present, which is the difference between
    "this picture printed and we know why" and "this page is wrong".
    """
    from app.composition.intent import slice_report
    from app.composition.intent.report import blocking

    material = fixture()
    body = material["items"][0]["body"]
    # The same occurrence with its divider `alt` removed: identity alone proves nothing, so it
    # prints, and the report is the only place that says so.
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
        kept = report["repeats_kept"][shape]
        assert kept["count"] == 1, f"{shape}: one repeat printed for want of evidence"
        assert kept["rows"][0]["code"] == "picture.repeat-kept"
        assert kept["rows"][0]["params"]["block"] == 21
        assert f"{shape}/picture.repeat-kept" in report["findings"]
    assert blocking(report["findings"]) == [], "an observation, not a refusal: the gate stays green"


def test_the_fixture_holds_an_item_and_says_so():
    ledger = emission_ledger(build_intent(fixture()))
    assert [row.item for row in ledger.omissions] == ["item-01"]
    assert ledger.omissions[0].reason.code == "held.not-in-this-slice"
