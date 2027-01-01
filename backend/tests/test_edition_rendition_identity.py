"""Edition-bound picture renditions: stored readable bytes and honest fallback."""

from __future__ import annotations

import copy
import hashlib
import io
import uuid
from typing import Any, cast

import pytest
from PIL import Image
from pydantic import ValidationError

from app.curated.contracts.page_plan_parts import PictureRendition
from app.services import edition_pictures, picture_sources, pictures, replay_materials
from app.services.artifact_contract import ManifestInvalid
from app.services.derived_pictures import Store
from app.services.picture_bytes_store import PictureBytesStore, remember_facts

URL = "https://example.test/photo.jpg"
EDITION = "00000000-0000-4000-8000-000000000123"
EDITION_ID = uuid.UUID(EDITION)


def _digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _png(width: int = 1200, height: int = 750) -> bytes:
    image = Image.linear_gradient("L").resize((width, height)).convert("RGB")
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def _primitive(
    *,
    url: str = URL,
    box: tuple[int, int] = (200, 125),
    credit: str | None = "Photo: Ana Ruiz",
    scale: dict[str, Any] | None = None,
    rendition: dict[str, Any] | None = None,
) -> dict[str, Any]:
    primitive: dict[str, object] = {
        "type": "picture",
        "role": "picture",
        "x_px": 0,
        "y_px": 0,
        "w_px": box[0],
        "h_px": box[1],
        "src": url,
        "alt": "A photograph",
        "credit": credit,
        "picture_item_id": "i1",
        "picture_scale": scale
        or {"basis": "unstated", "fit": "cover", "role": "detail", "reasons": []},
    }
    if rendition is not None:
        primitive["picture_rendition"] = rendition
    return primitive


def _plan(primitive: dict[str, Any]) -> dict[str, Any]:
    return {
        "edition_id": EDITION,
        "frame_id": "a4",
        "pages": [{"n": 1, "primitives": [primitive]}],
    }


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    return tmp_path


def _bound_primitive(plans: dict[str, dict[str, object]]) -> dict[str, Any]:
    frame = cast("dict[str, Any]", plans["a4"])
    pages = cast("list[Any]", frame["pages"])
    primitives = cast("list[Any]", cast("dict[str, Any]", pages[0])["primitives"])
    return cast("dict[str, Any]", primitives[0])


async def test_stored_origin_becomes_a_recompressed_edition_rendition() -> None:
    original = _png()
    remember_facts({"capacity": {"px_w": 1200, "px_h": 750}}, URL, original)
    plans, rows = await edition_pictures.bind_plans(
        edition_id=EDITION, page_plans={"a4": _plan(_primitive())}
    )
    assert len(rows) == 1
    row = rows[0]
    rendered = cast("bytes", row["bytes"])
    assert row["edition_id"] == EDITION_ID
    assert row["source_url"] == URL
    assert row["credit"] == "Photo: Ana Ruiz"
    assert row["transform"] == "rendition-v1"
    assert row["source_transform"] is None
    assert row["source_digest"] == _digest(original)
    assert row["input_digest"] == _digest(original)
    assert row["media_type"] == "image/webp"
    assert row["digest"] == _digest(rendered)
    assert rendered != original
    with Image.open(io.BytesIO(rendered)) as image:
        assert image.format == "WEBP"
        assert image.size == (480, 300)
    assert (row["width_px"], row["height_px"]) == (480, 300)

    primitive = _bound_primitive(plans)
    stated = primitive["picture_rendition"]
    assert stated["state"] == "stored"
    assert stated["digest"] == row["digest"]
    assert stated["source_digest"] == row["source_digest"]
    assert stated["transform"] == "rendition-v1"
    assert stated["media_type"] == "image/webp"
    assert stated["stored_px"] == [480, 300]
    reasons = primitive["picture_scale"]["reasons"]
    stored = [one for one in reasons if one["code"] == "art.rendition.stored"]
    assert len(stored) == 1
    assert stored[0]["params"]["digest"] == row["digest"]
    assert stored[0]["params"]["px"] == "480x300"


async def test_narrow_source_is_not_enlarged_into_the_edition_rendition() -> None:
    original = _png(200, 133)
    remember_facts({"capacity": {"px_w": 200, "px_h": 133}}, URL, original)
    plans, rows = await edition_pictures.bind_plans(
        edition_id=EDITION,
        page_plans={"a4": _plan(_primitive(box=(300, 200)))},
    )
    assert len(rows) == 1
    assert rows[0]["digest"] == _digest(pictures.resize(original, 480))
    assert (rows[0]["width_px"], rows[0]["height_px"]) == (200, 133)
    assert _bound_primitive(plans)["picture_rendition"]["stored_px"] == [200, 133]


async def test_unmeasured_picture_without_held_bytes_keeps_its_legacy_plan() -> None:
    original = _plan(_primitive())
    plans, rows = await edition_pictures.bind_plans(edition_id=EDITION, page_plans={"a4": original})
    assert rows == ()
    assert plans == {"a4": original}


async def test_measured_picture_without_held_bytes_falls_back_without_a_fetch(
    monkeypatch,
) -> None:
    original = _png()
    remember_facts({"capacity": {"px_w": 1200, "px_h": 750}}, URL, original)
    PictureBytesStore.at().path(URL).unlink()

    async def forbidden(url: str) -> bytes:
        raise AssertionError("publishing a rendition must not fetch the source")

    monkeypatch.setattr(picture_sources, "_fetch", forbidden)
    plans, rows = await edition_pictures.bind_plans(
        edition_id=EDITION, page_plans={"a4": _plan(_primitive())}
    )
    assert rows == ()
    primitive = _bound_primitive(plans)
    stated = primitive["picture_rendition"]
    assert stated["state"] == "missing"
    assert stated["digest"] is None
    reasons = [
        one
        for one in primitive["picture_scale"]["reasons"]
        if one["code"] == "art.rendition.missing"
    ]
    assert reasons == [
        {"kind": "art", "code": "art.rendition.missing", "params": {"cause": "source_unavailable"}}
    ]


async def test_undecodable_bytes_are_an_explicit_missing_state(monkeypatch) -> None:
    PictureBytesStore.at().write(URL, b"not an image")

    async def forbidden(url: str) -> bytes:
        raise AssertionError("publishing a rendition must not fetch the source")

    monkeypatch.setattr(picture_sources, "_fetch", forbidden)
    plans, rows = await edition_pictures.bind_plans(
        edition_id=EDITION, page_plans={"a4": _plan(_primitive())}
    )
    assert rows == ()
    stated = _bound_primitive(plans)["picture_rendition"]
    assert stated["state"] == "missing"
    reason = [
        one
        for one in _bound_primitive(plans)["picture_scale"]["reasons"]
        if one["code"] == "art.rendition.missing"
    ]
    assert reason[0]["params"]["cause"] == "not_decodable"


async def test_an_oversized_rendition_is_refused_not_stored(monkeypatch) -> None:
    original = _png()
    remember_facts({"capacity": {"px_w": 1200, "px_h": 750}}, URL, original)
    monkeypatch.setattr(edition_pictures, "MAX_RENDITION_BYTES", 16)
    plans, rows = await edition_pictures.bind_plans(
        edition_id=EDITION, page_plans={"a4": _plan(_primitive())}
    )
    assert rows == ()
    primitive = _bound_primitive(plans)
    assert primitive["picture_rendition"]["state"] == "missing"
    reason = [
        one
        for one in primitive["picture_scale"]["reasons"]
        if one["code"] == "art.rendition.missing"
    ]
    assert reason[0]["params"]["cause"] == "too_large"


async def test_an_enlarged_plan_recompresses_its_named_plate_not_the_original() -> None:
    original = _png(800, 500)
    plate = _png(1200, 750)
    source_digest = _digest(original)
    plate_record = Store.at().store(
        source_digest, "enlarge-v3", plate, fact={"model": "realesr-general-x4v3"}
    )
    scale = {
        "basis": "css_px",
        "fit": "cover",
        "native_px": [1200, 750],
        "factor": 0.5,
        "px_source": "enlarged",
        "enlarged_from": [800, 500],
        "enlarged_model": "realesr-general-x4v3",
        "enlarged_sharpness": 0.41,
        "enlarged_transform": "enlarge-v3",
        "source_digest": source_digest,
        "artifact_digest": plate_record.artifact_digest,
        "reasons": [],
    }
    plans, rows = await edition_pictures.bind_plans(
        edition_id=EDITION, page_plans={"a4": _plan(_primitive(scale=scale))}
    )
    assert len(rows) == 1
    row = rows[0]
    assert row["source_digest"] == source_digest
    assert row["input_digest"] == plate_record.artifact_digest
    assert row["source_transform"] == "enlarge-v3"
    assert row["bytes"] != plate
    assert (row["width_px"], row["height_px"]) == (480, 300)
    stated = _bound_primitive(plans)["picture_rendition"]
    assert stated["state"] == "stored"
    assert stated["source_digest"] == source_digest


async def test_a_missing_enlarged_plate_is_not_replaced_by_the_original() -> None:
    original = _png(800, 500)
    remember_facts({"capacity": {"px_w": 800, "px_h": 500}}, URL, original)
    scale = {
        "basis": "css_px",
        "fit": "cover",
        "native_px": [1200, 750],
        "factor": 0.5,
        "px_source": "enlarged",
        "enlarged_from": [800, 500],
        "enlarged_transform": "enlarge-v3",
        "source_digest": _digest(original),
        "artifact_digest": "a" * 64,
        "reasons": [],
    }
    plans, rows = await edition_pictures.bind_plans(
        edition_id=EDITION, page_plans={"a4": _plan(_primitive(scale=scale))}
    )
    assert rows == ()
    primitive = _bound_primitive(plans)
    assert primitive["picture_rendition"]["state"] == "missing"
    reason = [
        one
        for one in primitive["picture_scale"]["reasons"]
        if one["code"] == "art.rendition.missing"
    ]
    assert reason[0]["params"]["cause"] == "derived_unavailable"


async def test_rendition_bindings_and_shared_attach_reproduce_stored_and_missing_plans() -> None:
    original = _plan(_primitive())
    source = _png()
    remember_facts({"capacity": {"px_w": 1200, "px_h": 750}}, URL, source)
    stored_plans, stored_rows = await edition_pictures.bind_plans(
        edition_id=EDITION, page_plans={"a4": original}
    )
    bindings = edition_pictures.rendition_bindings(stored_plans, stored_rows)
    assert bindings is not None and len(bindings) == 1
    binding = bindings[0]
    row = stored_rows[0]
    assert binding.address_sha256 == hashlib.sha256(URL.encode("utf-8")).hexdigest()
    assert binding.state == "stored"
    assert binding.digest == row["digest"]
    assert binding.source_digest == row["source_digest"]
    assert binding.input_digest == row["input_digest"]
    assert binding.transform == row["transform"] == "rendition-v1"
    assert binding.media_type == row["media_type"] == "image/webp"
    assert binding.stored_px == (row["width_px"], row["height_px"])
    assert binding.bytes == len(cast("bytes", row["bytes"]))
    replay_plans = copy.deepcopy({"a4": original})
    replay_materials.attach_recipe_renditions(replay_plans, bindings)
    assert replay_plans == stored_plans
    assert edition_pictures.rendition_bindings({"a4": original}, ()) is None
    assert not hasattr(replay_materials, "attach_renditions")

    PictureBytesStore.at().path(URL).unlink()
    missing_plans, missing_rows = await edition_pictures.bind_plans(
        edition_id=EDITION, page_plans={"a4": original}
    )
    assert missing_rows == ()
    missing_bindings = edition_pictures.rendition_bindings(missing_plans, missing_rows)
    assert missing_bindings is not None and len(missing_bindings) == 1
    missing_binding = missing_bindings[0]
    assert missing_binding.state == "missing"
    assert missing_binding.cause == "source_unavailable"
    assert missing_binding.source_digest == _digest(source)
    missing_replay = copy.deepcopy({"a4": original})
    replay_materials.attach_recipe_renditions(missing_replay, missing_bindings)
    assert missing_replay == missing_plans


async def test_rendition_bindings_reject_a_conflicting_locator_and_skip_unbound_plans() -> None:
    original = _plan(_primitive())
    remember_facts({"capacity": {"px_w": 1200, "px_h": 750}}, URL, _png())
    plans, rows = await edition_pictures.bind_plans(edition_id=EDITION, page_plans={"a4": original})
    conflict = copy.deepcopy(plans)
    primitive = _bound_primitive(conflict)
    duplicate = copy.deepcopy(primitive)
    duplicate["picture_rendition"] = {
        **cast("dict[str, Any]", primitive["picture_rendition"]),
        "state": "missing",
        "digest": None,
        "transform": None,
        "media_type": None,
        "stored_px": None,
    }
    pages = cast("list[Any]", conflict["a4"]["pages"])
    cast("list[Any]", pages[0]["primitives"]).append(duplicate)
    with pytest.raises(ManifestInvalid) as raised:
        edition_pictures.rendition_bindings(conflict, rows)
    assert raised.value.failure == "pictures_mismatch"
    assert edition_pictures.rendition_bindings({"a4": original}, ()) is None


def test_stored_rendition_contract_requires_its_identity_and_src() -> None:
    good = PictureRendition(
        w_px=480,
        h_px=300,
        box_px=(480, 300),
        state="stored",
        digest="a" * 64,
        source_digest="b" * 64,
        transform="rendition-v1",
        media_type="image/webp",
        stored_px=(480, 300),
    )
    assert good.state == "stored"
    for bad in (
        {"state": "stored", "digest": "a" * 64},
        {"state": "stored", "digest": "a" * 64, "source_digest": "b" * 64},
        {"state": "missing", "digest": "a" * 64},
    ):
        with pytest.raises(ValidationError):
            PictureRendition.model_validate({"w_px": 480, "h_px": 300, "box_px": [480, 300], **bad})


def test_rendition_name_digest_is_strict() -> None:
    digest = "b" * 64
    assert edition_pictures.digest_of(f"{digest}.webp") == digest
    assert edition_pictures.digest_of(digest) == digest
    for name in ("../x.webp", f"{digest}.png", f"/{digest}.webp", f"sha256:{digest}"):
        with pytest.raises(edition_pictures.EditionPictureUnavailable):
            edition_pictures.digest_of(name)
