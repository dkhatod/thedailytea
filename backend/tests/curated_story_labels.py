"""The private story-pair labels and the corpus days they judge, ids only."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.facts import BodyBlock, Creator, ItemFacts, When
from app.curated.facts.adapters import anilist
from tests.curated_picture_fixtures import stated_picture

DAY = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)

ROOT = Path(__file__).resolve().parents[2]
REAL = ROOT / "harness-local" / "corpus" / "real"
LABELS = ROOT / "harness-local" / "corpus" / "labels"
GOLD = LABELS / "story_pairs.gold.jsonl"
PROPOSALS = LABELS / "story_proposals.labels.jsonl"
UNLABELLED_CAPTURES = frozenset(
    {
        "room-wire-2026-12-02",
        "room-wire-mid-2026-12-02",
        "room-wire-one-2026-12-02",
        "room-wire-quiet-2026-12-02",
    }
)


@dataclass(frozen=True)
class LabelledDay:
    name: str
    pool: list[ItemFacts]
    now: datetime


def _published(row: dict) -> datetime | None:
    payload = row.get("payload") or {}
    raw = row.get("published_at") or payload.get("published_at")
    if not isinstance(raw, str) or not raw:
        return None
    when = datetime.fromisoformat(raw)
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def _first_paragraph(row: dict) -> str:
    payload = row.get("payload") or {}
    for block in payload.get("body") or []:
        if not isinstance(block, dict) or block.get("kind") != "paragraph":
            continue
        text = str(block.get("text") or "")
        if len(text.strip()) >= 40:
            return text
    return ""


def facts_of_row(row: dict) -> ItemFacts:
    """The stored row's facts the rule reads, including the identity its adapter derives.

    The corpus row states the kind and the address. The product's AniList adapter derives a
    catalogue id from them with `anilist._episode`; carrying it here restores an input the
    rig dropped, it does not relax the grouping rule.
    """
    payload = row.get("payload") or {}
    digest = row.get("facts") or {}
    source = str(row.get("source") or "unknown")
    title = str(row.get("title") or "")
    summary = str(payload.get("summary") or "")
    url = str(row.get("url") or payload.get("url") or "")
    kind = str(row.get("kind") or "article")
    series = series_id = None
    episode = of = None
    if row.get("plugin") == anilist.PLUGIN:
        series_id, series, episode, of, _ = anilist._episode(url, title, summary, payload)
        if episode is not None:
            kind = "episode"
    when = _published(row)
    paragraph = _first_paragraph(row)
    address = digest.get("picture_url")
    return ItemFacts(
        schema_version=SCHEMA_VERSION,
        item_id=str(row["item_id"]),
        version_id=str(row.get("version_id") or f"{row['item_id']}@1"),
        source_id=source,
        kind=kind,  # type: ignore[arg-type]
        title=title,
        creator=Creator(creator_id=source, name=source),
        language="unspecified",
        deck=summary or None,
        when=When(at=when, kind="published") if when else None,
        series=series,
        series_id=series_id,
        episode=episode,
        of=of,
        text_extent="excerpt" if paragraph else "none",
        body=[BodyBlock(kind="paragraph", text=paragraph, words=len(paragraph.split()))]
        if paragraph
        else [],
        picture=stated_picture(url=address) if isinstance(address, str) and address else None,
    )


def labelled_days() -> list[LabelledDay]:
    days: list[LabelledDay] = []
    for path in sorted(REAL.glob("*.json")):
        rows = json.loads(path.read_text()).get("items") or []
        pool = [facts_of_row(row) for row in rows]
        times = [f.when.at for f in pool if f.when is not None]
        days.append(LabelledDay(path.stem, pool, max(times, default=DAY)))
    return days


def labels(path: Path) -> dict[tuple[str, str, str], bool]:
    out: dict[tuple[str, str, str], bool] = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("same") is None:
            continue
        first, second = sorted((str(row["a"]), str(row["b"])))
        out[(str(row["day"]), first, second)] = bool(row["same"])
    return out
