"""Outside checks on the display list, not on the editor's intentions.

This module deliberately reports only defects it can establish from the primitives. It is
not a completeness certificate: the checks not yet implemented must not be treated as passing.

Run from the repository root: ``uv run python -m app.curated.probes.editors_read --out PATH``.
Pass ``--judge-only`` to recheck cached plans without composing them again.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, of
from app.curated.contracts.page_plan import PagePlan, Primitive

# Scoring anchors live with the command, so it works without a personal local file.
_RUBRIC_ROWS = [
    (
        "Number truth",
        "A desk total contradicts the sitting.",
        "Each number names its quantity and agrees with print.",
    ),
    (
        "Repetition",
        "A story appears twice as editorial content.",
        "Each story appears once; references are clear.",
    ),
    (
        "Lead",
        "A shopping list or transcript leads without reason.",
        "The lead is substantive and fitting for the day.",
    ),
    (
        "Cover",
        "Equal headlines form an undifferentiated list.",
        "The cover has a clear lead and hierarchy.",
    ),
    (
        "Desk hierarchy",
        "A desk has no head or all stories look equal.",
        "Each desk has a named head and evident order.",
    ),
    (
        "Cut quality",
        "A preview stops inside a word, list, quote or code.",
        "A preview ends at a useful, complete thought.",
    ),
    (
        "Pictures",
        "Available video stills print only as rows.",
        "Appropriate stills identify videos without distortion.",
    ),
    (
        "Furniture",
        "Folios name the wrong section or contents skip numbers.",
        "Folios, desk names, counts and contents match.",
    ),
    (
        "Clutter",
        "Logo text, backrefs or duplicated decks print.",
        "Source artifacts are absent; legitimate prose remains.",
    ),
]
RUBRIC = (
    "# Editor's read rubric\n\n"
    "Score each criterion 0-2. Use 1 for a mixed result. Judge the printed paper.\n\n"
    "| Criterion | 0 | 2 |\n| --- | --- | --- |\n"
    + "".join(f"| {name} | {zero} | {two} |\n" for name, zero, two in _RUBRIC_ROWS)
)

# Each expression describes a source artifact, rather than a word that can occur in prose.
CHROME_PATTERNS = {
    "logo_alt": re.compile(r"\b(.{3,40}?)\1\s+logo\.", re.I),
    "backref": re.compile(r"(?:^|\s)<-\s*\S"),
    "crumb": re.compile(r"\b[a-z][a-z0-9-]*//", re.I),
    "doubled_byline": re.compile(r"^(by\s+.{3,}?)\s+\1$", re.I),
}


def _text(primitive: Primitive) -> str:
    return " ".join(line.text for line in primitive.lines).strip()


def _owner_labels(facts: Mapping[str, ItemFacts]) -> dict[str, str]:
    """Map normalised owner labels to source ids; stated names and domains are not labels."""
    labels: dict[str, str] = {}
    for fact in facts.values():
        source_id = getattr(fact, "source_id", "")
        candidates = [source_id, source_id.removeprefix("src-")]
        if getattr(fact, "source_name", None) and getattr(fact, "source_name_kind", None) not in (
            "stated",
            "domain",
        ):
            candidates.append(fact.source_name)
        for label in candidates:
            key = " ".join(label.casefold().split())
            if key and "." not in key:
                labels.setdefault(key, source_id)
    return labels


def editors_read(
    plan: PagePlan, editorial: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> list[dict[str, Any]]:
    """Return structured, content-free findings for defects visible in *plan*."""
    findings: list[dict[str, Any]] = []
    owner_labels = _owner_labels(facts)

    def add(
        check: str,
        page: int,
        detail: str,
        *,
        item_id: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> None:
        row: dict[str, Any] = {
            "check": check,
            "page": page,
            "frame": plan.frame_id,
            "detail_code": detail,
            "params": params or {},
        }
        if item_id is not None:
            row["item_id"] = item_id
        findings.append(row)

    # The cover states the promised sitting; never substitute an editorial estimate.
    numbers = {"thirty": 30, "forty": 40, "forty-five": 45, "sixty": 60, "ninety": 90, "twenty": 20}
    sitting = None
    for page in plan.pages:
        if page.role != "cover":
            continue
        for primitive in page.primitives:
            match = re.search(
                r"\b(\d+|twenty|thirty|forty(?:-five)?|sixty|ninety)\s+minutes\s+for\b",
                _text(primitive),
                re.I,
            )
            if match:
                value = match.group(1).lower()
                sitting = int(value) if value.isdecimal() else numbers[value]
                break
    add(
        "gap.sitting",
        plan.pages[0].n,
        "numeric_sitting_not_in_edition_data",
        params={"advisory": True, "owner_task": "DK0449"},
    )

    seen_titles: dict[str, int] = {}
    seen_blocks: set[tuple[str, str]] = set()
    title_tokens: dict[str, tuple[int, set[str]]] = {}
    quantities: dict[tuple[str, str], tuple[int, int, int]] = {}
    seen_desks: set[str] = set()
    next_ordinal = 1
    for page in plan.pages:
        if page.role != "contents":
            next_ordinal = 1
        primitives = page.primitives
        # An ALSO member is a grouped line, not a repeat; undeclared ones stay findings.
        for primitive in primitives:
            group = primitive.group_id or ""
            if not group.startswith("also:"):
                continue
            principal = group.split(":", 1)[1]
            if not primitive.item_id:
                continue  # the `+N more` line names a count, not a member
            feature = next((f for f in editorial.features if f.item_id == principal), None)
            declared = {line.item_id for line in feature.also} if feature is not None else set()
            if primitive.item_id not in declared:
                add(
                    "story.repeat",
                    page.n,
                    "undeclared_also_member",
                    item_id=primitive.item_id,
                    params={"principal_id": principal},
                )
        if page.role == "body":
            if any(p.role == "title" and p.type == "text" and not p.item_id for p in primitives):
                add(
                    "gap.item_identity",
                    page.n,
                    "unattributed_title",
                    params={"advisory": True, "owner_task": "DK0449"},
                )
            for primitive in primitives:
                item_id = primitive.item_id
                if not item_id or primitive.role not in ("title", "row"):
                    continue
                # One row's block names one place in the paper, not two prints.
                block = primitive.group_id or f"{page.n}:{primitive.role}"
                key = (item_id, block)
                if key in seen_blocks:
                    continue
                seen_blocks.add(key)
                if item_id in seen_titles:
                    add(
                        "story.repeat",
                        page.n,
                        "item_printed_twice",
                        item_id=item_id,
                        params={"first_page": seen_titles[item_id]},
                    )
                else:
                    seen_titles[item_id] = page.n
                    tokens = set(re.findall(r"\b[a-z0-9]{3,}\b", _text(primitive).lower()))
                    if len(tokens) >= 4:
                        title_tokens[item_id] = (page.n, tokens)
        if page.role == "cover":
            headlines = [p for p in primitives if p.item_id and p.role in ("title", "heading")]
            if (
                len(headlines) >= 3
                and not any(p.role == "title" for p in headlines)
                and len({(p.cut, p.size_px) for p in headlines}) == 1
            ):
                add("cover.list_only", page.n, "equal_headlines")
            for primitive in headlines:
                if primitive.item_id != editorial.lead or primitive.role != "title":
                    continue
                title = _text(primitive)
                transcript = bool(re.search(r"\btranscript\b", title, re.I))
                commerce = bool(re.search(r"\bdeals?\b", title, re.I)) and bool(
                    re.search(r"\b(?:best|sale|shop(?:ping)?|discounts?)\b", title, re.I)
                )
                if transcript or commerce:
                    add(
                        "lead.form",
                        page.n,
                        "form_marker",
                        item_id=primitive.item_id,
                        params={
                            "advisory": True,
                            "marker": "transcript" if transcript else "commerce",
                        },
                    )
        if page.role == "body":
            ids = {p.item_id for p in primitives if p.item_id}
            desks = [desk for desk in editorial.desks if ids.intersection(desk.item_ids)]
            if len(desks) > 1:
                add(
                    "gap.folio_section",
                    page.n,
                    "multiple_desks_on_page",
                    params={"advisory": True, "owner_task": "DK0449"},
                )
            for desk in desks:
                if desk.desk_id not in seen_desks:
                    seen_desks.add(desk.desk_id)
                    if not any(
                        p.role in ("label", "heading")
                        and _text(p).casefold() == desk.name.casefold()
                        for p in primitives
                    ):
                        add(
                            "furniture.desk_head",
                            page.n,
                            "missing_desk_head",
                            params={"desk_id": desk.desk_id},
                        )
            if len(desks) == 1:
                desk = desks[0]
                for primitive in primitives:
                    if primitive.role != "label":
                        continue
                    match = re.search(
                        r"\b(\d+)\s+(briefs|features)\s*·\s*(\d+)\s+min\b", _text(primitive), re.I
                    )
                    if match:
                        key = (desk.desk_id, match.group(2).lower())
                        current = (int(match.group(1)), int(match.group(3)), page.n)
                        previous = quantities.get(key)
                        if previous and previous[:2] != current[:2]:
                            add(
                                "numbers.disagree",
                                page.n,
                                "desk_aggregate_differs",
                                params={
                                    "desk_id": desk.desk_id,
                                    "first_page": previous[2],
                                    "first_count": previous[0],
                                    "first_minutes": previous[1],
                                    "count": current[0],
                                    "minutes": current[1],
                                },
                            )
                        quantities[key] = current
                folios = [_text(p) for p in primitives if p.role == "folio"]
                if len(folios) < 3:
                    add(
                        "furniture.folio_not_section",
                        page.n,
                        "missing_section_folio",
                        params={"desk_id": desk.desk_id},
                    )
                elif not any(text.casefold() == desk.name.casefold() for text in folios[2:]):
                    preset = bool(editorial.label) and any(
                        text.casefold() == editorial.label.casefold() for text in folios[2:]
                    )
                    add(
                        "furniture.folio_not_section",
                        page.n,
                        "preset_in_section_folio" if preset else "wrong_section_folio",
                        params={"desk_id": desk.desk_id},
                    )
            watch_ids = {
                item_id
                for desk in editorial.desks
                if desk.format == "watch_grid"
                for item_id in desk.item_ids
            }
            printed = {
                p.item_id
                for p in primitives
                if p.item_id in watch_ids
                and p.type in ("text", "rows")
                and p.role in ("title", "row", "heading")
            }
            pictured = {p.picture_item_id or p.item_id for p in primitives if p.type == "picture"}
            for item_id in sorted(printed - pictured):
                fact = facts.get(item_id)
                if (
                    fact
                    and fact.kind == "video"
                    and fact.picture
                    and fact.picture.kind == "video still"
                    and fact.picture.url
                    and of(fact.picture).affordance.refusal != "missing_file"
                ):
                    add("watch.no_stills", page.n, "video_row_without_still", item_id=item_id)
        for primitive in primitives:
            text = _text(primitive)
            if primitive.role in ("credit", "source", "label") and "." not in text:
                source_id = owner_labels.get(" ".join(text.casefold().split()))
                if source_id:
                    add(
                        "furniture.source_slug",
                        page.n,
                        "owner_label_printed",
                        item_id=primitive.item_id,
                        params={"source_id": source_id},
                    )
            for code, pattern in CHROME_PATTERNS.items():
                if code == "doubled_byline" and primitive.role != "credit":
                    continue
                if code == "backref" and primitive.kind == "code":
                    continue
                if pattern.search(text):
                    add("text.chrome", page.n, code, item_id=primitive.item_id)
            count_error = re.search(r"\b1\s+(features|briefs|stories|items|videos)\b", text, re.I)
            if count_error:
                add(
                    "furniture.count",
                    page.n,
                    "singular_plural",
                    item_id=primitive.item_id,
                    params={"noun": count_error.group(1).lower()},
                )
        # Contents labels alternate desk ordinals and destination page numbers. The
        # ordinal is the numeric label immediately before each desk heading.
        if page.role == "contents":
            ordinals: list[int] = []
            # Desk summaries occur directly after the desk heading. An explicitly
            # qualified full-source aggregate is not a claim about sitting time.
            for i, primitive in enumerate(primitives):
                if primitive.role != "heading":
                    continue
                for summary in primitives[i + 1 :]:
                    if summary.role == "heading":
                        break
                    text = _text(summary)
                    match = re.search(r"\b(\d+)\s+min\b", text, re.I)
                    if not match:
                        continue
                    qualified = re.search(r"\b(?:in full|if you read every story)\b", text, re.I)
                    figure = int(match.group(1))
                    desk = next(
                        (
                            desk
                            for desk in editorial.desks
                            if desk.name.casefold() == _text(primitive).casefold()
                        ),
                        None,
                    )
                    if desk is not None and not qualified:
                        aggregate = re.search(
                            r"\b(\d+)\s+(briefs|features)\s*·\s*(\d+)\s+min\b", text, re.I
                        )
                        if aggregate:
                            quantities[(desk.desk_id, aggregate.group(2).lower())] = (
                                int(aggregate.group(1)),
                                int(aggregate.group(3)),
                                page.n,
                            )
                        for j in range(i + 1, len(primitives) - 1):
                            label = primitives[j]
                            if (
                                label.role != "label"
                                or _text(label).casefold() != desk.name.casefold()
                            ):
                                continue
                            share_text = _text(primitives[j + 1])
                            share = re.search(
                                r"\b(\d+)\s+min\s+of\s+the\s+sitting\b", share_text, re.I
                            )
                            if share and int(share.group(1)) != figure:
                                add(
                                    "numbers.unit_ambiguous",
                                    page.n,
                                    "desk_minutes_unqualified",
                                    params={
                                        "desk_id": desk.desk_id,
                                        "figure": figure,
                                        "sitting_share": int(share.group(1)),
                                    },
                                )
                            break
                    if sitting is not None and figure > sitting and not qualified:
                        add(
                            "numbers.over_sitting",
                            page.n,
                            "unqualified_desk_minutes",
                            params={"figure": figure, "sitting": sitting, "role": "desk_aggregate"},
                        )
                    break
            for i, primitive in enumerate(primitives):
                if primitive.role != "heading" or i == 0:
                    continue
                previous = primitives[i - 1]
                value = _text(previous)
                if previous.role == "label" and value.isdecimal():
                    ordinals.append(int(value))
            if ordinals:
                if ordinals != list(range(next_ordinal, next_ordinal + len(ordinals))):
                    add(
                        "furniture.contents_numbering",
                        page.n,
                        "ordinal_gap",
                        params={"ordinals": ordinals},
                    )
                next_ordinal = ordinals[-1] + 1
        # A deck and its first body paragraph are distinct display primitives. A
        # continuation page does not independently repeat the deck.
        decks = [(i, _text(p)) for i, p in enumerate(primitives) if p.role == "deck"]
        for index, deck in decks:
            first = next((p for p in primitives[index + 1 :] if p.role == "body"), None)
            if first is not None and deck and deck.casefold() == _text(first).casefold():
                add("text.chrome", page.n, "deck_repeats_body", item_id=first.item_id)
    for feature in editorial.features:
        if feature.mode != "preview":
            continue
        fact = facts.get(feature.item_id)
        if fact is None:
            continue
        runs = [
            (page.n, primitive)
            for page in plan.pages
            for primitive in page.primitives
            if page.role == "body"
            and primitive.item_id == feature.item_id
            and primitive.role == "body"
            and primitive.lines
            and (
                primitive.block_index is not None or (primitive.group_id or "").startswith("body:")
            )
        ]
        if not runs:
            continue
        printed_words = sum(len(_text(primitive).split()) for _, primitive in runs)
        source_words = sum(
            len(block.text.split()) + sum(len(item.split()) for item in block.items)
            for block in fact.body
        )
        if source_words <= printed_words:
            continue
        page_n, last = runs[-1]
        if last.block_index is None:
            add(
                "gap.cut_boundary",
                page_n,
                "missing_block_index",
                item_id=feature.item_id,
                params={"advisory": True, "owner_task": "DK0449"},
            )
        if printed_words < 60:
            add(
                "cut.bad",
                page_n,
                "preview_under_sixty_words",
                item_id=feature.item_id,
                params={"words": printed_words},
            )
        if _text(last).rstrip().endswith(":"):
            add("cut.bad", page_n, "ends_after_colon", item_id=feature.item_id)
        if last.block_index is not None and last.block_index < len(fact.body):
            block = fact.body[last.block_index]
            source = " ".join([block.text, *block.items]).strip()
            ending = _text(last)
            if ending and source.count(ending) == 1:
                after = source.find(ending) + len(ending)
                if after < len(source) and ending[-1].isalnum() and source[after].isalnum():
                    add("cut.bad", page_n, "mid_word", item_id=feature.item_id)
                if last.kind in ("list", "code", "quote") and after < len(source):
                    add(
                        "cut.bad",
                        page_n,
                        "ends_inside_block",
                        item_id=feature.item_id,
                        params={"kind": last.kind},
                    )

    titles = list(title_tokens.items())
    for i, (left_id, (_, left)) in enumerate(titles):
        for right_id, (page_n, right) in titles[i + 1 :]:
            left_fact, right_fact = facts.get(left_id), facts.get(right_id)
            if not left_fact or not right_fact or left_fact.source_id == right_fact.source_id:
                continue
            if len(left & right) / len(left | right) >= 0.8:
                add(
                    "story.repeat",
                    page_n,
                    "title_overlap",
                    item_id=right_id,
                    params={"other_item_id": left_id, "advisory": True},
                )
    return findings


def main() -> None:
    """Compose selected private days through the review station and cache each frame."""
    import argparse
    import hashlib
    import json
    import sys
    from datetime import UTC, datetime
    from pathlib import Path

    from app.curated.flow import cuts_for
    from app.curated.probes import review
    from app.curated.styles import load_style

    parser = argparse.ArgumentParser(description=main.__doc__)
    default_out = (
        review.ROOT
        / "harness-local/agent-workflow/evidence/r11-judge"
        / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    )
    parser.add_argument("--out", type=Path, default=default_out)
    parser.add_argument("--day", help="Only this review edition ID")
    parser.add_argument("--look", choices=("paper", "daylight"))
    parser.add_argument(
        "--judge-only", action="store_true", help="Rejudge cached plans without composing"
    )
    parser.add_argument("--recompose", action="store_true", help="Replace selected cached plans")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "coverage.json").write_text(
        json.dumps({"in_progress": True, "composition_complete_and_matching_fingerprint": False}),
        encoding="utf-8",
    )
    cache = args.out / "plans"
    cache.mkdir(exist_ok=True)

    def composition_hash() -> str:
        source_root = review.ROOT / "backend/app/curated"
        digest = hashlib.sha256()
        for path in sorted(source_root.rglob("*")):
            if (
                path.is_file()
                and path.suffix in (".py", ".json")
                and ("dev" not in path.parts or path.name == "review.py")
            ):
                digest.update(str(path.relative_to(source_root)).encode())
                digest.update(path.read_bytes())
        for directory in (review.CORPUS, review.REFETCHED, review.MEASURED):
            if directory.is_dir():
                for path in sorted(directory.glob("*.json")):
                    digest.update(str(path).encode())
                    digest.update(path.read_bytes())
        return digest.hexdigest()

    source_hash = composition_hash()
    days = review.real_day_plans()
    selected = [(name, plan, pool) for name, plan, pool in days if not args.day or name == args.day]
    if args.day and not selected:
        parser.error("unknown corpus edition")
    for name, editorial, pool in [] if args.judge_only else selected:
        facts = {item.item_id: item for item in pool}
        for look in [args.look] if args.look else ["paper", "daylight"]:
            style = load_style()
            style = style.model_copy(
                update={
                    "options": [
                        option.model_copy(update={"default": look})
                        if option.option_id == "look"
                        else option
                        for option in style.options
                    ]
                }
            )
            cuts = cuts_for(style)
            for frame in style.frames:
                target = cache / f"{name}--{look}--{frame.frame_id}.json"
                if target.exists() and not args.recompose:
                    continue
                result = review._frame_bundle(style, editorial, facts, cuts, frame.frame_id)
                # The review bundle is private: it contains display-list item text.
                payload = {
                    "edition": name,
                    "look": look,
                    "frame": frame.frame_id,
                    "source_hash": source_hash if composition_hash() == source_hash else None,
                    "plan": result["plan"],
                    "refused": result["plan"] is None,
                    "editorial": editorial.model_dump(mode="json"),
                    "facts": {key: value.model_dump(mode="json") for key, value in facts.items()},
                }
                temporary = target.with_suffix(".tmp")
                temporary.write_text(json.dumps(payload), encoding="utf-8")
                temporary.replace(target)
                sys.stdout.write(f"cached {name} {look} {frame.frame_id}\n")
                sys.stdout.flush()
    all_findings: list[dict[str, Any]] = []
    source_hashes: set[str] = set()
    unknown_provenance = 0
    for path in sorted(cache.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("source_hash"):
            source_hashes.add(data["source_hash"])
        else:
            unknown_provenance += 1
        if data["refused"]:
            all_findings.append(
                {
                    "edition": data["edition"],
                    "look": data["look"],
                    "frame": data["frame"],
                    "page": None,
                    "check": "compose.refused",
                    "detail_code": "refused",
                    "params": {},
                }
            )
            continue
        page_plan = PagePlan.model_validate(data["plan"])
        editorial = EditorialPlan.model_validate(data["editorial"])
        facts = {key: ItemFacts.model_validate(value) for key, value in data["facts"].items()}
        all_findings.extend(
            {"edition": data["edition"], "look": data["look"], **finding}
            for finding in editors_read(page_plan, editorial, facts)
        )
    frames = [frame.frame_id for frame in load_style().frames]
    missing = [
        f"{name}--{look}--{frame}.json"
        for name, _, _ in days
        for look in ("paper", "daylight")
        for frame in frames
        if not (cache / f"{name}--{look}--{frame}.json").is_file()
    ]
    coverage = {
        "expected": len(days) * 2 * len(frames),
        "missing": missing,
        "refusals": sum(f["check"] == "compose.refused" for f in all_findings),
        "corpus_available": bool(days),
        "current_source_hash": composition_hash(),
        "source_hashes": sorted(source_hashes),
        "unknown_provenance": unknown_provenance,
    }
    coverage["composition_complete_and_matching_fingerprint"] = bool(days) and not (
        missing
        or coverage["refusals"]
        or unknown_provenance
        or source_hashes != {coverage["current_source_hash"]}
    )
    if not coverage["composition_complete_and_matching_fingerprint"]:
        all_findings.append(
            {
                "check": "gap.coverage",
                "page": None,
                "frame": "",
                "detail_code": "incomplete_run",
                "params": {
                    "advisory": True,
                    "missing": len(missing),
                    "refusals": coverage["refusals"],
                    "unknown_provenance": unknown_provenance,
                },
            }
        )
    (args.out / "findings.json").write_text(json.dumps(all_findings, indent=2), encoding="utf-8")
    (args.out / "rubric.md").write_text(RUBRIC, encoding="utf-8")
    (args.out / "coverage.json").write_text(json.dumps(coverage, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
