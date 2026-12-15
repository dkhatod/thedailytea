"""Re-fetch the items whose stored version predates a field the plugin now asks for (G19).

A version is append-only, so a field a plugin began asking for after that version was stored
is absent from it for ever. `app/curated/facts/predates.py` names those versions from the rows
in `predates.json`; this command asks the source again for exactly the fields those rows name
and writes a **new** day beside the frozen one — `<day>-refetched.json`, never a rewrite — with
a header that states the re-fetch clock, the versions it replaced and the fields it asked for.

    uv run python scripts/refetch_predating.py --day day-2026-11-30
    uv run python scripts/refetch_predating.py --day day-2026-12-01 --out /tmp/dt1

Nothing is invented: a field the source does not answer for is left out of the new version and
the command prints it as a finding, exactly as the nightly would. The stored version's other
words (its title, its summary, its body) are not replaced — this asks for the fields the rows
name, which is what the policy decides, and a re-fetch of a whole item is the ingest's job.

Its host: the Anime diptych prints the native title the moment a version states it (block
`watch.diptych`), and a field the source did not answer for is printed as a finding and left out
of the new version rather than filled.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.util
import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for beside in (ROOT / "backend", ROOT / "scripts"):
    if str(beside) not in sys.path:
        sys.path.insert(0, str(beside))

from curated_store import clocks as version_clocks  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.facts.adapters.anilist import media_id_of  # noqa: E402
from app.curated.facts.predates import (  # noqa: E402
    FieldRow,
    Policy,
    Stored,
    load_policy,
    pending,
)
from app.fetch import build_client  # noqa: E402

CORPUS = ROOT / "harness-local" / "corpus"
DAY_DIRS = ("real", "refetched", "measured", "nightly")

_spec = importlib.util.spec_from_file_location(
    "anilist_plugin_restate", ROOT / "plugins" / "anilist" / "anilist" / "__init__.py"
)
if _spec is None or _spec.loader is None:  # pragma: no cover - a missing plugin is a setup error
    raise RuntimeError("cannot load the AniList plugin")
anilist = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = anilist
_spec.loader.exec_module(anilist)

#: The plugins a re-fetch can ask again, by the name the policy rows use. A plugin that states
#: no per-item answer yet is a row's problem, not this command's: it is stated, never guessed.
REFETCHERS: dict[str, Any] = {"anilist": anilist}

#: The one request budget a run spends, so a night's re-fetch has a stated ceiling: one page
#: per `anilist.RESTATE_PAGE` ids, and the policy's cap bounds the ids.
MAX_REQUESTS = 40


def day_file(asked: str) -> Path:
    """The frozen day `asked` names, looked up in the corpus directories in order."""
    for part in DAY_DIRS:
        directory = CORPUS / part
        for candidate in (directory / f"{asked}.json", directory / f"day-{asked}.json"):
            if candidate.is_file():
                return candidate
    raise SystemExit(f"refetch: no day named {asked!r} under {', '.join(DAY_DIRS)}")


def stored_of(document: dict[str, Any], fetched_at: dict[str, datetime | None]) -> list[Stored]:
    """One day's items as the scan reads them: the plugin, the version's clock and its payload."""
    return [
        Stored(
            plugin=str(item.get("plugin") or ""),
            item_id=str(item["item_id"]),
            version_id=str(item["version_id"]),
            fetched_at=fetched_at.get(str(item["version_id"])),
            payload=item.get("payload") or {},
        )
        for item in document["items"]
    ]


def clocks(version_ids: list[str]) -> dict[str, datetime | None]:
    """When the store wrote each version, or an emptied clock when the store is away.

    The clock is what makes the claim "this version predates the field" a fact instead of a
    guess, so the answer is asked of the store beside the export (`curated_store.py`); a run
    without one reads every version it holds as predating (`predates.py::_predates`).
    """
    found = version_clocks(version_ids)
    if found is None:
        print("clock: unread; every version is read as predating")
        return {}
    return dict(found)


async def fetch_fields(
    rows: tuple[FieldRow, ...], wanted: list[Stored]
) -> dict[str, tuple[int, dict[int, dict[str, object]]]]:
    """Ask each plugin again for the media the wanted versions name: `plugin -> (ids, stated)`."""
    out: dict[str, tuple[int, dict[int, dict[str, object]]]] = {}
    async with build_client() as http:
        ctx = SimpleNamespace(now=lambda: datetime.now(UTC), http=http)
        for plugin in dict.fromkeys(row.plugin for row in rows):
            fetcher = REFETCHERS.get(plugin)
            if fetcher is None:
                continue
            media = media_ids(wanted, plugin)
            if not media:
                continue
            answer = await fetcher.restate(ctx, sorted(media))
            if isinstance(answer, fetcher.TypedFailure):
                print(f"refetch: {plugin} refused ({answer.kind}) and states nothing")
                continue
            out[plugin] = (len(media), answer)
    return out


def media_ids(wanted: list[Stored], plugin: str) -> set[int]:
    """The works these versions name: the plugin's own key, else the address it wrote.

    Never a title: a name is not an identity, and a re-fetch that guessed by name would hand
    another show's art to the page.
    """
    ids: set[int] = set()
    for one in wanted:
        if one.plugin != plugin:
            continue
        found = media_id_of(one.payload)
        if found is not None:
            ids.add(found)
    return ids


def restated(
    document: dict[str, Any],
    plugin: str,
    stated: dict[int, dict[str, object]],
    keys: set[str],
) -> int:
    """Give each item the keys the policy asked for, as a NEW version; returns how many.

    The payload keeps every word the frozen version holds (its title, its summary, its body)
    and gains only the keys the triggering rows name — a re-fetch of the *fields* the policy
    decided, never of every key the source happens to state, so the paper changes for the
    reason the rows give and no other. The version id is derived from the item and the keys
    that arrived, so the same answer twice writes the same id.
    """
    changed = 0
    for item in document["items"]:
        if item.get("plugin") != plugin:
            continue
        payload = item.get("payload") or {}
        media = media_id_of(payload)
        if media is None or media not in stated:
            continue
        fresh = {
            key: value
            for key, value in stated[media].items()
            if key in keys and payload.get(key) != value
        }
        if not fresh:
            continue
        digest = hashlib.sha256(
            json.dumps([item["item_id"], sorted(fresh)], sort_keys=True).encode()
        ).hexdigest()[:16]
        item["payload"] = {**payload, **fresh}
        item["version_id"] = str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"refetch:{item['item_id']}:{digest}")
        )
        changed += 1
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True, help="a corpus day name or a bare date")
    parser.add_argument("--out", default="", help="where to write the re-fetched day")
    args = parser.parse_args(argv)

    policy: Policy = load_policy()
    source = day_file(args.day)
    document = json.loads(source.read_text(encoding="utf-8"))
    versions = stored_of(document, clocks([str(item["version_id"]) for item in document["items"]]))
    found = pending(versions, policy)

    print(f"day      {source}")
    for reason in found.findings:
        print(f"finding  {reason.code} {json.dumps(reason.params, ensure_ascii=False)}")
    print(f"wanted   {len(found.refetch)} of {_versions(found, policy)} versions the rows name")

    rows = tuple(
        row
        for row in policy.fields
        if row.triggers_refetch and any(one.plugin == row.plugin for one in found.refetch)
    )
    answered = asyncio.run(fetch_fields(rows, list(found.refetch)))
    replaced = 0
    for plugin, (asked, stated) in answered.items():
        if asked > policy.per_night_cap:
            print(
                f"refetch: {plugin} asked about {asked} media, over the cap {policy.per_night_cap}"
            )
        keys = {row.path.split(".")[0] for row in rows if row.plugin == plugin}
        replaced += restated(document, plugin, stated, keys)
        print(
            f"refetch: {plugin} stated {len(stated)} of {asked} media; {replaced} versions written"
        )

    out = (
        Path(args.out).expanduser().resolve()
        if args.out
        else source.with_name(f"{source.stem}-refetched.json")
    )
    asked_fields = sorted({row.field for row in rows if row.plugin in answered})
    document["name"] = out.stem
    document["blurb"] = (
        f"{document.get('blurb', '')}".strip()
        + f" Re-fetched {datetime.now(UTC).strftime('%Y-%m-%d %H:%MZ')} by"
        f" scripts/refetch_predating.py: {replaced} versions written for the fields"
        f" {', '.join(asked_fields) or 'none asked'}."
    )
    out.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    print(f"wrote    {out}")
    return 0


def _versions(found: Any, policy: Policy) -> int:
    """How many versions the triggering rows name, before the cap: the cap's own context."""
    return sum(
        int(reason.params["versions"])
        for reason in found.findings
        if any(
            row.field == reason.params["field"] and row.triggers_refetch for row in policy.fields
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
