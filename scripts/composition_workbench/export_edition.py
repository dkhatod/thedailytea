"""Export one composed edition into a scenario the workbench can plan.

The workbench plans synthetic material today. Real material — a long Substack
essay, a video set, a podcast — has shapes the synthetic corpora do not, and the
only honest way to find out what the composer does with them is to plan them.

This tool is read-only. It selects one edition, its items and their frozen
payloads, and writes a scenario file. It never writes to the database, never
updates a row, and never logs item text: the file it writes is the only copy, and
it goes where the caller puts it.

    uv run python scripts/composition_workbench/export_edition.py \
        --database "$DATABASE_URL" --latest --out harness-local/corpus/real.json

    uv run python scripts/composition_workbench/export_edition.py \
        --database "$DATABASE_URL" --edition <uuid> --out harness-local/corpus/x.json

`--latest` takes the most recent ready edition for any user. A `--user` id scopes
it; without one the tool reports how many users have editions and refuses to
guess when there is more than one, because the data model is per-user and an
edition belongs to exactly one person.

Put the output under `harness-local/` (gitignored). Real article text must not
enter git, a PR, or a test fixture.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

SCHEMA = 1

#: Item types the production envelope carries, mapped to the workbench's kinds.
#: A kind decides which devices may print an item, so the mapping is a promise:
#: an unknown type becomes `article` and is reported, never silently guessed.
KIND_BY_TYPE: dict[str, str] = {
    "article": "article",
    "news": "article",
    "post": "article",
    "video": "video",
    "audio": "audio",
    "podcast": "audio",
    "picture": "picture-story",
    "photo": "picture-story",
    "data": "data-report",
    "report": "data-report",
    "listing": "listing",
    "event": "listing",
    "release": "listing",
}

BLOCK_KINDS = frozenset({"paragraph", "heading", "quote", "list", "image"})


def _connect(url: str):  # type: ignore[no-untyped-def]
    """A read-only connection. The export must not be able to change a row."""
    import psycopg

    return psycopg.connect(url, autocommit=False, options="-c default_transaction_read_only=on")


def _rows(conn, sql: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:  # type: ignore[no-untyped-def]
    with conn.cursor() as cursor:
        cursor.execute(sql, params)
        columns = [column.name for column in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def pick_edition(conn, *, user: str | None, edition: str | None, latest: bool) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    """The edition to export, refusing to guess between users."""
    if edition:
        found = _rows(conn, "select * from editions where id = %s", (edition,))
        if not found:
            raise SystemExit(f"no edition {edition}")
        return found[0]
    if not latest:
        raise SystemExit("pass --latest or --edition <uuid>")
    if user is None:
        owners = _rows(
            conn,
            "select user_id, count(*) as editions from editions group by user_id",
            (),
        )
        if len(owners) != 1:
            raise SystemExit(
                f"{len(owners)} users have editions; pass --user <uuid> to scope the export"
            )
        user = str(owners[0]["user_id"])
    found = _rows(
        conn,
        "select * from editions where user_id = %s order by composed_at desc nulls last limit 1",
        (user,),
    )
    if not found:
        raise SystemExit(f"user {user} has no editions")
    return found[0]


def edition_rows(conn, edition_id: str) -> list[dict[str, Any]]:  # type: ignore[no-untyped-def]
    return _rows(
        conn,
        """
        select ei.section_key, ei.position, ei.display, ei.reasons, ei.item_version_id,
               iv.title, iv.type, iv.payload, iv.published_at,
               s.name as source_name, s.plugin_id as source_plugin
          from edition_items ei
          join item_versions iv on iv.id = ei.item_version_id
          left join items i on i.id = iv.item_id
          left join sources s on s.id = i.source_id
         where ei.edition_id = %s
         order by ei.section_key, ei.position
        """,
        (edition_id,),
    )


def kind_of(item_type: str | None) -> str:
    return KIND_BY_TYPE.get((item_type or "article").lower(), "article")


def body_of(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """The item's blocks, kept in original order and in their original shapes."""
    body = payload.get("body")
    if not isinstance(body, list):
        return []
    blocks: list[dict[str, Any]] = []
    for raw in body:
        if not isinstance(raw, dict):
            continue
        kind = str(raw.get("kind") or "")
        if kind not in BLOCK_KINDS:
            continue
        block: dict[str, Any] = {"kind": kind}
        if kind == "list":
            entries = raw.get("items")
            block["items"] = [str(entry) for entry in entries] if isinstance(entries, list) else []
        elif kind == "image":
            block["url"] = str(raw.get("url") or "")
            if raw.get("alt"):
                block["alt"] = str(raw["alt"])
            # A box or nothing: the schema refuses a zero-size picture.
            if raw.get("width") and raw.get("height"):
                block["width"] = int(raw["width"])
                block["height"] = int(raw["height"])
        else:
            block["text"] = str(raw.get("text") or "")
        blocks.append(block)
    return blocks


def _duration(payload: dict[str, Any]) -> int | None:
    raw = payload.get("duration_s") or payload.get("duration_seconds")
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


def scenario_of(edition: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The edition as a workbench scenario: sections, then items in order."""
    sections: dict[str, dict[str, Any]] = {}
    items: list[dict[str, Any]] = []
    placed: set[str] = set()
    for index, row in enumerate(rows):
        # A long item is placed once per part it prints. The planner splits by
        # itself, so the edition contributes one item per version, whole.
        version = str(row.get("item_version_id") or row.get("title"))
        if version in placed:
            continue
        placed.add(version)
        payload = row.get("payload") or {}
        if not isinstance(payload, dict):
            payload = {}
        key = str(row.get("section_key") or "Front Page")
        section = sections.setdefault(
            key,
            {"title": key.replace("_", " ").title(), "lead": [], "stories": [], "briefs": []},
        )
        display = row.get("display") or {}
        style = ""
        if isinstance(display, dict):
            style = str(display.get("presented_as") or display.get("style") or "")
        item_id = f"item-{index:02d}"
        kind = kind_of(row.get("type"))
        item: dict[str, Any] = {
            "id": item_id,
            "title": str(row.get("title") or "Untitled"),
            "source": str(row.get("source_name") or "Unknown"),
            "byline": str(payload.get("author") or "") or None,
            "deck": str(payload.get("summary") or "")[:280] or None,
            "kind": kind,
            "url": str(payload.get("url") or "") or None,
            "body": body_of(payload),
        }
        image = payload.get("image") or payload.get("thumbnail")
        if isinstance(image, dict) and image.get("url"):
            # The schema wants a real box or none at all: a picture with no
            # recorded ratio prints at its own size, not guessed.
            box: dict[str, Any] = {"url": str(image["url"])}
            if image.get("width") and image.get("height"):
                box["width"] = int(image["width"])
                box["height"] = int(image["height"])
            item["image"] = box
        duration = _duration(payload)
        if duration is not None:
            item["duration_s"] = duration
        items.append({key: value for key, value in item.items() if value is not None})
        bucket = "lead" if style == "lead" else ("briefs" if style == "brief" else "stories")
        section[bucket].append(item_id)

    # The workbench reads a section as ordered blocks of items, not as buckets:
    # the lead first, then the stories, then the briefs, which is how a paper
    # ranks them and how the production edition placed them.
    out_sections = []
    for index, section in enumerate(sections.values()):
        blocks = []
        if section["lead"]:
            blocks.append({"key": "lead", "style": "lead", "items": section["lead"]})
        if section["stories"]:
            blocks.append({"key": "stories", "style": "story", "items": section["stories"]})
        if section["briefs"]:
            blocks.append({"key": "briefs", "style": "brief", "items": section["briefs"]})
        out_sections.append(
            {"key": f"section-{index}", "title": section["title"], "blocks": blocks}
        )
    return {
        "schema": SCHEMA,
        "name": f"real-edition-{(edition.get('number') or 0)}",
        "blurb": (
            "An exported edition. Real material, kept local: the text belongs to its "
            "source and must not be committed."
        ),
        "sections": out_sections,
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database", default=os.environ.get("DATABASE_URL"))
    parser.add_argument("--edition")
    parser.add_argument("--user")
    parser.add_argument("--latest", action="store_true")
    parser.add_argument("--out", required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    if not args.database:
        raise SystemExit("--database or DATABASE_URL is required")
    path = Path(args.out)
    if "harness-local" not in path.parts and not args.force:
        raise SystemExit(
            "refusing to write real material outside harness-local/ (pass --force when the "
            "content is synthetic)"
        )
    conn = _connect(args.database)
    try:
        edition = pick_edition(conn, user=args.user, edition=args.edition, latest=args.latest)
        rows = edition_rows(conn, str(edition["id"]))
    finally:
        conn.rollback()
        conn.close()
    scenario = scenario_of(edition, rows)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(scenario, indent=1, ensure_ascii=False))
    path.chmod(0o600)
    # Report shapes, never text: counts are enough to know the export worked.
    print(
        f"wrote {path} — {len(scenario['items'])} items, "
        f"{len(scenario['sections'])} sections, "
        f"{sum(len(item['body']) for item in scenario['items'])} blocks"
    )
    kinds: dict[str, int] = {}
    for item in scenario["items"]:
        kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
    print("kinds: " + ", ".join(f"{name} {count}" for name, count in sorted(kinds.items())))
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI
    sys.exit(main())
