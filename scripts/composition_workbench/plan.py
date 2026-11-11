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

# Bump when the canonical payload changes shape: an old hash must not be read as a new one.
COMPOSITION_SCHEMA = 2


def story_digest(item: Item) -> str:
    """A stable digest of the material a composition read for one story."""
    payload = {
        "title": item.title,
        "body": list(item.body),
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def composition_payload(
    edition: Edition, items: dict[str, Item], fmt: Format
) -> dict:
    """The canonical, versioned shape an edition hash is computed over.

    It has to include everything that changes what a reader sees: the format's full
    geometry and type scale, every page's role and range, and **each move with its
    parameters**. Hashing only page identity and ranges lets a display scale or a plate cap
    change without the hash moving, which would make the hash a claim about the plan, not
    about the page.
    """
    return {
        "schema": COMPOSITION_SCHEMA,
        "voice": edition.intent.voice,
        "format": asdict(fmt),
        "recipe": {
            "page_budget": edition.intent.page_budget,
            "long_item_words": edition.intent.long_item_words,
            "source_limits": edition.intent.source_limits,
            "sections": edition.intent.sections,
            "lead_stories": edition.intent.lead_stories,
            "briefs": edition.intent.briefs,
            "pictures": edition.intent.pictures,
            "voice": edition.intent.voice,
        },
        "intent": {
            "order": edition.intent.order,
            "opening": edition.intent.opening,
            "strip": edition.intent.strip,
            "turn": edition.intent.turn,
        },
        "pages": [
            {
                "folio": page.folio,
                "page": page.page,
                "role": page.role,
                "item": page.item_id,
                "start": page.start,
                "printed": page.printed,
                "pictures": page.pictures,
                "moves": [
                    {"kind": move.kind, "params": move.params} for move in page.moves
                ],
            }
            for page in edition.pages
        ],
        "material": {
            item_id: story_digest(items[item_id]) for item_id in edition.intent.order
        },
    }


def edition_hash(
    edition: Edition, items: dict[str, Item], fmt: Format | None = None
) -> str:
    """A stable digest of the resolved composition and the material it printed.

    The same material, intent and format produce the same hash. A changed block, a moved
    page break, a display scale, a plate cap or a different format changes it.
    """
    payload = composition_payload(edition, items, fmt or FORMATS[edition.format])
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()[:32]


def measurement_status(report: list[dict], ledger: Ledger) -> str:
    """`clean`, `lossy`, `unresolved` or `unmeasured` — four states, never two.

    An empty report means nobody measured the file. That is not evidence of a clean fit and
    must not read as one. A clean fit is not evidence the paper kept its material either: a
    day of twenty pictures that prints six is `lossy`, and the ledger says which six.
    """
    if not report:
        return "unmeasured"
    if unresolved(report):
        return "unresolved"
    return "lossy" if ledger.pictures_omitted else "clean"


def edition_json(
    edition: Edition,
    items: dict[str, Item],
    report: list[dict],
    *,
    html: str = "",
    contents: str = "front",
    fmt: Format | None = None,
) -> dict:
    """The artifact: intent, composition, ledger, measurement, and provenance."""
    return {
        "edition": edition.intent.edition,
        "voice": edition.intent.voice,
        "format": edition.format,
        "contents": contents,
        "notes": edition.intent.notes,
        "provenance": {
            "schema": COMPOSITION_SCHEMA,
            "edition_hash": edition_hash(edition, items, fmt),
            "measured_digest": (
                hashlib.sha256(html.encode()).hexdigest()[:32] if html else None
            ),
            "stories": {
                item_id: story_digest(items[item_id])
                for item_id in edition.intent.order
            },
        },
        "recipe": {
            "page_budget": edition.intent.page_budget,
            "long_item_words": edition.intent.long_item_words,
            "source_limits": edition.intent.source_limits,
            "sections": edition.intent.sections,
            "lead_stories": edition.intent.lead_stories,
            "briefs": edition.intent.briefs,
            "pictures": edition.intent.pictures,
            "voice": edition.intent.voice,
        },
        "intent": {
            "order": edition.intent.order,
            "opening": edition.intent.opening,
            "strip": edition.intent.strip,
            "turn": edition.intent.turn,
            "placed": edition.intent.placed,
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
        "measured": report or None,
        "status": measurement_status(report, edition.ledger),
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
        "--pages",
        type=int,
        default=0,
        help="ceiling on reading pages; 0 means no ceiling",
    )
    parser.add_argument(
        "--long-item-words",
        type=int,
        default=None,
        help="hold an article longer than this many words instead of printing it (0 disables)",
    )
    parser.add_argument(
        "--source-pages",
        action="append",
        default=[],
        metavar="SOURCE=N",
        help="pages one source may take; repeatable",
    )
    parser.add_argument(
        "--order",
        choices=["ranked", "edition"],
        default="ranked",
        help="keep the edition's own story order instead of ranking by length",
    )
    parser.add_argument(
        "--recipe",
        default="spread",
        help="spread | digest | briefs-forward: the paper's settings",
    )
    parser.add_argument("--lead", type=int, default=None, help="stories with a lead page")
    parser.add_argument("--briefs", type=int, default=None, help="stories teased on briefs pages")
    parser.add_argument(
        "--pictures",
        choices=["one-per-story", "lead-only", "none"],
        default=None,
        help="which stories carry a picture",
    )
    parser.add_argument(
        "--contents",
        choices=["front", "back", "none"],
        default="front",
        help="where the contents list sits: before the lead, after the last story, or nowhere",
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
    from composition_workbench.plan_recipe import preset

    recipe = preset(args.recipe)
    if args.lead is not None or args.briefs is not None or args.pictures is not None:
        recipe = type(recipe)(
            preset=recipe.preset,
            lead_stories=args.lead if args.lead is not None else recipe.lead_stories,
            briefs=args.briefs if args.briefs is not None else recipe.briefs,
            pictures=args.pictures or recipe.pictures,
            order=recipe.order,
            voice=recipe.voice,
        )
    from composition_workbench.plan_recipe import Recipe

    limits = dict(recipe.source_limits)
    for pair in args.source_pages:
        name, _, count = pair.partition("=")
        if not name or not count.isdigit():
            raise SystemExit(f"--source-pages wants SOURCE=N, got {pair!r}")
        limits[name] = int(count)
    recipe = Recipe(
        preset=recipe.preset,
        lead_stories=recipe.lead_stories,
        briefs=recipe.briefs,
        pictures=recipe.pictures,
        order=recipe.order,
        voice=recipe.voice,
        pages=args.pages or recipe.pages,
        long_item_words=(
            args.long_item_words
            if args.long_item_words is not None
            else recipe.long_item_words
        ),
        source_limits=limits,
    )
    intent, budget = recipe.build(
        list(items.values()), args.edition, keep_order=args.order == "edition"
    )
    intent.page_budget = max(0, args.pages)
    contents = args.contents
    if budget:
        print(f"budget: {[reason['code'] for reason in budget]}")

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
        f"ledger {'complete' if ledger.complete else 'INCOMPLETE'}, "
        f"{ledger.pictures_omitted} pictures omitted, "
        f"status {measurement_status(report, ledger)}"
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
            json.dumps(
                edition_json(
                    edition,
                    items,
                    report,
                    html=out.read_text(),
                    contents=contents,
                    fmt=fmt,
                ),
                indent=1,
            )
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
