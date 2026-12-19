"""Measure the pictures a composed day prints, through the ingest path, into a blessed overlay.

Why this exists: a day the corpus holds states 588 picture addresses and measures none of them;
a paper prints ~11. Measuring the whole day is not affordable at 05:30 (`scripts/corpus_measure.py`
over the 1 December day spent 528 decodes and was killed at 1215 MB), and the art judge can only
speak about pages whose pictures state what they are. So this tool measures **the pictures the
plan prints** and nothing else.

What it does not do:

- It does not measure; `corpus_measure.measure_day` does, with the real `record_sizes` +
  `record_quality` budgets, one per source run, and the same per-item cap ingest uses.
- It does not name or write an overlay itself: `app.curated.probes.measured.write` is the owner of
  that name and that file (`probes/measured.py` rule 2), and the pinned day is never rewritten.
- It does not read a second time: a picture the day already states a measurement for is left
  alone by the ingest path, so a second run of the same morning costs no request.

The ceilings are the caller's, and a run that would pass one writes nothing and says so:

    uv run python scripts/measure_printed.py --day day-2026-12-01 \
        --plan <reel>/day-2026-12-01-a4.json \
        [--corpus <dir>] [--out <dir>] [--max-requests 120] [--max-bytes 40000000] \
        [--pictures-per-item 1] [--enlarge]

`--enlarge` is off by default: the upscaler cost the 1 December day 1.5 GB and a kill, and a
picture's subject mask does not need it.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "scripts"))

import corpus_measure  # noqa: E402  # pyrefly: ignore[missing-import] - the one tool

from app.curated.probes import measured  # noqa: E402
from app.services.picture_passes import DecodePasses, MatteBudget, SubjectBudget  # noqa: E402

#: What one morning may spend before the run states its ceiling instead of a result.
MAX_REQUESTS = 120
MAX_BYTES = 40_000_000
#: How many of each printed item's own pictures one run measures. A page's accent reads the
#: story's own photography (D161), so the lead picture alone is not enough: the first three
#: offer their colours, and the run's ceiling below bounds the cost.
PICTURES_PER_ITEM = 3

#: What a printed night may spend on cut-outs. The set is the plan's own (a cover, a few features,
#: a handful of leads), so a per-model count of 24 and four minutes bounds a run far above the
#: ~11 GB one photograph costs while still stopping a runaway.
MATTE_PER_ROW = 24
MATTE_SECONDS = 240.0


@dataclass(frozen=True)
class Measured:
    """What one run measured, and where it said so.

    `stale` states the overlay this build missed before it measured (a day another shape wrote),
    so a caller can say the first pass printed unmeasured instead of leaving it unsaid. It is
    `None` when the build read its own shape, or measured a day no other shape had touched.
    """

    day: str
    pictures: int
    requests: int
    seconds: float
    target: Path
    stale: dict[str, Any] | None = None
    cut_outs: int = 0
    matting_seconds: float = 0.0


def already_measured(path: Path, wanted: Iterable[str]) -> bool:
    """Whether an overlay already states a measurement for every picture this plan prints."""
    if not path.is_file():
        return False
    try:
        document = json.loads(path.read_text())
    except (OSError, ValueError):
        return False
    items = document.get("items")
    if not isinstance(items, list):
        return False
    stated = {
        str(item.get("item_id"))
        for item in items
        if isinstance(item, Mapping)
        if isinstance((item.get("payload") or {}).get("image"), Mapping)
        and ((item["payload"]["image"] or {}).get("picture_facts") or {}).get("measured")
    }
    return set(wanted) <= stated


def picture_key(url: str | None) -> tuple[str, str]:
    """A picture's address as its host and its file name: what survives a rendition.

    A plan prints the `large` cover a desk's band wants; the day captured the `medium` one. The
    directory names the rendition, so the file name is the picture and the host is its owner.
    """
    _scheme, _, rest = (url or "").partition("://")
    host, _, path = rest.partition("/")
    return host, path.partition("?")[0].rstrip("/").rsplit("/", 1)[-1]


def states_entry(name: str, key: str) -> bool:
    """Whether a picture's file name states the entry a plan prints.

    A show's cover is filed under the show's own id (`bx195516-...`), which is how a desk's
    band, naming the show and not the item that captured it, still finds the picture it draws.
    """
    stem = name.rsplit(".", 1)[0]
    return any(part and part in stem for part in key.split(":")[1:])


def pictured(day: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """Every picture in the day: its host, its file name, and the item that states it.

    One picture answers for several items (each episode of a show captured its cover), so the
    list is not collapsed: the item a page resolves is whichever in the pool holds it first,
    and a run that measured one of six would leave five of them silent.
    """
    found: list[tuple[str, str, str]] = []
    for item in day.get("items") or []:
        item_id = str(item.get("item_id") or "")
        payload = item.get("payload") or {}
        for key in ("image", "image_extra_large"):
            picture = payload.get(key)
            if not item_id or not isinstance(picture, Mapping):
                continue
            host, name = picture_key(picture.get("url"))
            if host and name:
                found.append((host, name, item_id))
    return found


def printed_items(plan: Mapping[str, Any], day: Mapping[str, Any] | None = None) -> tuple[str, ...]:
    """The items whose pictures the plan draws, in plan order: the set this run measures.

    A reading page names its item's id. A desk's band names the *entry* it prints
    (`anilist:195516`), which is no item's id: with the day in hand, the picture's host and the
    entry id its file name states find the items that hold it, so the band's art is measured
    like any other. This was silent on the 30 November Watching page: the run measured nothing
    there and the judge reported the art unmeasured (found 2 December).
    """
    pictures = pictured(day) if day is not None else []
    known = {str(item.get("item_id")) for item in (day or {}).get("items") or []}
    found: list[str] = []
    for page in plan.get("pages") or []:
        for primitive in page.get("primitives") or []:
            item = primitive.get("picture_item_id")
            if primitive.get("type") != "picture" or not item:
                continue
            key = str(item)
            host, name = picture_key(primitive.get("src"))
            # A page that names its item is measured exactly: only an entry id, which no item
            # answers to, is resolved through the day's addresses.
            holders = (
                []
                if key in known
                else [
                    item_id
                    for other_host, other_name, item_id in pictures
                    if other_host == host and (other_name == name or states_entry(other_name, key))
                ]
            )
            for one in holders or (key,):
                if one not in found:
                    found.append(one)
    return tuple(found)


#: The page a picture prints on, and what that earns it. A matte costs 11 GB on a photograph, so
#: the night's allowance is spent in this order: the cover, the feature pages, then the pages that
#: carry a lead story, then everything else (a `more` band, a colophon ground).
#: What a page's pictures earn, by the words the plan states for the page. The plan's `role` is
#: mostly `body`; the *section* is what says a page is the cover, the lead or a desk's feature.
PAGE_RANKS: dict[str, int] = {
    "cover": 0,
    "lead": 1,
    "opener": 1,
    "feature": 1,
    "exhibit": 1,
    "watch_grid": 1,
    "mixed": 1,
}


def page_rank(page: Mapping[str, Any]) -> int:
    """How much a page's pictures are worth a cut-out: cover, feature or lead, then the rest."""
    for word in (page.get("role"), page.get("section")):
        rank = PAGE_RANKS.get(str(word or ""))
        if rank is not None:
            return rank
    return 3


def printed_ranks(plan: Mapping[str, Any]) -> dict[str, int]:
    """Each printed item's best rank: a cover's plate outranks a `more` band's, and a page's own
    order breaks a tie (a cover comes first because its page is page one)."""
    ranked: dict[str, int] = {}
    order = 0
    for page in plan.get("pages") or []:
        rank = page_rank(page)
        for primitive in page.get("primitives") or []:
            item = primitive.get("picture_item_id")
            if primitive.get("type") != "picture" or not item:
                continue
            key = str(item)
            ranked[key] = min(ranked.get(key, rank), rank)
            order += 1
    return ranked


def only_items(
    day: Mapping[str, Any],
    wanted: Iterable[str],
    ranks: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """The day narrowed to the items a run measures; the document's own shape is kept.

    `ranks` orders those items by what the plan prints them as: the pass that costs memory runs
    top-down, so the cover's plate is measured before a `more` band's thumbnail.
    """
    keep = set(wanted)
    items = [item for item in day.get("items") or [] if str(item["item_id"]) in keep]
    if ranks:
        items.sort(key=lambda one: ranks.get(str(one["item_id"]), 3))
    return {**day, "items": items}


#: The numbers a decode states, and the older colour alias some captures carry. A picture that
#: states them is left alone by the ingest path (`picture_sizes.MEASURED_KEYS`), which is why a
#: re-measure under a new shape must clear them first.
STATED = (
    "sharpness",
    "contrast",
    "focus_x",
    "focus_y",
    "ink",
    "flat",
    "edge",
    "palette",
    "picture_facts",
    "colour",
)


def unstated(day: Mapping[str, Any]) -> dict[str, Any]:
    """The day's pictures with a stored measurement cleared, so the desk reads them again.

    A capture measured under an earlier shape states numbers this build cannot trust: the
    overlay's name carries the shape, but an inline measurement has no name. `--remeasure`
    drops them for the pictures a run measures; the day's addresses and claims are untouched.
    """
    items: list[Any] = []
    for item in day.get("items") or []:
        row = dict(item)
        payload = dict(row.get("payload") or {})
        for key in ("image", "image_extra_large"):
            if key in payload:
                payload[key] = _cleared(payload[key])
        if isinstance(payload.get("body"), list):
            payload["body"] = [
                _cleared(block)
                if isinstance(block, Mapping) and block.get("kind") == "image"
                else block
                for block in payload["body"]
            ]
        if isinstance(payload.get("next"), list):
            payload["next"] = [_cleared_entry(entry) for entry in payload["next"]]
        row["payload"] = payload
        items.append(row)
    return {**day, "items": items}


def _cleared_entry(entry: Any) -> Any:
    """A show's row with both of its pictures cleared; the row itself is copied."""
    if not isinstance(entry, Mapping):
        return entry
    row = dict(entry)
    for key in ("image", "banner"):
        if key in row:
            row[key] = _cleared(row[key])
    return row


def _cleared(picture: Any) -> Any:
    """A copy of one picture dict without a stored measurement; anything else is kept."""
    if isinstance(picture, Mapping):
        return {key: value for key, value in picture.items() if key not in STATED}
    return picture


def merged(
    whole: Mapping[str, Any],
    measured_items: Iterable[Mapping[str, Any]],
    overlay: Mapping[str, Any],
) -> dict[str, Any]:
    """The whole day with the measured payloads folded back in, and what the run spent."""
    by_id = {str(item["item_id"]): item for item in measured_items}
    items = [{**item, **by_id.get(str(item["item_id"]), {})} for item in whole.get("items") or []]
    return {**whole, "items": items, "overlay": dict(overlay)}


def measure_day(
    day: str,
    *,
    plan_path: Path,
    corpus_dir: Path | None = None,
    out_dir: Path | None = None,
    max_requests: int = MAX_REQUESTS,
    max_bytes: int = MAX_BYTES,
    pictures_per_item: int = PICTURES_PER_ITEM,
    enlarge: bool = False,
    replace: bool = False,
    remeasure: bool = False,
    matte_seconds: float = MATTE_SECONDS,
    matte_per_row: int = MATTE_PER_ROW,
) -> Measured:
    """Measure the printed pictures of one day and write its overlay; raise on a ceiling.

    Raises `FileNotFoundError` for a day or a plan that is not there and
    `corpus_measure.Budget` when the run would pass a ceiling (nothing is written then).
    """
    corpus = corpus_dir or corpus_measure.CORPUS
    out = out_dir or Path(corpus) / "measured"
    source = next((path for path in corpus_measure.days(Path(corpus)) if path.stem == day), None)
    if source is None:
        raise FileNotFoundError(f"no corpus day named {day!r} under {corpus}")
    whole = json.loads(source.read_text())
    plan = json.loads(plan_path.read_text())
    wanted = printed_items(plan, whole)
    ranks = printed_ranks(plan)
    if not wanted:
        raise ValueError(f"{day}: the plan prints no picture, so there is nothing to measure")
    existing = measured.overlay(Path(out), source.name)
    if existing is not None and already_measured(existing, wanted):
        return Measured(day, len(wanted), 0, 0.0, existing)
    stale = measured.stale(Path(out), source.name)
    narrowed = only_items(whole, wanted, ranks)
    if remeasure:
        narrowed = unstated(narrowed)
    # A printed night's allowance is its plan's set, not one source's leads: the rows' own caps are
    # ingest's, and the ranked order above decides who spends them (D237).
    printed_passes = DecodePasses(
        SubjectBudget(max_enlarged=2 if enlarge else 0),
        MatteBudget(max_seconds=matte_seconds, max_per_row=matte_per_row),
        owed_cutouts=True,
    )
    slim, stats = asyncio.run(
        corpus_measure.measure_day(
            narrowed,
            source_name=source.name,
            source_label=source.name,
            pictures_per_item=pictures_per_item,
            max_requests=max_requests,
            max_bytes=max_bytes,
            enlarge=enlarge,
            passes=printed_passes,
        )
    )
    document = merged(whole, slim["items"], {**slim["overlay"], "items": sorted(wanted)})
    # The morning owns its own day's measurement: a second pass under the same shape replaces the
    # file this job wrote. A lane measuring the same day under a new shape keeps its own name.
    target = measured.write(Path(out), source.name, document, replace=replace)
    return Measured(
        day,
        len(wanted),
        int(stats["requests"]),
        float(stats["seconds"]),
        target,
        stale,
        cut_outs=int(stats.get("cut_outs") or 0),
        matting_seconds=float(stats.get("matting_seconds") or 0.0),
    )


def main(argv: list[str] | None = None) -> int:
    """Parse, measure, print one line: what a caller needs to log."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--day", required=True, help="a corpus day stem, e.g. day-2026-12-01")
    parser.add_argument("--plan", type=Path, required=True, help="the composed A4 plan JSON")
    parser.add_argument(
        "--corpus", type=Path, default=None, help="the corpus root (it holds real/ and nightly/)"
    )
    parser.add_argument("--out", type=Path, default=None, help="where the overlay lands")
    parser.add_argument("--max-requests", type=int, default=MAX_REQUESTS)
    parser.add_argument("--max-bytes", type=int, default=MAX_BYTES)
    parser.add_argument("--pictures-per-item", type=int, default=PICTURES_PER_ITEM)
    parser.add_argument(
        "--replace",
        action="store_true",
        help="measure this day again under the same shape (the job that owns the morning)",
    )
    parser.add_argument(
        "--json", action="store_true", help="print one JSON object, for a caller that logs it"
    )
    parser.add_argument(
        "--enlarge",
        action="store_true",
        help="spend the upscaler on enlarged pictures (it cost a day run 1.5 GB)",
    )
    parser.add_argument(
        "--remeasure",
        action="store_true",
        help="clear a measurement the capture states under another shape and read the pixels again",
    )
    args = parser.parse_args(argv)
    try:
        done = measure_day(
            args.day,
            plan_path=args.plan,
            corpus_dir=args.corpus,
            out_dir=args.out,
            max_requests=args.max_requests,
            max_bytes=args.max_bytes,
            pictures_per_item=args.pictures_per_item,
            enlarge=args.enlarge,
            replace=args.replace,
            remeasure=args.remeasure,
        )
    except (OSError, ValueError, corpus_measure.Budget) as refusal:
        if args.json:
            print(json.dumps({"ok": False, "error": str(refusal)}))
        print(f"measured nothing: {refusal}", file=sys.stderr)
        return 1
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "pictures": done.pictures,
                    "requests": done.requests,
                    "seconds": round(done.seconds, 1),
                    "overlay": done.target.name,
                    "stale": done.stale,
                }
            )
        )
    print(
        f"{done.day}: {done.pictures} printed picture(s) measured in "
        f"{done.requests} request(s), {done.seconds:.1f}s -> {done.target.name}"
    )
    if done.stale:
        print(
            f"  stale overlay: {done.stale['params']['day']} was measured under "
            f"{done.stale['params']['overlay_digest']}, this build measures under "
            f"{done.stale['params']['code_digest']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
