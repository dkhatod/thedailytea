"""Build stress scenario days from real items; every bundle lists its source ids.

Scenarios test robustness, not editorial taste. They never change an item's text or
numbers: they select real items or, for the 12-episode release, use the saved AniList
study fields for Fool Night (media 213457, episodes 1-12, 26 November 08:00).
"""

from __future__ import annotations

import argparse
import json
import re
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from grab_watching import PINNED_DAYS, inventory_row, update_inventory

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
NAMESPACE = uuid.UUID("d5f24d01-4b95-5f5e-9b4f-4d8b26a11b9f")
CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]")


def _grab_bundles(corpus: Path) -> dict[str, dict[str, Any]]:
    bundles = {}
    for day in PINNED_DAYS:
        path = corpus / f"{day}-watching-grab.json"
        if not path.is_file():
            raise FileNotFoundError(f"no pinned grab for {day}: {path}")
        bundles[day] = json.loads(path.read_text())
    return bundles


def _items(bundles: dict[str, dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    return [
        (day, item)
        for day, document in bundles.items()
        for item in document["items"]
        if "grab_source_id" in item
    ]


def _scenario(
    name: str,
    day: str,
    items: list[dict[str, Any]],
    source_ids: list[str],
    note: str,
    base: dict[str, Any],
) -> dict[str, Any]:
    unique: dict[str, dict[str, Any]] = {}
    for item in items:
        unique.setdefault(str(item["item_id"]), item)
    items = list(unique.values())
    return {
        "schema": base["schema"],
        "name": f"scenario:{name} {day}",
        "blurb": note,
        "window": base["window"],
        "profile_id": base["profile_id"],
        "date": day,
        "counts": {
            "items": len(items),
            "by_plugin": dict(Counter(str(item.get("plugin")) for item in items)),
        },
        "scenario": {
            "name": name,
            "item_ids": [item["item_id"] for item in items],
            "source_ids": source_ids,
        },
        "items": items,
    }


def _study_path(corpus: Path) -> Path:
    main = corpus.resolve().parent.parent.parent
    return (
        main
        / "harness-local"
        / "agent-workflow"
        / "evidence"
        / "anilist-art"
        / "round5-source.json"
    )


def _binge_items(corpus: Path) -> list[dict[str, Any]]:
    """Twelve real Fool Night episode rows from the saved AniList study fields."""
    study = json.loads(_study_path(corpus).read_text())
    show = next(show for show in study["shows"] if str(show["media_id"]) == "213457")
    aired = datetime.fromisoformat(f"2026-11-26T{show['time']}:00-05:00").astimezone()
    items = []
    for number in range(1, 13):
        episode = str(number)
        item_id = str(uuid.uuid5(NAMESPACE, f"binge-12:213457:{episode}"))
        payload = {
            "title": f"{show['title']}: Episode {episode}",
            "url": f"https://anilist.co/anime/213457?episode={episode}",
            "summary": f"Episode {episode} of {show['title']} aired {show['date']} {show['time']}.",
            "published_at": aired.isoformat(),
            "shape": "programme",
            "source_name": "AniList",
            "media_id": 213457,
            "episode": number,
            "aired_at": aired.isoformat(),
            "image": {"url": show["art_url"], "alt": show["title"]},
            "cover_color": show["colour"],
            "studios": [{"name": show["studio"], "isAnimationStudio": True}],
            "titles": {
                "english": show.get("title_english"),
                "romaji": show.get("title_romaji"),
                "native": show.get("title_native"),
            },
        }
        items.append(
            {
                "item_id": item_id,
                "version_id": str(uuid.uuid5(NAMESPACE, item_id + episode)),
                "plugin": "anilist",
                "source": "AniList Fool Night study",
                "kind": "article",
                "title": payload["title"],
                "url": payload["url"],
                "published_at": aired.isoformat(),
                "facts": {
                    "creator": show["studio"],
                    "duration_s": None,
                    "picture_url": show["art_url"],
                    "picture_px": show["art_px"],
                    "has_body": False,
                    "picture_blocks": 0,
                },
                "payload": payload,
            }
        )
    return items


def _project_episode(
    template: dict[str, Any], show: dict[str, Any], *, episode: int, aired: datetime
) -> dict[str, Any]:
    """One episode row for a captured show: the stated next airing, minus one.

    A trending card states no episode, so the desk prints it as a ranking row and the watch
    form route can never match it. The capture states each show's next airing, so the aired
    episode is that minus one, at its own airing instant: a derived fact, not an invention.
    The banner, cover and colour stay the capture's own.
    """
    cover = show.get("coverImage") or {}
    stated = show.get("title") or {}
    title = stated.get("romaji") or stated.get("english") or ""
    titles = {
        key: stated[key]
        for key in ("english", "romaji", "native")
        if isinstance(stated.get(key), str) and stated[key].strip()
    }
    studio = next(
        (
            one["name"]
            for one in ((show.get("studios") or {}).get("nodes") or [])
            if one.get("isAnimationStudio")
        ),
        None,
    )
    item = json.loads(json.dumps(template))
    item["item_id"] = str(uuid.uuid4())
    item["version_id"] = str(uuid.uuid4())
    item["title"] = f"{title}: Episode {episode}"
    item["url"] = f"https://anilist.co/anime/{show['id']}?episode={episode}"
    item["published_at"] = aired.isoformat()
    payload: dict[str, Any] = {
        "url": item["url"],
        "color": cover.get("color"),
        "image": {"alt": f"Cover of {title}", "url": cover.get("medium")},
        "image_extra_large": {"alt": f"Cover of {title}", "url": cover.get("extraLarge")},
        "banner_image": {"alt": f"Banner of {title}", "url": show.get("bannerImage")}
        if show.get("bannerImage")
        else None,
        "shape": "programme",
        "title": item["title"],
        "studio": studio,
        "airs_at": aired.isoformat(),
        "aired_at": aired.isoformat(),
        "episode": episode,
        "media_id": show["id"],
        "source_name": "AniList",
        "published_at": aired.isoformat(),
        "titles": titles,
    }
    item["payload"] = {key: value for key, value in payload.items() if value is not None}
    return item


def _marquee_items(corpus: Path, count: int) -> list[dict[str, Any]]:
    """`count` real shows from the 2026-11-28 watching capture, as episode rows.

    The capture states every show's next airing; the aired episode is that minus one, at its
    own instant. The template row is a grabbed AniList item, so the stored version keeps the
    shape the station's own lifter reads.
    """
    capture = json.loads((corpus / "anilist" / "2026-11-28-watching.json").read_text())
    media = ((capture.get("raw_response") or {}).get("data") or {}).get("Page", {}).get(
        "media"
    ) or []
    bundles = _grab_bundles(corpus)
    template = next(
        item
        for bundle in bundles.values()
        for item in bundle["items"]
        if item.get("plugin") == "anilist"
    )
    items: list[dict[str, Any]] = []
    for show in media:
        next_airing = show.get("nextAiringEpisode") or {}
        if not next_airing.get("episode") or not show.get("id"):
            continue
        aired = datetime.fromtimestamp(int(next_airing["airingAt"]), UTC) - timedelta(days=7)
        items.append(
            _project_episode(template, show, episode=int(next_airing["episode"]) - 1, aired=aired)
        )
        if len(items) == count:
            break
    return items


def _title_120(item: dict[str, Any]) -> dict[str, Any]:
    """A 120-character title made only from this real item's stated strings."""
    payload = item["payload"]
    stated = [
        str(item.get("title") or ""),
        str(payload.get("summary") or ""),
        str((item.get("facts") or {}).get("creator") or ""),
    ]
    joined = " ".join(part for part in stated if part.strip())
    if len(joined) < 120:
        raise RuntimeError("real strings do not reach 120 characters")
    title = joined[:120]
    return {**item, "title": title, "payload": {**payload, "title": title}}


def build(corpus: Path, out: Path, inventory: Path) -> list[str]:
    bundles = _grab_bundles(corpus)
    if not bundles:
        raise RuntimeError("run the AniList grab first")
    rows = list(out.glob("scenario-*.json"))
    if rows:
        raise FileExistsError(f"refusing to overwrite: {', '.join(sorted(p.name for p in rows))}")
    pool = _items(bundles)
    base = bundles["live-2026-11-28"]
    anilist = [(day, item) for day, item in pool if item.get("plugin") == "anilist"]

    no_art = [item for _, item in pool if not (item.get("facts") or {}).get("picture_url")][:24]
    one_story = [item for _, item in pool if (item.get("facts") or {}).get("has_body")][:1]
    wall: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _, item in anilist:
        key = str((item.get("payload") or {}).get("shape")) + str(item.get("title"))
        if key in seen:
            continue
        seen.add(key)
        wall.append(item)
        if len(wall) == 13:
            break
    anime_only = [item for day, item in anilist if day == "live-2026-11-28"][:33]
    long_item = max(pool, key=lambda pair: len(str(pair[1].get("title") or "")))[1]
    cjk = [
        item
        for _, item in anilist
        if CJK.search(json.dumps((item.get("payload") or {}).get("titles"), ensure_ascii=False))
    ][:12]
    huge = [dict(item) for item in bundles["live-2026-11-28"]["items"]][:500]
    binge = _binge_items(corpus)

    specs = [
        ("no-art", "2026-11-28", no_art, "Real items with no stated picture."),
        ("one-story", "2026-11-16", one_story, "One real story, nothing else."),
        ("watch-wall-13", "2026-11-28", wall, "Thirteen distinct real AniList rows."),
        ("anime-only", "2026-11-28", anime_only, "Only grabbed AniList items."),
        (
            "title-120",
            "2026-11-28",
            [_title_120(long_item)],
            "A 120-character title from real strings.",
        ),
        (
            "cjk-titles",
            "2026-11-28",
            cjk,
            "Real items whose stated native titles use CJK characters.",
        ),
        ("capped-huge", "2026-11-28", huge, "A capped, dense real day."),
        ("binge-12", "2026-11-26", binge, "Fool Night Ep 1-12 aired together on 26 November."),
        (
            "watch-marquee-3",
            "2026-11-28",
            _marquee_items(corpus, 3),
            "A marquee of three captured shows; each episode is its stated next airing minus one.",
        ),
        (
            "watch-marquee-5",
            "2026-11-28",
            _marquee_items(corpus, 5),
            "A marquee of five captured shows; each episode is its stated next airing minus one.",
        ),
    ]
    written = []
    inventory_rows = []
    for name, day, items, note in specs:
        if not items:
            raise RuntimeError(f"scenario {name} has no real source items")
        source_ids = [item["item_id"] for item in items]
        document = _scenario(name, day, items, source_ids, note, base)
        path = out / f"scenario-{name}.json"
        path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
        written.append(path.name)
        inventory_rows.append(inventory_row(path, document))
    update_inventory(inventory, inventory_rows)
    return written


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", default=str(REPO / "harness-local" / "corpus" / "grab"))
    parser.add_argument(
        "--out",
        default=str(REPO / "harness-local" / "corpus" / "scenarios"),
        help="generated scenarios never go in corpus/real",
    )
    parser.add_argument(
        "--inventory", default=str(REPO / "harness-local" / "corpus" / "INVENTORY.md")
    )
    args = parser.parse_args(argv)
    corpus = Path(args.corpus).resolve()
    out = Path(args.out or args.corpus).resolve()
    written = build(corpus, out, Path(args.inventory))
    print(f"wrote {len(written)} scenario days: {', '.join(written)}")


if __name__ == "__main__":
    main()
