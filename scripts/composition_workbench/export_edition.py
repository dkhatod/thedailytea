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
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any

# `scripts/` on the path so this file reads the same package the tests and `-m` runs do
# when it is run as a path (`uv run python scripts/composition_workbench/export_edition.py`).
_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from composition_workbench.model import parse_links  # noqa: E402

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


def latest_version_rows(
    conn, profile_id: str, edition_id: str | None = None, days: int | None = 7
) -> list[dict[str, Any]]:  # type: ignore[no-untyped-def]
    """The newest version of every item the profile's live sources hold.

    This is the day's material, not the scheduler's choice: no seen set, no cap, no
    section rule. `days` is the one bound the caller chooses — a slice that reads the
    whole archive never faces a thin day, so the window is stated rather than inherited;
    `None` means everything. `edition_id` narrows the item set to the stories one edition
    placed, so a re-export can be read beside the frozen copy it replaces. The connection
    is read-only, so the seen state cannot move here.
    """
    restriction = ""
    params: list[Any] = [profile_id]
    if days is not None:
        restriction += "\n          and v.published_at >= now() - make_interval(days => %s)"
        params.append(days)
    if edition_id is not None:
        restriction += """
          and v.item_id in (select iv.item_id from edition_items ei
                             join item_versions iv on iv.id = ei.item_version_id
                            where ei.edition_id = %s)
        """
        params.append(edition_id)
    return _rows(
        conn,
        f"""
        with newest as (
            select distinct on (v.item_id)
                   v.item_id, v.id, v.title, v.type, v.payload, v.published_at
              from item_versions v
              join items i on i.id = v.item_id
              join sources s on s.id = i.source_id
              join profile_sources ps on ps.source_id = s.id and ps.profile_id = %s
             where s.enabled and not ps.muted and s.archived_at is null{restriction}
             order by v.item_id, v.fetched_at desc, v.id desc
        )
        select 'Latest' as section_key,
               row_number() over (order by n.published_at desc nulls last, n.title) as position,
               n.id as item_version_id, n.title, n.type, n.payload, n.published_at,
               s2.name as source_name, s2.plugin_id as source_plugin
          from newest n
          join items i2 on i2.id = n.item_id
          join sources s2 on s2.id = i2.source_id
         order by position
        """,  # noqa: S608 - `restriction` is this module's own constant, never a caller's
        tuple(params),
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
        # The one field the payload carries that print decisions need: the target a
        # sentence pointed at, and the anchor's words. Nothing else is copied.
        links = parse_links(raw.get("links"))
        if links:
            block["links"] = links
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


def latest_scenario(
    profile_id: str, rows: list[dict[str, Any]], local_date: str, days: int | None = 7
) -> dict[str, Any]:
    """The profile's newest versions as a workbench scenario, labelled by what it is.

    One section, one run of stories, newest first. The scenario says where it came
    from in its own `name`: a reader who finds this file must not mistake it for a
    composed edition, because it is not one — no profile rank ordered these items, no
    section rule chose them, and no seen set was consulted. The one bound is `days`,
    and it is printed, so the corpus's size is a decision and not an inheritance.
    """
    scenario = scenario_of({}, rows)
    span = "every stored day" if days is None else f"the last {days} day(s)"
    scenario["name"] = f"latest-versions-{'all' if days is None else f'{days}d'}-{local_date}"
    scenario["blurb"] = (
        f"The newest stored version of every item this paper's sources hold in {span},"
        f" on {local_date}. Source: latest-versions. Real material, kept local: the text"
        " belongs to its source and must not be committed."
    )
    return scenario


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database", default=os.environ.get("DATABASE_URL"))
    parser.add_argument("--edition")
    parser.add_argument("--user")
    parser.add_argument("--latest", action="store_true")
    parser.add_argument(
        "--mode",
        choices=("edition", "latest-versions"),
        default="edition",
        help="edition: the versions one edition froze; latest-versions: the newest version of"
        " every item the profile holds, with no window and no seen set",
    )
    parser.add_argument("--profile", help="the paper to export for, with --mode latest-versions")
    parser.add_argument(
        "--days",
        default="7",
        help="latest-versions only: how many days of publishing to read (default 7; `all` for"
        " everything). The bound is chosen here because a slice that reads the whole archive"
        " never faces a thin day",
    )
    parser.add_argument("--out", required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    if not args.database:
        raise SystemExit("--database or DATABASE_URL is required")
    if args.mode == "latest-versions" and not args.profile:
        raise SystemExit("--mode latest-versions needs --profile <uuid>")
    if args.mode == "edition" and args.profile:
        raise SystemExit("--profile belongs to --mode latest-versions; --edition picks an edition")
    path = Path(args.out)
    if "harness-local" not in path.parts and not args.force:
        raise SystemExit(
            "refusing to write real material outside harness-local/ (pass --force when the "
            "content is synthetic)"
        )
    conn = _connect(args.database)
    try:
        if args.mode == "latest-versions":
            try:
                days = None if str(args.days).lower() == "all" else int(args.days)
            except ValueError as exc:
                raise SystemExit(
                    f"--days takes a number of days or `all`, not {args.days!r}"
                ) from exc
            if days is not None and days < 1:
                raise SystemExit("--days must be at least 1, or `all`")
            rows = latest_version_rows(conn, str(args.profile), args.edition, days)
            if not rows:
                raise SystemExit(f"profile {args.profile} holds no items in that window")
            owner = _rows(conn, "select name from profiles where id = %s", (str(args.profile),))
            if not owner:
                raise SystemExit(f"no profile {args.profile}")
            local_date = dt.date.today().isoformat()
            print(
                f"mode: latest-versions, profile {owner[0]['name']!r}, "
                f"days: {days if days is not None else 'all'}, {local_date}"
            )
            scenario = latest_scenario(str(args.profile), rows, local_date, days)
        else:
            edition = pick_edition(conn, user=args.user, edition=args.edition, latest=args.latest)
            rows = edition_rows(conn, str(edition["id"]))
            scenario = scenario_of(edition, rows)
    finally:
        conn.rollback()
        conn.close()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(scenario, indent=1, ensure_ascii=False))
    path.chmod(0o600)
    # Report shapes, never text: counts are enough to know the export worked.
    blocks = [block for item in scenario["items"] for block in item["body"]]
    linked = sum(1 for block in blocks if block.get("links"))
    print(
        f"wrote {path} — {len(scenario['items'])} items, "
        f"{len(scenario['sections'])} sections, {len(blocks)} blocks, {linked} with links"
    )
    kinds: dict[str, int] = {}
    for item in scenario["items"]:
        kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
    print("kinds: " + ", ".join(f"{name} {count}" for name, count in sorted(kinds.items())))
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI
    sys.exit(main())
