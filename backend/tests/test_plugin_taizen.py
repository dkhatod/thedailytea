"""The `taizen` plugin: one anime's art material keyed by AniList id. No real network.

The captured records are the study review files `review/taizen-2026-12-01/{195516,195604}.json`
copied verbatim; the fake answers the one REST request that keyed the capture.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest

from app.core.ingest_versions import content_hash
from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT
from thedailytea_sdk.sdk import TypedFailure

FIXTURE = Path(REPO_ROOT) / "backend/tests/fixtures/taizen/anime-195516.json"
CAPTURE = json.loads(FIXTURE.read_text(encoding="utf-8"))
NOW = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
CONFIG = {"anilist_id": 195516}
CREDIT = "Data from Taizen"


def ok(document: dict | None = None) -> httpx.Response:
    payload = CAPTURE if document is None else document
    return httpx.Response(200, json=payload)


class FakeTaizen:
    """Answers the one Taizen REST request; records method, URL and headers."""

    def __init__(self, response: httpx.Response | None = None) -> None:
        self.response = response
        self.asked: list[tuple[str, str, dict[str, str]]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.asked.append((request.method, str(request.url), dict(request.headers)))
        if self.response is not None:
            return self.response
        return ok()

    def ctx(self) -> HostContext:
        transport = httpx.MockTransport(self.handler)
        return HostContext(http=httpx.AsyncClient(transport=transport), now=lambda: NOW)


@pytest.fixture(scope="module")
def taizen():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "taizen").module


def test_the_manifest_declares_the_taizen_credit_and_truthful_capabilities() -> None:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    manifest = next(p for p in loaded if p.manifest.id == "taizen").manifest
    assert manifest.sdk == ">=1.7,<2.0"
    assert manifest.credit is not None
    assert manifest.credit.text == CREDIT
    assert manifest.credit.url == "https://taizen.moe"
    assert manifest.consume_follows is False
    assert manifest.capabilities.url_extract is False
    assert manifest.capabilities.render is False
    assert manifest.capabilities.setup_input is None
    assert manifest.capabilities.name_search is None
    assert manifest.capabilities.preview.name is False
    assert manifest.capabilities.preview.url is False


def test_the_materials_sidecar_states_only_body_and_picture() -> None:
    raw = json.loads((REPO_ROOT / "plugins/taizen/materials.json").read_text(encoding="utf-8"))
    assert raw == {"schema": 1, "materials": {"article": ["body", "picture"]}}


def item_of(result) -> dict:
    assert isinstance(result, list), result
    assert len(result) == 1
    return result[0]


def image_urls(body: list[dict]) -> list[str]:
    return [block["url"] for block in body if block.get("kind") == "image"]


def src_keys(urls: list[str]) -> list[str]:
    keys = []
    for url in urls:
        parts = urlsplit(url)
        keys.append(f"{parts.netloc}/{parts.path}".casefold())
    return keys


async def test_the_source_fetches_one_taizen_record_by_anilist_id(taizen) -> None:
    web = FakeTaizen()
    item = item_of(await taizen.fetch(web.ctx(), CONFIG))
    method, url, headers = web.asked[0]
    assert method == "GET"
    assert url == "https://taizen.moe/api/v1/anime/195516"
    assert headers.get("accept") == "application/json"
    assert "authorization" not in {key.casefold() for key in headers}
    assert item["type"] == "article"
    assert item["schema_version"] == 1
    assert item["external_id"] == "taizen:195516"
    assert item["title"] == "The Apothecary Diaries Season 3"
    assert item["url"] == "https://taizen.moe/anime/195516/kusuriya-no-hitorigoto-3rd-season"
    assert item["published_at"] is None


async def test_the_item_carries_the_captured_fields_and_the_required_credit(taizen) -> None:
    data = CAPTURE["data"]
    item = item_of(await taizen.fetch(FakeTaizen().ctx(), CONFIG))
    payload = item["payload"]
    assert payload["source_name"] == CREDIT
    assert "credit_url" not in payload
    assert payload["media_id"] == 195516
    assert payload["titles"] == {
        "english": "The Apothecary Diaries Season 3",
        "romaji": "Kusuriya no Hitorigoto 3rd Season",
        "native": "薬屋のひとりごと 第3期",
    }
    assert payload["studio"] == "OLM"
    assert payload["cover_color"] == "#e4a128"
    assert payload["image"] == {
        "url": data["coverImage"]["large"],
        "alt": "Cover of The Apothecary Diaries Season 3",
        "credit": CREDIT,
        "kind": "key art",
    }
    assert payload["image_extra_large"]["url"] == data["coverImage"]["extraLarge"]
    assert payload["banner_image"]["url"] == data["bannerImage"]
    assert payload["clear_art"]["url"] == data["clearArt"]
    assert payload["art"]["url"] == data["art"]
    assert payload["logo"]["url"] == data["logo"]
    assert payload["logo"]["kind"] == "title_card"
    assert payload["artwork"] == [
        {
            "id": row["id"],
            "type": row["type"],
            "url": row["url"],
            "lang": row["lang"],
            "likes": row["likes"],
        }
        for row in data["artwork"]
    ]
    assert payload["updated_at"] == "2026-12-02T00:05:13+00:00"


async def test_the_body_holds_the_primary_art_gallery_and_stills_once(taizen) -> None:
    item = item_of(await taizen.fetch(FakeTaizen().ctx(), CONFIG))
    payload = item["payload"]
    body = payload["body"]
    paragraphs = [block for block in body if block["kind"] == "paragraph"]
    assert paragraphs and paragraphs[0]["text"].startswith("In the aftermath")
    assert all("(Source:" not in block["text"] for block in paragraphs)
    images = [block for block in body if block["kind"] == "image"]
    urls = [block["url"] for block in images]
    assert urls == [
        "https://taizen.moe/i/a/195516/banner",
        "https://taizen.moe/i/a/195516/clearart?v=f1824700",
        "https://taizen.moe/i/a/195516/art?v=36dc2daf",
        "https://taizen.moe/i/art/49027",
        "https://taizen.moe/i/art/49049",
        "https://taizen.moe/i/e/195516/9",
        "https://taizen.moe/i/e/195516/8",
        "https://taizen.moe/i/e/195516/7",
        "https://taizen.moe/i/e/195516/6",
        "https://taizen.moe/i/e/195516/5",
        "https://taizen.moe/i/e/195516/4",
    ]
    assert len(set(src_keys(urls))) == len(urls)
    assert all(block["credit"] == CREDIT for block in images)
    assert all("credit_url" not in block for block in images)
    art = images[:5]
    assert [block["figcaption"] for block in art] == ["Illustration: Data from Taizen"] * 5
    assert art[1]["picture_kind"] == "illustration"
    assert art[2]["picture_kind"] == "key art"
    assert art[3]["picture_kind"] == "title_card"
    assert art[3]["alt"] == "Title treatment of The Apothecary Diaries Season 3"
    assert art[4]["picture_kind"] == "key art"
    assert {block["picture_kind"] for block in images} <= {"key art", "illustration", "title_card"}
    assert all(urlsplit(url).path != "/i/a/195516/logo" for url in urls)


async def test_the_artwork_setting_bounds_only_the_gallery(taizen) -> None:
    web = FakeTaizen()
    limited = item_of(await taizen.fetch(web.ctx(), {**CONFIG, "artwork": 1, "stills": 0}))
    urls = image_urls(limited["payload"]["body"])
    assert urls == [
        "https://taizen.moe/i/a/195516/banner",
        "https://taizen.moe/i/a/195516/clearart?v=f1824700",
        "https://taizen.moe/i/a/195516/art?v=36dc2daf",
        "https://taizen.moe/i/art/49027",
    ]
    none = item_of(await taizen.fetch(FakeTaizen().ctx(), {**CONFIG, "artwork": 0, "stills": 0}))
    assert image_urls(none["payload"]["body"]) == [
        "https://taizen.moe/i/a/195516/banner",
        "https://taizen.moe/i/a/195516/clearart?v=f1824700",
        "https://taizen.moe/i/a/195516/art?v=36dc2daf",
    ]


async def test_the_stills_setting_adds_the_latest_distinct_episode_stills(taizen) -> None:
    def stills_of(result) -> list[dict]:
        return [
            block
            for block in result["payload"]["body"]
            if block["kind"] == "image" and "/i/e/195516/" in block["url"]
        ]

    item = item_of(await taizen.fetch(FakeTaizen().ctx(), {**CONFIG, "stills": 2}))
    images = stills_of(item)
    assert [block["url"] for block in images] == [
        "https://taizen.moe/i/e/195516/9",
        "https://taizen.moe/i/e/195516/8",
    ]
    assert [block["figcaption"] for block in images] == [
        "Episode 9 still. Illustration: Data from Taizen",
        "Episode 8 still. Illustration: Data from Taizen",
    ]
    assert [block["alt"] for block in images] == [
        "Still from episode 9 of The Apothecary Diaries Season 3",
        "Still from episode 8 of The Apothecary Diaries Season 3",
    ]
    assert all(block["picture_kind"] == "illustration" for block in images)
    default = item_of(await taizen.fetch(FakeTaizen().ctx(), CONFIG))
    assert [block["url"].rsplit("/", 1)[-1] for block in stills_of(default)] == [
        "9",
        "8",
        "7",
        "6",
        "5",
        "4",
    ]
    off = item_of(await taizen.fetch(FakeTaizen().ctx(), {**CONFIG, "stills": 0}))
    assert stills_of(off) == []


async def test_missing_fields_stay_absent_and_bad_art_rows_are_dropped(taizen) -> None:
    minimal = {
        "ok": True,
        "data": {
            "id": 42,
            "isAdult": False,
            "title": {"english": "Minimal Show"},
            "siteUrl": "https://taizen.moe/anime/42/minimal-show",
            "description": None,
            "coverImage": None,
            "bannerImage": None,
            "logo": None,
            "clearArt": None,
            "art": None,
            "artwork": [
                {
                    "id": 1,
                    "type": "TVPOSTER",
                    "url": "https://taizen.moe/i/art/1",
                    "lang": "en",
                    "likes": 2,
                },
                {"id": 2, "type": "TVPOSTER", "url": "https://elsewhere.test/i/art/2"},
                {"id": 3, "type": "TVPOSTER", "url": "https://taizen.moe/i/art/3", "likes": True},
                "bad",
            ],
            "episodeList": [{"number": 1, "image": None}],
        },
    }
    item = item_of(await taizen.fetch(FakeTaizen(ok(minimal)).ctx(), {"anilist_id": 42}))
    payload = item["payload"]
    for key in (
        "image",
        "image_extra_large",
        "banner_image",
        "clear_art",
        "art",
        "logo",
        "studio",
        "cover_color",
        "updated_at",
    ):
        assert key not in payload, key
    assert payload["artwork"] == [
        {
            "id": 1,
            "type": "TVPOSTER",
            "url": "https://taizen.moe/i/art/1",
            "lang": "en",
            "likes": 2,
        },
        {
            "id": 3,
            "type": "TVPOSTER",
            "url": "https://taizen.moe/i/art/3",
            "lang": None,
            "likes": None,
        },
    ]
    assert payload["body"] == [
        {
            "kind": "image",
            "url": url,
            "alt": "Poster of Minimal Show",
            "credit": CREDIT,
            "figcaption": "Illustration: Data from Taizen",
            "picture_kind": "key art",
        }
        for url in ("https://taizen.moe/i/art/1", "https://taizen.moe/i/art/3")
    ]


async def test_an_adult_or_unknown_record_states_no_art_item(taizen) -> None:
    adult = CAPTURE["data"] | {"isAdult": True}
    result = await taizen.fetch(FakeTaizen(ok({"ok": True, "data": adult})).ctx(), CONFIG)
    assert result == []
    unknown = CAPTURE["data"] | {"isAdult": None}
    result = await taizen.fetch(FakeTaizen(ok({"ok": True, "data": unknown})).ctx(), CONFIG)
    assert isinstance(result, TypedFailure) and result.kind == "parse_error"


async def test_another_record_id_is_a_parse_failure(taizen) -> None:
    other = {"ok": True, "data": CAPTURE["data"] | {"id": 195604}}
    result = await taizen.fetch(FakeTaizen(ok(other)).ctx(), CONFIG)
    assert isinstance(result, TypedFailure) and result.kind == "parse_error"


@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (404, {"ok": False, "error": "No anime", "code": "not_found"}, "not_found"),
        (403, {"ok": False, "error": "Blocked", "code": "forbidden"}, "refused"),
        (429, {"ok": False, "error": "Slow", "code": "rate_limited"}, "rate_limited"),
        (503, {"ok": False, "error": "Paused", "code": "paused"}, "unreachable"),
        (400, {"ok": False, "error": "Bad", "code": "invalid_parameter"}, "refused"),
        (500, {"ok": False, "error": "Oops", "code": "internal_error"}, "unreachable"),
    ],
)
async def test_api_errors_map_to_the_closed_typed_failures(taizen, status, body, kind) -> None:
    response = httpx.Response(status, json=body)
    result = await taizen.fetch(FakeTaizen(response).ctx(), CONFIG)
    assert isinstance(result, TypedFailure)
    assert result.kind == kind


async def test_a_malformed_answer_is_a_parse_failure(taizen) -> None:
    for response in (
        httpx.Response(200, content=b"not json"),
        httpx.Response(200, json={"ok": False, "code": "not_found"}),
        httpx.Response(200, json={"ok": True, "data": []}),
        httpx.Response(200, json={"ok": True, "data": {**CAPTURE["data"], "title": {}}}),
    ):
        result = await taizen.fetch(FakeTaizen(response).ctx(), CONFIG)
        assert isinstance(result, TypedFailure)
        assert result.kind == "parse_error", response.content


async def test_config_is_validated_before_any_request(taizen) -> None:
    for config in (
        {},
        {"anilist_id": 0},
        {"anilist_id": True},
        {"anilist_id": "195516"},
        {"anilist_id": 195516, "artwork": 25},
        {"anilist_id": 195516, "stills": 13},
        {"anilist_id": 195516, "stills": True},
    ):
        web = FakeTaizen()
        result = await taizen.fetch(web.ctx(), config)
        assert isinstance(result, TypedFailure)
        assert result.kind == "schema_violation"
        assert web.asked == []


async def test_artwork_fields_are_content_and_updated_at_is_volatile(taizen) -> None:
    first = item_of(await taizen.fetch(FakeTaizen().ctx(), CONFIG))["payload"]
    base = {**first}
    changed_updated = {**base, "updated_at": "2026-12-25T00:00:00+00:00"}
    assert content_hash(base) == content_hash(changed_updated)
    mutations = (
        (
            "artwork",
            [
                *base["artwork"][:-1],
                {**base["artwork"][-1], "url": "https://taizen.moe/i/art/99999"},
            ],
        ),
        (
            "clear_art",
            {**base["clear_art"], "url": "https://taizen.moe/i/a/195516/clearart?v=00000000"},
        ),
        ("art", {**base["art"], "url": "https://taizen.moe/i/a/195516/art?v=00000000"}),
        ("logo", {**base["logo"], "url": "https://taizen.moe/i/a/195516/logo?v=00000000"}),
    )
    for key, value in mutations:
        assert content_hash({**base, key: value}) != content_hash(base), key
