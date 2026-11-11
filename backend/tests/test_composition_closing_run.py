"""DK0278: an unresolved block prints, or a record names it out of the paper.

An `exclusion.unresolved` seam means *this block prints and the rule could not classify it*. On the
`image-heavy` A4 artifacts the run's blocks 32-33 carried that seam, block 31 was excluded and
34 was named nowhere, and no page held any of them: the reader met a hole the records called a
print. The falsifier is not that the accounting sums - it is that **every block of the run is on a
printed page or in an exclusion that names it**, the same claim as `body.omitted` not firing.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent

ROOT = Path(__file__).resolve().parents[2]
FREEZE = ROOT / "harness-local" / "freeze"
SENTENCE = "A sentence of the story that the reader meets in the order it was written. "


def payload(body: list[dict[str, str]]) -> dict:
    return {
        "schema": 1,
        "name": "closing",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/closing",
                "body": body,
                "image": None,
            }
        ],
    }


def paragraph(text: str) -> dict[str, str]:
    return {"kind": "paragraph", "text": text}


def printing(contract) -> set[int]:
    return {block for page in contract.pages for block in page.blocks}


def excluded(contract) -> set[int]:
    return {block for row in contract.exclusions for block in row.blocks}


def closing_runs(contract) -> list[tuple[int, int]]:
    return [(row.start, row.end) for row in contract.segmentation.segments if row.kind == "closing"]


def accounts_for(contract, run: tuple[int, int]) -> None:
    """Every block of the run is printed or excluded, and the ledger says excluded for the rest."""
    start, end = run
    blocks = set(range(start, end))
    printed, dropped = printing(contract), excluded(contract)
    assert blocks <= (printed | dropped), (
        f"blocks {sorted(blocks - (printed | dropped))} of the closing run print nowhere and no "
        f"record names them: printed {sorted(printed & blocks)}, "
        f"excluded {sorted(dropped & blocks)}"
    )
    assert not [row for row in contract.findings if row.code == "body.omitted"], (
        "a block in neither column is a finding"
    )
    row = contract.accounting["closing"]
    assert row["source"] == row["printed"] + row["excluded"], (
        f"the closing ledger does not close: {dict(row)}"
    )


def frozen(snapshot: str) -> dict:
    path = FREEZE / snapshot / "material.json"
    if not path.exists():
        pytest.skip(f"harness-local/freeze/{snapshot}/material.json is absent: no corpus here")
    material = json.loads(path.read_text())
    return {**material, "items": [material["items"][0]]}


def test_image_heavy_prints_the_run_or_names_it_out_of_the_paper():
    """The measured case: 32-33 recorded as printing and printed nowhere, 34 named nowhere."""
    for shape in ("a4", "phone"):
        contract = build_intent(frozen("image-heavy"), shape=shape)
        runs = closing_runs(contract)
        assert runs, "the payload carries a closing run"
        for run in runs:
            accounts_for(contract, run)
        printed = printing(contract)
        assert {32, 33, 34} & printed, f"{shape}: the preserved tail never reaches a page"


def test_long_reads_ledgers_still_close():
    """The fix moves nothing that worked: both shapes close, whatever the shape's own numbers.

    A story the ceiling cannot hold is not a story this paper prints (TASK-DK0300): that shape's
    edition is the close page and the held list, so it has no closing run to account for, and the
    hold is the record that names every block of it.
    """
    for shape in ("a4", "phone"):
        contract = build_intent(frozen("long-read"), shape=shape)
        if contract.held:
            (held,) = contract.held
            assert held.reason.code == "held.needs-block", shape
            assert not [page for page in contract.pages if page.blocks], shape
            continue
        for run in closing_runs(contract):
            accounts_for(contract, run)


def test_a_closing_run_at_the_end_of_the_item_still_reaches_a_page_or_a_record():
    """Adversarial: the run ends the item, so its preserved blocks have no following piece."""
    body = [paragraph(SENTENCE * 4)] * 8
    body += [
        paragraph("Subscribe to our newsletter"),
        paragraph("Read more from the archive"),
        paragraph("The tail that still prints."),
    ]
    contract = build_intent(payload(body))

    (run,) = closing_runs(contract)
    accounts_for(contract, run)
    dropped = excluded(contract)
    assert set(range(*run)) <= (printing(contract) | dropped)


def test_a_run_that_all_prints_is_unchanged():
    """Adversarial: nothing to drop, so nothing changes but the page the tail joins."""
    body = [paragraph(SENTENCE * 4)] * 10 + [paragraph("The tail that still prints.")]
    contract = build_intent(payload(body))

    assert closing_runs(contract) == [], "one plainly printing paragraph is not a closing run"
    assert not contract.exclusions, "nothing leaves the paper"
    assert contract.accounting["closing"]["source"] == 0


def test_a_run_of_certain_prompts_prints_nothing_and_takes_no_page():
    """Adversarial: every block is the platform's own, so there is nothing to preserve."""
    body = [paragraph(SENTENCE * 4)] * 10
    body += [paragraph("Leave a comment"), paragraph("Leave a comment")]
    contract = build_intent(payload(body))

    for run in closing_runs(contract):
        accounts_for(contract, run)
        assert not (printing(contract) & set(range(*run))), "a certain prompt prints nothing"
    furniture = "excluded.closing-furniture"
    dropped = [row for row in contract.exclusions if row.reason.code == furniture]
    assert dropped, "a certain prompt is named as furniture, not printed in silence here"
    assert all(page.blocks for page in contract.pages if page.role != "close"), (
        "no page exists to hold nothing"
    )
