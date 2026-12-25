"""Taizen artwork mapped to the existing Picture contract: facts, credit, offer, renditions.

The plugin test owns the HTTP shape; this file pins what a stored Taizen version becomes in the
facts builder, the picture offer and the ingest picture desk, with no anime-specific engine line.
"""

from __future__ import annotations

import hashlib
import io
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from PIL import Image

from app.curated.contracts.facts import printed_source_name
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_provenance import proves_source
from app.curated.contracts.renditions import forms_for, provable, rule_for
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.adapters import ADAPTERS
from app.curated.facts.body_pictures import essay_pictures
from app.curated.facts.picture_kinds import role_of
from app.curated.flow.picture_offer import pictures_of
from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from app.services.picture_sizes import Decoded, record_quality
from tests.feeds import REPO_ROOT

FIXTURE = Path(REPO_ROOT) / "backend/tests/fixtures/taizen/anime-195516.json"
NOW = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
CREDIT = "Data from Taizen"


def taizen_ctx() -> HostContext:
    document = FIXTURE.read_bytes()

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://taizen.moe/api/v1/anime/195516"
        return httpx.Response(200, content=document)

    transport = httpx.MockTransport(handler)
    return HostContext(http=httpx.AsyncClient(transport=transport), now=lambda: NOW)


async def taizen_item(**config: object) -> dict:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    plugin = next(p for p in loaded if p.manifest.id == "taizen").module
    result = await plugin.fetch(taizen_ctx(), {"anilist_id": 195516, **config})
    assert isinstance(result, list) and len(result) == 1, result
    return result[0]


async def taizen_facts(**config: object):
    item = await taizen_item(**config)
    version = StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src-taizen",
        plugin_id="taizen",
        type=item["type"],
        title=item["title"],
        url=item["url"],
        published_at=item["published_at"],
        payload=item["payload"],
        outlet="Taizen",
    )
    return build_facts(version)


def test_taizen_is_an_adapter_in_the_one_table() -> None:
    assert ADAPTERS["taizen"].__module__.endswith(".taizen")


@pytest.mark.asyncio()
async def test_a_taizen_record_becomes_an_art_fact_with_its_credit() -> None:
    facts = await taizen_facts()
    assert facts.kind == "article"
    assert facts.source_name == CREDIT
    assert facts.source_name_kind == "stated"
    assert printed_source_name(facts) == CREDIT
    assert facts.creator.name == "The Apothecary Diaries Season 3"
    assert facts.series == "The Apothecary Diaries Season 3"
    assert facts.series_id == "anilist:195516"
    assert facts.native_title == "薬屋のひとりごと 第3期"
    assert facts.studio == "OLM"
    picture = facts.picture
    assert picture is not None
    assert picture.url == "https://taizen.moe/i/a/195516/cover-xl"
    assert picture.kind == "key art"
    assert picture.credit == CREDIT
    assert picture.label == "Cover of The Apothecary Diaries Season 3"
    assert [(one.url, one.w_px, one.h_px) for one in of(picture).renditions] == [
        ("https://taizen.moe/i/a/195516/cover", 230, 326),
        ("https://taizen.moe/i/a/195516/cover-xl", 460, 652),
    ]
    role, reason = role_of(picture)
    assert role == "illustration"
    assert reason.code == "picture_kind.stated_kind"
    assert of(picture).cutout is None


@pytest.mark.asyncio()
async def test_every_offered_taizen_picture_is_credited_and_unique() -> None:
    facts = await taizen_facts(stills=0)
    offers = pictures_of(facts)
    urls = [offer.url for offer in offers]
    assert urls[0] == "https://taizen.moe/i/a/195516/cover-xl"
    assert [offer.source for offer in offers] == ["top"] + ["body"] * (len(offers) - 1)
    assert set(urls) == {
        "https://taizen.moe/i/a/195516/cover-xl",
        "https://taizen.moe/i/a/195516/banner",
        "https://taizen.moe/i/a/195516/clearart?v=f1824700",
        "https://taizen.moe/i/a/195516/art?v=36dc2daf",
        "https://taizen.moe/i/art/49027",
        "https://taizen.moe/i/art/49049",
    }
    assert all(offer.picture.credit == CREDIT for offer in offers)
    assert all(offer.picture.kind != "avatar_or_logo" for offer in offers)
    assert all(of(offer.picture).cutout is None for offer in offers)
    kinds = {offer.url: offer.picture.kind for offer in offers}
    assert kinds["https://taizen.moe/i/a/195516/clearart?v=f1824700"] == "illustration"
    assert kinds["https://taizen.moe/i/a/195516/art?v=36dc2daf"] == "key art"
    assert kinds["https://taizen.moe/i/art/49027"] == "title_card"
    assert kinds["https://taizen.moe/i/art/49049"] == "key art"
    assert all(url.split("?")[0] != "https://taizen.moe/i/a/195516/logo" for url in urls)


@pytest.mark.asyncio()
async def test_a_body_picture_reads_its_credit_and_stated_kind() -> None:
    facts = await taizen_facts(stills=0)
    records = essay_pictures(facts.body, facts.picture)
    assert records
    assert all(record.credit == CREDIT for record in records)
    assert all(record.credit_label == "illustration" for record in records)
    assert all(record.picture.credit == CREDIT for record in records)
    by_url = {record.picture.url: record for record in records}
    assert by_url["https://taizen.moe/i/art/49027"].picture.kind == "title_card"
    assert role_of(by_url["https://taizen.moe/i/art/49027"].picture)[0] == "illustration"
    assert by_url["https://taizen.moe/i/art/49027"].caption is None


@pytest.mark.asyncio()
async def test_stills_carry_episode_captions_and_stay_illustrations() -> None:
    facts = await taizen_facts(stills=2)
    records = [
        record
        for record in essay_pictures(facts.body, facts.picture)
        if "/i/e/" in (record.picture.url or "")
    ]
    assert [record.caption for record in records] == ["Episode 9 still.", "Episode 8 still."]
    assert all(
        record.credit == CREDIT and record.credit_label == "illustration" for record in records
    )
    assert all(record.picture.kind == "illustration" for record in records)


@pytest.mark.asyncio()
async def test_taizen_art_proves_its_own_address_and_no_foreign_one() -> None:
    facts = await taizen_facts(stills=0)
    pool = {"i1": facts}
    assert proves_source("https://taizen.moe/i/a/195516/cover-xl", "i1", pool)
    assert proves_source("https://taizen.moe/i/a/195516/cover", "i1", pool)
    assert proves_source("https://taizen.moe/i/a/195516/banner", "i1", pool)
    assert proves_source("https://taizen.moe/i/a/195516/clearart?v=f1824700", "i1", pool)
    assert proves_source("https://taizen.moe/i/a/195516/art?v=36dc2daf", "i1", pool)
    assert proves_source("https://taizen.moe/i/art/49027", "i1", pool)
    assert not proves_source("https://taizen.moe/i/art/49022", "i1", pool)
    assert not proves_source("https://taizen.moe/i/a/195516/logo?v=e86822aa", "i1", pool)
    assert not proves_source("https://taizen.moe/i/art/49027", "other", pool)
    assert not proves_source("https://elsewhere.test/i/art/49027", "i1", pool)


def test_the_taizen_cover_rendition_row_is_data_and_only_names_cover() -> None:
    url = "https://taizen.moe/i/a/195516/cover-xl"
    rule = rule_for(url)
    assert rule is not None and rule.id == "taizen-cover"
    assert [(one.url, one.w_px, one.h_px) for one in forms_for(url)] == [
        ("https://taizen.moe/i/a/195516/cover", 230, 326),
        ("https://taizen.moe/i/a/195516/cover-xl", 460, 652),
    ]
    assert provable("https://taizen.moe/i/a/195516/cover-xl", "https://taizen.moe/i/a/195516/cover")
    assert provable("https://taizen.moe/i/a/195516/cover", "https://taizen.moe/i/a/195516/cover-xl")
    assert not provable("https://taizen.moe/i/a/195516/cover", "https://taizen.moe/i/art/49049")
    assert forms_for("https://taizen.moe/i/a/195516/banner") == ()
    assert forms_for("https://taizen.moe/i/e/195516/9") == ()


@pytest.mark.asyncio()
async def test_the_picture_desk_measures_the_taizen_bytes_and_digests_them() -> None:
    item = await taizen_item(stills=0)
    payload = item["payload"]
    body_url = next(block["url"] for block in payload["body"] if block["kind"] == "image")
    output = io.BytesIO()
    Image.new("RGB", (460, 652), (90, 130, 170)).save(output, format="PNG")
    png = output.getvalue()

    async def fetch(address: str) -> Decoded:
        assert address.startswith("https://taizen.moe/"), address
        return Decoded(body=png)

    updated, filled = await record_quality(payload, fetch)
    assert filled >= 2
    measured = updated["image_extra_large"]["picture_facts"]
    assert measured["content_hash"] == hashlib.sha256(png).hexdigest()
    assert (measured["capacity"]["px_w"], measured["capacity"]["px_h"]) == (460, 652)
    body_block = next(
        block for block in updated["body"] if block["kind"] == "image" and block["url"] == body_url
    )
    assert body_block["picture_facts"]["content_hash"] == hashlib.sha256(png).hexdigest()
