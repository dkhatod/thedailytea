"""One row per picture: source block, planned page, emitted drawing, reader page.

Totals are not evidence. "73 planned, 73 drawn" is satisfied by an image drawn on
the wrong page, by two duplicates balancing two holes, and by a review camera that
attributes pages wrongly. This module builds an *identity* ledger instead: every
picture is a row, and each row names the page it was planned for, the drawing the
emitter asked for, and (when reader evidence is supplied) the page the reader
actually painted it on.

The vocabulary follows `docs/page-contract.md` §6:

- ``plate`` — the story's cover printed above part 1.
- ``figure`` — a spanning picture between the columns, named by the drawing plan.
- ``inline`` — a small picture inside a column, named by the drawing plan.
- ``suppressed`` — the cover of a story that prints a plate, on a later part. The
  picture is deliberately not reprinted; the text does not repeat the cover.
- ``unprinted`` — the composer reserved rows for it but no run names it and no
  plate draws it. Always a defect.

A ``plate`` identity's *model* flag answers a different question than its drawing:
for a continuation, the story's plate decision stays true so the reader suppresses
a second copy of the cover, while only part 1 draws the plate itself. This module
keeps the two apart: ``drawn`` is what the reader paints, ``model`` is what the
composer charged.

The reader evidence is a JSON document::

    {"pages": {"A1": ["https://…/a.jpg", …], "A2": [], …}}

Capture it from the real reader (headless is fine); `harness-local/tmp` or any
ignored directory, never Git.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from app.composition.page_bounds import figure_kind
from composition_workbench.model import Scenario

#: Where a picture may appear in a finished paper.
DRAWN = ("plate", "figure", "inline")
#: A cover that a later part deliberately does not reprint.
QUIET = "suppressed"
#: The edition recorded why this material did not print (`workbench.omissions`).
OMITTED = "omitted"
#: Reserved rows and no drawing, with no record of why. A defect, never a style.
UNPRINTED = "unprinted"


def _inner(url: str) -> str:
    """The picture's own URL, with a reader proxy unwrapped.

    The workbench serves a synthetic picture from `/workbench/art/<url>` and a
    remote one through an image CDN whose last path segment *is* the encoded
    source URL. Both spellings name the same picture, so the comparison has to see
    through the wrapper before it compares anything.
    """
    text = unquote(url)
    if "/art/" in text:
        tail = text.split("/art/", 1)[1]
        if "://" in tail:
            return tail
    parts = urlsplit(text)
    segments = [segment for segment in parts.path.split("/") if segment]
    if segments and "://" in unquote(segments[-1]):
        return unquote(segments[-1])
    query = parse_qs(parts.query)
    for value in query.get("url", []) + query.get("u", []):
        if "://" in value:
            return value
    return text


def _identity(url: str) -> str:
    """What picture this is: host, path **and query**.

    The query is part of the identity. `?"url=a"` and `?"url=b"` are two
    pictures with one path, and a comparison that keys on the file name alone can
    swap them between pages and still look green.
    """
    text = _inner(url)
    parts = urlsplit(text)
    host = parts.netloc or ""
    path = parts.path or ("" if "://" in text else text)
    identity = f"{host}{path}" if host or path.startswith("/") else path
    return f"{identity}?{parts.query}" if parts.query else identity


def _page_order(page: str) -> tuple[int, str, int]:
    """Reading order of a page reference: `A9` before `A10`, `Z2` before `AA1`.

    `str.lstrip("ABC")` beside the point: a paper with 95 pages reaches `D79`, and
    the ledger crashed on it while sorting a story's parts.
    """
    letters = page.rstrip("0123456789")
    digits = page[len(letters) :]
    return (len(letters), letters, int(digits or 0))


def _key(url: str) -> str:
    """The file name a URL ends with: the last resort for a proxy we cannot see
    through, and never the first choice."""
    text = _inner(url)
    parts = urlsplit(text)
    segments = [segment for segment in (parts.path or text).split("/") if segment]
    return unquote(segments[-1]) if segments else text


def _place(url: str) -> str:
    """Where a picture lives, without the file name: host, directory and query."""
    text = _inner(url)
    parts = urlsplit(text)
    directory = "/".join(segment for segment in parts.path.split("/")[:-1] if segment)
    tail = f"{parts.netloc}/{directory}" if parts.netloc else directory
    return f"{tail}?{parts.query}" if parts.query else tail


@dataclass(frozen=True)
class Picture:
    """One picture in one story, tracked from source to reader."""

    item_id: str
    block: int
    """Index in the item's body; -1 for a cover that is not a body block."""
    url: str
    occurrence: int
    """1-based: which copy of this same URL inside this item."""
    drawn: str
    page: str | None
    model: bool = False
    """Whether the composer charged this story's plate for the placement."""
    rows: int = 0
    asset: str = "photograph"
    """`photograph`, `divider` (a rule, not a picture) or `missing` (no URL)."""
    note: str = ""

    @property
    def identity(self) -> str:
        return f"{self.item_id}#{self.block}"

    def as_dict(self) -> dict[str, Any]:
        return {
            "identity": self.identity,
            "item": self.item_id,
            "block": self.block,
            "occurrence": self.occurrence,
            "drawn": self.drawn,
            "page": self.page,
            "model": self.model,
            "rows": self.rows,
            "asset": self.asset,
            "note": self.note,
        }


def _image_blocks(scenario: Scenario, item_id: str) -> list[int]:
    item = scenario.item(item_id)
    return [
        index
        for index, block in enumerate(item.body)
        if str(block.get("kind")) == "image"
    ]


def _cover_block(scenario: Scenario, item_id: str) -> int:
    """The body block that carries the cover, or -1 when the cover is only metadata."""
    item = scenario.item(item_id)
    if not item.image:
        return -1
    for index in _image_blocks(scenario, item_id):
        if str(item.body[index].get("url")) == item.image:
            return index
    return -1


def omissions(document: dict[str, Any]) -> dict[str, list[tuple[int, int] | None]]:
    """What the edition says it did not print, by item.

    A cut is not a lie: the production solver records `cut_moved_for_space` with
    the reason and, for a partial cut, the block range. A picture inside that
    record is explained and belongs in its own class; one outside it is still a
    defect. Reading the record is what separates "the paper dropped a story it
    said it dropped" from "the paper lost a picture".
    """
    records: list[dict[str, Any]] = []
    workbench = document.get("workbench") or {}
    if isinstance(workbench, dict):
        records += [r for r in (workbench.get("omissions") or []) if isinstance(r, dict)]
    records += [r for r in (document.get("cuts") or []) if isinstance(r, dict)]
    by_item: dict[str, list[tuple[int, int] | None]] = defaultdict(list)
    for record in records:
        item_id = str(record.get("item_id") or "")
        if not item_id:
            continue
        start, end = record.get("block_start"), record.get("block_end")
        if start is None or end is None:
            by_item[item_id].append(None)
        else:
            by_item[item_id].append((int(start), int(end)))
    return by_item


def _omission_for(
    explained: dict[str, list[tuple[int, int] | None]], item_id: str, block: int
) -> bool:
    for record in explained.get(item_id, []):
        if record is None or record[0] <= block <= record[1]:
            return True
    return False


def ledger(scenario: Scenario, document: dict[str, Any]) -> list[Picture]:
    """Classify every picture in the edition: drawn, quiet, or lost.

    Reads the emitted document, which is the plan the reader follows: the
    workbench asserts per placement that emitted rows equal planned rows, so a
    document row is the plan's row.
    """
    entries: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in document.get("items") or []:
        entries[entry["item_id"]].append(entry)
    for item_entries in entries.values():
        item_entries.sort(key=lambda entry: _page_order(str(entry["page"])))

    explained = omissions(document)
    pictures: list[Picture] = []
    for item_id in scenario.all_item_ids():
        blocks = _image_blocks(scenario, item_id)
        if not blocks:
            continue
        item = scenario.item(item_id)
        seen: Counter[str] = Counter()
        occurrence: dict[int, int] = {}
        for index in blocks:
            seen[str(item.body[index].get("url"))] += 1
            occurrence[index] = seen[str(item.body[index].get("url"))]
        cover = _cover_block(scenario, item_id)
        drawn: dict[int, tuple[str, str | None, int, bool]] = {}
        quiet: list[str] = []
        #: Pages where this story's cover actually printed as a plate. A story
        #: that never printed one cannot have suppressed a reprint of it.
        printed: list[str] = []
        for entry in entries.get(item_id, []):
            page = str(entry["page"])
            display = entry.get("display") or {}
            plate = bool(display.get("plate"))
            model = bool(display.get("plate_model"))
            # The reader draws the plate on part 1. Fall back to the block index
            # for an older document that carries no part number.
            first_part = int(entry.get("part") or 1) == 1 and int(
                entry.get("block_start") or 0
            ) == min(int(e.get("block_start") or 0) for e in entries.get(item_id, [entry]))
            if plate and first_part and cover >= 0:
                # The plate is the cover, drawn once, above part 1.
                drawn[cover] = ("plate", page, int(entry.get("row_span") or 0), model)
                printed.append(page)
            for run in display.get("runs") or []:
                kind = str(run.get("kind"))
                if kind not in ("figure", "inline"):
                    continue
                index = int(run.get("block", -1))
                drawn[index] = (kind, page, int(run.get("rows") or 0), model)
            if plate and not first_part and cover >= 0:
                quiet.append(page)
        for index in blocks:
            block = item.body[index]
            url = str(block.get("url") or "")
            if not url:
                asset = "missing"
            elif figure_kind(dict(block)) == "rule":
                asset = "divider"
            else:
                asset = "photograph"
            if index in drawn:
                kind, page, rows, model = drawn[index]
                note = ""
                if kind == "plate" and quiet:
                    note = (
                        f"printed once, on {page}; parts {', '.join(quiet)} do not "
                        "reprint it"
                    )
                if kind == "plate" and occurrence[index] > 1:
                    note = (
                        "the item repeats this cover URL; the plate prints the "
                        "first copy"
                    )
                pictures.append(
                    Picture(
                        item_id=item_id,
                        block=index,
                        url=url,
                        occurrence=occurrence[index],
                        drawn=kind,
                        page=page,
                        model=model,
                        rows=rows,
                        asset=asset,
                        note=note,
                    )
                )
                continue
            cover_url = str(item.body[cover].get("url")) if cover >= 0 else ""
            if printed and cover_url and url == cover_url and index != cover:
                # The story prints this picture as its plate; a second copy of the
                # same file inside the body is deliberately not reprinted.
                pictures.append(
                    Picture(
                        item_id=item_id,
                        block=index,
                        url=url,
                        occurrence=occurrence[index],
                        drawn=QUIET,
                        page=None,
                        asset=asset,
                        note=(
                            f"the plate on {printed[0]} already prints this picture; "
                            "the later copy is not reprinted"
                        ),
                    )
                )
                continue
            if cover == index and quiet and not printed:
                pictures.append(
                    Picture(
                        item_id=item_id,
                        block=index,
                        url=url,
                        occurrence=occurrence[index],
                        drawn=UNPRINTED,
                        page=None,
                        asset=asset,
                        note=(
                            f"parts {', '.join(quiet)} say the cover prints as a "
                            "plate, and no part drew it"
                        ),
                    )
                )
                continue
            if _omission_for(explained, item_id, index):
                pictures.append(
                    Picture(
                        item_id=item_id,
                        block=index,
                        url=url,
                        occurrence=occurrence[index],
                        drawn=OMITTED,
                        page=None,
                        asset=asset,
                        note="the edition records why this material did not print",
                    )
                )
                continue
            pictures.append(
                Picture(
                    item_id=item_id,
                    block=index,
                    url=url,
                    occurrence=occurrence[index],
                    drawn=UNPRINTED,
                    page=None,
                    asset=asset,
                    note="no plate and no run names this block",
                )
            )
    return pictures


@dataclass
class Comparison:
    """What the reader drew, against what the plan asked for."""

    matched: int = 0
    moved: list[dict[str, Any]] = field(default_factory=list)
    missing: list[dict[str, Any]] = field(default_factory=list)
    extra: list[dict[str, Any]] = field(default_factory=list)
    pages: int = 0
    broken: list[dict[str, Any]] = field(default_factory=list)
    """Pictures the reader fetched and painted empty: a missing asset."""
    unexplained: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not (
            self.moved or self.missing or self.extra or self.broken or self.unexplained
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "pages": self.pages,
            "matched": self.matched,
            "moved": self.moved,
            "missing": self.missing,
            "extra": self.extra,
            "broken": self.broken,
            "unexplained": self.unexplained,
            "ok": self.ok,
        }


def compare(
    pictures: list[Picture],
    reader: dict[str, Any],
    *,
    ignore_pages: set[str] | None = None,
) -> Comparison:
    """Match planned pictures to reader elements by identity and page.

    Two rules, in order:

    1. **Identity.** Host, path and query must match. A picture addressed by query
       (`?url=a`, `?url=b`, one path) cannot be confused with its sibling, and a
       swap between pages is reported, not counted.
    2. **File name, only when it cannot be a guess.** A reader proxy we cannot
       unwrap leaves the file name as the only evidence. That fallback is allowed
       only while the name is unique on *both* sides; a name that appears twice is
       reported as `ambiguous` and matches nothing. An instrument that invents a
       match turns a real defect into a green line.
    """
    ignore = ignore_pages or set()
    reader_pages = {
        str(page): list(urls) for page, urls in (reader.get("pages") or {}).items()
    }
    result = Comparison(pages=len(reader_pages))
    available: dict[str, Counter[str]] = {
        page: Counter(_identity(url) for url in urls)
        for page, urls in reader_pages.items()
    }
    # Name-only fallback. It is safe only while one file name means one picture on
    # *both* sides. Two identities under one name — `?url=a` beside `?url=b`, or the
    # same shot at two hosts — is a collision: the fallback is refused and the pair
    # is reported, because a guessed match is a false green.
    planned_ids: dict[str, set[str]] = defaultdict(set)
    planned_count: Counter[str] = Counter()
    for picture in pictures:
        if picture.drawn not in DRAWN:
            continue
        name = _key(picture.url)
        planned_ids[name].add(_identity(picture.url))
        planned_count[name] += 1
    reader_ids: dict[str, set[str]] = defaultdict(set)
    reader_count: Counter[str] = Counter()
    for urls in reader_pages.values():
        for url in urls:
            name = _key(url)
            reader_ids[name].add(_identity(url))
            reader_count[name] += 1
    ambiguous_names = {
        name
        for name in set(planned_ids) | set(reader_ids)
        if len(planned_ids[name]) > 1 or len(reader_ids[name]) > 1
    }
    by_name: dict[str, list[str]] = defaultdict(list)
    for page, urls in reader_pages.items():
        for url in urls:
            by_name[_key(url)].append(page)
    for picture in pictures:
        wanted = _identity(picture.url)
        if picture.drawn not in DRAWN:
            continue
        page = picture.page or ""
        if available.get(page, Counter())[wanted]:
            available[page][wanted] -= 1
            result.matched += 1
            continue
        fallback = _key(picture.url)
        fallback_ok = (
            fallback not in ambiguous_names
            and planned_count[fallback] == 1
            and reader_count[fallback] == 1
        )
        if fallback_ok:
            elsewhere = [by_name[fallback][0]]
        else:
            elsewhere = [
                other
                for other, counts in available.items()
                if counts[wanted] and other not in ignore
            ]
        if elsewhere:
            available[elsewhere[0]][wanted] = max(
                0, available[elsewhere[0]][wanted] - 1
            )
            result.moved.append(
                {
                    "identity": picture.identity,
                    "drawn": picture.drawn,
                    "planned_page": page,
                    "reader_page": elsewhere[0],
                }
            )
        else:
            result.missing.append(
                {"identity": picture.identity, "drawn": picture.drawn, "planned_page": page}
            )
    if ambiguous_names:
        result.unexplained.update(
            {f"ambiguous:{name}": 0 for name in sorted(ambiguous_names)}
        )
    broken = {_identity(str(url)) for url in (reader.get("broken") or [])}
    if broken:
        result.broken = [
            {"identity": picture.identity, "page": picture.page}
            for picture in pictures
            if picture.drawn in DRAWN and _identity(picture.url) in broken
        ]
    for page, counts in available.items():
        leftover = {url: count for url, count in counts.items() if count > 0}
        if leftover and page not in ignore:
            result.extra.append({"page": page, "count": sum(leftover.values())})
    return result


def repeated_plates(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Stories whose cover more than one page would draw.

    The reader draws a plate when the entry says the story has one and the entry
    is part 1. A document that numbers every part 1 therefore reprints the cover
    on each continuation page: the totals still add up, and the paper shows the
    same photograph four times. This reads the drawing rule, not a comment about
    it, so the check cannot drift from the reader.
    """
    by_item: dict[str, list[str]] = defaultdict(list)
    for entry in document.get("items") or []:
        display = entry.get("display") or {}
        if display.get("plate") is False:
            continue
        if int(entry.get("part") or 1) != 1:
            continue
        by_item[str(entry["item_id"])].append(str(entry["page"]))
    return [
        {"item": item_id, "pages": pages}
        for item_id, pages in sorted(by_item.items())
        if len(pages) > 1
    ]


def review(
    scenario: Scenario,
    document: dict[str, Any],
    reader: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The whole answer: how many pictures each way, and every disagreement."""
    pictures = ledger(scenario, document)
    counts = Counter(picture.drawn for picture in pictures)
    explained = omissions(document)
    contradictions = [
        picture.as_dict()
        for picture in pictures
        if picture.drawn in DRAWN and _omission_for(explained, picture.item_id, picture.block)
    ]
    repeated = repeated_plates(document)
    report: dict[str, Any] = {
        "pictures": len(pictures),
        "by_kind": dict(sorted(counts.items())),
        "repeated_plates": repeated,
        "unprinted": [
            picture.as_dict() for picture in pictures if picture.drawn == UNPRINTED
        ],
        "contradictions": contradictions,
        "explained": sum(1 for picture in pictures if picture.drawn == OMITTED),
    }
    if reader is not None:
        comparison = compare(pictures, reader)
        report["reader"] = comparison.as_dict()
        report["ok"] = (
            comparison.ok
            and not report["unprinted"]
            and not contradictions
            and not repeated
        )
    else:
        report["ok"] = not report["unprinted"] and not contradictions and not repeated
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True, help="frozen scenario file")
    parser.add_argument("--edition", required=True, help="emitted edition document")
    parser.add_argument("--reader", default=None, help="reader page evidence (JSON)")
    parser.add_argument("--ignore-page", action="append", default=[], help="page to skip")
    args = parser.parse_args(argv)
    from composition_workbench.model import load_scenario

    scenario = load_scenario(Path(args.scenario))
    document = json.loads(Path(args.edition).read_text())
    reader = json.loads(Path(args.reader).read_text()) if args.reader else None
    report = review(scenario, document, reader)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
