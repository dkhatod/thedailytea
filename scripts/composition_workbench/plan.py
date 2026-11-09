"""A procedural Spread: intent, composition, render, fit, and a reproducible artifact.

The generator has five layers, each in its own module, and each one is data:

    material ──► intent ──► composition ──► sheets
                   │            │
                   │            └── format: sheet, margin, type scale, capacity
                   └── order, gestures, reasons     └── ledger: every block, every picture

- **`plan_format`** owns the only absolute pixels.
- **`plan_moves`** reads what a story can support and draws each gesture.
- **`plan_render`** draws a page and records what it emitted, in emission order.
- **`plan_compose`** paginates the intent into exact block ranges and proves the result with
  a ledger; `resolve()` refuses an edition that loses, repeats or reorders material.
- **`plan_fit`** measures sheets in the browser and adjusts capacity per page.

**The production seam is `provenance`.** An edition is not only a plan: reproducing what a
reader saw needs the material that plan was composed from. `edition_json()` therefore carries
an edition hash and a digest per story, over the same fields the composition read. Two
resolves of the same material hash equal; a changed block changes the hash. That is the
smallest honest answer to "can a production archive re-render this page?", and it is not the
whole answer — see `docs/spread-plan.md`.

Usage::

    PYTHONPATH=backend:scripts uv run python -m composition_workbench.plan \\
        --scenario harness-local/corpus/ten-story.scenario.json \\
        --aspects harness-local/review/image-aspects.json \\
        --format a4 --measure \\
        --out harness-local/review/plan-a4.html --plan harness-local/review/plan-a4.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from composition_workbench.directions import Item, load_scenario
from composition_workbench.plan_compose import (  # noqa: F401 - the public surface
    Intent,
    compose,
    intent_for,
    ledger_for,
    paginate,
    resolve,
)
from composition_workbench.plan_fit import fit, node_measure, unresolved
from composition_workbench.plan_format import FORMATS, Format, caps_for  # noqa: F401
from composition_workbench.plan_moves import (  # noqa: F401
    MOVES,
    MoveSpec,
    blocks_of,
    profile,
    units_of,
)
from composition_workbench.plan_render import Edition, Ledger, PagePlan, render  # noqa: F401
from composition_workbench.visions import load_aspects

# ------------------------------------------------------------------ provenance


def story_digest(item: Item) -> str:
    """A stable digest of the material a composition read for one story."""
    payload = {
        "title": item.title,
        "body": list(item.body),
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def edition_hash(edition: Edition, items: dict[str, Item]) -> str:
    """A stable digest of intent + composition + the material it was composed from.

    The same material, intent and format produce the same hash. A changed block, a moved
    page break or a different format changes it, which is what an archive needs to prove it
    is showing the edition it says it is.
    """
    payload = {
        "voice": edition.intent.voice,
        "format": edition.format,
        "intent": asdict(edition.intent),
        "pages": [
            {
                "folio": page.folio,
                "page": page.page,
                "item": page.item_id,
                "start": page.start,
                "printed": page.printed,
                "pictures": page.pictures,
            }
            for page in edition.pages
        ],
        "material": {
            item_id: story_digest(items[item_id]) for item_id in edition.intent.order
        },
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()[:32]


def edition_json(
    edition: Edition, items: dict[str, Item], report: list[dict]
) -> dict:
    """The artifact: intent, composition, ledger, measurement, and provenance."""
    return {
        "edition": edition.intent.edition,
        "voice": edition.intent.voice,
        "format": edition.format,
        "notes": edition.intent.notes,
        "provenance": {
            "edition_hash": edition_hash(edition, items),
            "stories": {
                item_id: story_digest(items[item_id])
                for item_id in edition.intent.order
            },
        },
        "intent": {
            "order": edition.intent.order,
            "opening": edition.intent.opening,
            "strip": edition.intent.strip,
            "turn": edition.intent.turn,
            "reasons": edition.intent.reasons,
        },
        "ledger": asdict(edition.ledger),
        "pages": [
            {
                "folio": page.folio,
                "page": page.page,
                "role": page.role,
                "item_id": page.item_id,
                "start": page.start,
                "moves": [asdict(move) for move in page.moves],
                "printed": page.printed,
                "pictures": page.pictures,
                "note": page.note,
                "reasons": page.reasons,
            }
            for page in edition.pages
        ],
        "measured": report,
        "unresolved": unresolved(report),
    }


# ------------------------------------------------------------------------ cli


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--aspects", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--plan", default=None)
    parser.add_argument("--edition", default="frozen ten-story edition")
    parser.add_argument("--format", choices=sorted(FORMATS), default="a4")
    parser.add_argument("--fixture", choices=["frozen", "quiet", "digest"], default="frozen")
    parser.add_argument("--measure", action="store_true", help="run the fit loop")
    parser.add_argument(
        "--no-contents",
        action="store_true",
        help="open on the lead story instead of a contents page",
    )
    args = parser.parse_args(argv)

    load_aspects(Path(args.aspects) if args.aspects else None)
    scenario = load_scenario(Path(args.scenario))
    items = {item_id: scenario.item(item_id) for item_id in scenario.all_item_ids()}
    if args.fixture == "quiet":
        items = quiet_items()
    elif args.fixture == "digest":
        digests = [item for item in items.values() if profile(item).shape == "digest"][:3]
        if digests:
            items = {item.id: item for item in digests}
    fmt = FORMATS[args.format]
    intent = intent_for(list(items.values()), args.edition)
    contents = not args.no_contents

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    edition, report = fit(
        intent,
        items,
        fmt,
        out_html=out,
        measure=node_measure if args.measure else None,
        contents=contents,
    )
    over = unresolved(report)
    ledger = edition.ledger
    print(
        f"{edition.format}: {len(edition.pages)} pages, {len(over)} sheets over, "
        f"ledger {'complete' if ledger.complete else 'INCOMPLETE'}"
    )
    for story in ledger.stories:
        folios = story["folios"]
        print(
            f"  {story['item']}: blocks {story['blocks_printed']}/{story['blocks_total']} "
            f"pictures {story['pictures_printed']}/{story['pictures_total']} "
            f"folios {folios[0] if folios else '-'}..{folios[-1] if folios else '-'}"
        )
    if args.plan:
        Path(args.plan).write_text(
            json.dumps(edition_json(edition, items, report), indent=1)
        )
    print(f"wrote {out} ({out.stat().st_size} bytes, {len(edition.pages)} pages)")
    if over:
        raise SystemExit(f"{len(over)} sheets still over: {over[:3]}")


QUIET_TEXT = (
    "A paper without pictures is not a paper missing something. It is a paper making a "
    "different argument: that the sentence is the unit of attention.",
    "The measure decides how long a line the eye travels. Too wide and the return sweep "
    "loses its place; too narrow and the rhythm breaks into a list.",
    "Leading is the second decision. A quiet page opens the lines; a dense page closes them. "
    "Neither is better, but the choice has to be made once and kept.",
    "Hierarchy is the third. Without a picture to carry the eye, the headline, the deck and "
    "the first paragraph do all the work.",
    "That is the whole apparatus. The page is a page because the type is set with care, and "
    "because it ends where it said it would end.",
)


def quiet_items() -> dict[str, Item]:
    """A labelled synthetic fixture: one story, no pictures."""
    return {
        "quiet": Item(
            id="quiet",
            title="A page of type, and nothing else",
            source="synthetic fixture",
            body=tuple({"kind": "paragraph", "text": text} for text in QUIET_TEXT),
        )
    }


if __name__ == "__main__":
    main()
