"""The supplied-alpha cut-out offer: packed, measured, refused, and served like any other plate.

The offer is the same `PictureCutout` record with `origin="supplied"`, a pack asset pinned by
digest and licence, and the source picture's own content digest. The producer measures its hold
with the matte's arithmetic, stores the canonical plate in the existing digest-addressed store,
and states the same subject facts the computed path states. A broken pin refuses loudly and
never borrows a model or a stale plate.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import shutil
import uuid
from pathlib import Path
from typing import Any, Literal

import pytest
from PIL import Image, ImageDraw, ImageFilter
from pydantic import ValidationError

from app.core import matte
from app.curated.contracts.pack import PackAsset, PackCutout
from app.curated.contracts.page_draw import ClipRow
from app.curated.contracts.picture_cutout import PictureCutout, PictureCutoutAsset, supplied_model
from app.curated.contracts.picture_facts import PictureFacts
from app.curated.flow.draw import clip_of
from app.curated.style_packs import PACKS
from app.curated.styles import load_style
from app.services import cutouts, picture_passes
from app.services.cutout_store import CutoutStore, provenance
from app.services.picture_budgets import MatteBudget, SubjectBudget
from app.services.picture_decode import measure_body
from app.services.picture_passes import DecodePasses
from app.services.supplied_cutout import SuppliedCutout, bindings_for_pack

COVER = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx195516-MJpUZlOberqH.jpg"
OTHER = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx7-other.jpg"
FRAME = (80, 60)


@pytest.fixture(autouse=True)
def _store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    monkeypatch.setenv("MATTE_MODEL_DIR", str(tmp_path / "models"))
    monkeypatch.setattr(
        matte,
        "attempt_of",
        lambda *_a, **_k: pytest.fail("a supplied cut-out must not run a model"),
    )
    monkeypatch.setattr(
        matte,
        "matte_of",
        lambda *_a, **_k: pytest.fail("a supplied cut-out must not run a model"),
    )


def _source_png(width: int = FRAME[0], height: int = FRAME[1]) -> bytes:
    image = Image.new("RGB", (width, height), (30, 60, 90))
    draw = ImageDraw.Draw(image)
    draw.rectangle((8, 6, width - 9, height - 7), fill=(200, 120, 40))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _alpha_png(*, size: tuple[int, int] = FRAME, soft: bool = False, mode: str = "RGBA") -> bytes:
    width, height = size
    alpha = Image.new("L", size, 0)
    draw = ImageDraw.Draw(alpha)
    draw.ellipse((width * 0.15, height * 0.1, width * 0.85, height * 0.9), fill=255)
    if soft:
        alpha = alpha.filter(ImageFilter.GaussianBlur(4))
    if mode == "L":
        image = alpha
    else:
        base = Image.new("RGBA", size, (255, 255, 255, 0))
        base.putalpha(alpha)
        image = base
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _record(
    body: bytes,
    *,
    content_hash: str | None = None,
    url: str = COVER,
    frame: tuple[int, int] = FRAME,
) -> dict[str, Any]:
    return {
        "url": url,
        "kind": "illustration",
        "picture_facts": {
            "capacity": {"px_w": frame[0], "px_h": frame[1]},
            "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
            "content_hash": _sha(body) if content_hash is None else content_hash,
        },
    }


def _binding(
    tmp_path: Path,
    alpha: bytes,
    *,
    source_digest: str,
    frame: tuple[int, int] = FRAME,
    licence: str = "CC-BY-4.0",
    kind: Literal["portrait", "object", "general"] = "object",
) -> SuppliedCutout:
    pack = tmp_path / "pack"
    (pack / "cutouts").mkdir(parents=True, exist_ok=True)
    (pack / "cutouts" / "alpha.png").write_bytes(alpha)
    asset = PackAsset(
        path="cutouts/alpha.png",
        sha256=_sha(alpha),
        licence=licence,
        cutout=PackCutout(
            source_digest=source_digest,
            frame_px=frame,
            kind=kind,
        ),
    )
    return SuppliedCutout(pack_dir=pack, asset=asset)


def _passes(binding: SuppliedCutout | None = None) -> DecodePasses:
    return DecodePasses(
        supplied=(binding,) if binding is not None else (),
        subject=SubjectBudget(max_reads=0),
        matte=MatteBudget(max_per_row=0),
        cutouts=False,
        enlarge=False,
    )


def _tamper_asset(binding: SuppliedCutout, body: bytes) -> SuppliedCutout:
    (binding.pack_dir / binding.asset.path).write_bytes(body)
    return binding


def test_the_offer_defaults_to_computed_and_names_supplied_provenance() -> None:
    computed = PictureCutout.model_validate(
        {
            "url": "/cutouts/" + "0" * 64 + ".webp",
            "model": "birefnet-portrait",
            "kind": "portrait",
            "px_w": 2040,
            "px_h": 1372,
            "holds_px": 2040,
        }
    )
    assert computed.origin == "computed"
    assert computed.asset is None and computed.source_digest is None
    asset = PictureCutoutAsset(path="cutouts/alpha.png", sha256="a" * 64, licence="CC-BY-4.0")
    supplied = PictureCutout(
        url="/cutouts/" + "b" * 64 + ".webp",
        model=supplied_model(asset),
        kind="object",
        px_w=80,
        px_h=60,
        holds_px=80,
        origin="supplied",
        asset=asset,
        source_digest="c" * 64,
    )
    assert supplied.origin == "supplied"
    assert supplied.asset == asset
    assert supplied.source_digest == "c" * 64
    with pytest.raises(ValidationError, match="asset identity"):
        PictureCutout(
            url="/cutouts/" + "b" * 64 + ".webp",
            model="pretend-model",
            kind="object",
            px_w=80,
            px_h=60,
            origin="supplied",
            asset=asset,
            source_digest="c" * 64,
        )
    with pytest.raises(ValidationError, match="asset"):
        PictureCutout(
            url="/cutouts/" + "b" * 64 + ".webp",
            model="supplied:x",
            px_w=80,
            px_h=60,
            origin="supplied",
            source_digest="c" * 64,
        )
    with pytest.raises(ValidationError, match="wider"):
        PictureCutout(
            url="/cutouts/" + "b" * 64 + ".webp",
            model="birefnet-portrait",
            px_w=80,
            px_h=60,
            holds_px=81,
        )
    with pytest.raises(ValidationError, match="supplied asset"):
        PictureCutout(
            url="/cutouts/" + "b" * 64 + ".webp",
            model="birefnet-portrait",
            px_w=80,
            px_h=60,
            asset=asset,
        )


def test_a_supplied_alpha_states_an_offer_measures_its_hold_and_stores_a_provenanced_plate(
    tmp_path: Path,
) -> None:
    body = _source_png()
    alpha = _alpha_png(soft=True)
    binding = _binding(tmp_path, alpha, source_digest=_sha(body))
    record = _record(body)

    picture_passes._state_cutout(record, body, _passes(binding))

    facts = record["picture_facts"]
    offer = PictureCutout.model_validate(facts["cutout"])
    assert offer.origin == "supplied"
    assert offer.model == supplied_model(
        PictureCutoutAsset(
            path=binding.asset.path, sha256=binding.asset.sha256, licence="CC-BY-4.0"
        )
    )
    assert offer.asset is not None and offer.asset.licence == "CC-BY-4.0"
    assert offer.source_digest == _sha(body)
    assert offer.alignment == "same_frame"
    assert (offer.px_w, offer.px_h) == FRAME
    assert offer.holds_px is not None and 0 < offer.holds_px <= offer.px_w
    assert facts["capacity"]["subject"]["source"] == "subject.mask.matte"
    assert "cutout_absent" not in facts

    key = matte.digest(offer.model, body)
    assert offer.url == f"/cutouts/{key}.webp"
    stored = CutoutStore.at().read(key)
    assert stored is not None
    plate_bytes, sidecar = stored
    record_fact = provenance(sidecar)
    assert record_fact is not None and record_fact.states(key)
    assert record_fact.model == offer.model
    assert record_fact.content_digest == _sha(body)
    assert record_fact.sources == (COVER,)
    plate = Image.open(io.BytesIO(plate_bytes)).convert("RGBA")
    assert plate.size == FRAME
    source = Image.open(io.BytesIO(body)).convert("RGB")
    alpha_image = Image.open(io.BytesIO(alpha)).convert("RGBA").getchannel("A")
    assert plate.getchannel("A").tobytes() == alpha_image.tobytes()
    plate_pixel = plate.getpixel((40, 30))
    source_pixel = source.getpixel((40, 30))
    assert isinstance(plate_pixel, tuple) and isinstance(source_pixel, tuple)
    assert plate_pixel[:3] == source_pixel


def test_a_crisp_alpha_holds_wider_than_a_soft_one_and_never_above_its_pixels(
    tmp_path: Path,
) -> None:
    body = _source_png()
    crisp = _binding(tmp_path / "crisp", _alpha_png(), source_digest=_sha(body))
    soft = _binding(tmp_path / "soft", _alpha_png(soft=True), source_digest=_sha(body))
    crisp_record = _record(body)
    soft_record = _record(body)
    picture_passes._state_cutout(crisp_record, body, _passes(crisp))
    picture_passes._state_cutout(soft_record, body, _passes(soft))
    crisp_offer = PictureCutout.model_validate(crisp_record["picture_facts"]["cutout"])
    soft_offer = PictureCutout.model_validate(soft_record["picture_facts"]["cutout"])
    assert crisp_offer.holds_px is not None and crisp_offer.holds_px == crisp_offer.px_w
    assert soft_offer.holds_px is not None
    assert 0 < soft_offer.holds_px < crisp_offer.holds_px
    assert soft_offer.holds_px <= soft_offer.px_w


def test_a_grayscale_mask_becomes_the_same_canonical_plate_and_is_deterministic(
    tmp_path: Path,
) -> None:
    body = _source_png()
    mask = _alpha_png(mode="L")
    binding = _binding(tmp_path, mask, source_digest=_sha(body))
    first = _record(body)
    second = _record(body)
    picture_passes._state_cutout(first, body, _passes(binding))
    picture_passes._state_cutout(second, body, _passes(binding))
    assert first["picture_facts"]["cutout"] == second["picture_facts"]["cutout"]
    key = matte.digest(first["picture_facts"]["cutout"]["model"], body)
    stored = CutoutStore.at().read(key)
    assert stored is not None
    plate = Image.open(io.BytesIO(stored[0])).convert("RGBA")
    expected = Image.open(io.BytesIO(mask)).convert("L")
    assert plate.getchannel("A").tobytes() == expected.tobytes()


def test_the_decode_path_applies_supplied_alpha_without_a_model_and_keeps_its_content_hash(
    tmp_path: Path,
) -> None:
    body = _source_png()
    binding = _binding(tmp_path, _alpha_png(), source_digest=_sha(body))
    picture: dict[str, Any] = {"url": COVER, "kind": "illustration"}
    measured, done = measure_body(picture, body, url=COVER, passes=_passes(binding))
    assert done
    facts = measured["picture_facts"]
    offer = PictureCutout.model_validate(facts["cutout"])
    assert offer.origin == "supplied"
    assert facts["content_hash"] == _sha(body)
    assert "cutout_absent" not in facts


def test_a_model_row_stays_optional_when_no_supplied_asset_matches(
    tmp_path: Path,
) -> None:
    body = _source_png()
    binding = _binding(tmp_path, _alpha_png(), source_digest="0" * 64)
    record = _record(body)
    passes = DecodePasses(
        supplied=(binding,),
        subject=SubjectBudget(max_reads=0),
        matte=MatteBudget(max_per_row=0),
        cutouts=True,
        enlarge=False,
    )
    picture_passes._state_cutout(record, body, passes)
    facts = record["picture_facts"]
    assert "cutout" not in facts
    assert facts["cutout_absent"] == "small_size"


def test_a_missing_or_mismatched_or_corrupt_or_misaligned_alpha_refuses_explicitly(
    tmp_path: Path,
) -> None:
    body = _source_png()
    digest = _sha(body)

    missing_binding = _binding(tmp_path / "missing", _alpha_png(), source_digest=digest)
    (missing_binding.pack_dir / missing_binding.asset.path).unlink()
    missing = _record(body)
    picture_passes._state_cutout(missing, body, _passes(missing_binding))
    assert missing["picture_facts"]["cutout_absent"] == "asset_missing"

    tampered_binding = _binding(tmp_path / "tampered", _alpha_png(), source_digest=digest)
    _tamper_asset(tampered_binding, _alpha_png(soft=True))
    tampered = _record(body)
    picture_passes._state_cutout(tampered, body, _passes(tampered_binding))
    assert tampered["picture_facts"]["cutout_absent"] == "provenance_inconsistent"

    corrupt_binding = _binding(tmp_path / "corrupt", b"not an image", source_digest=digest)
    corrupt = _record(body)
    picture_passes._state_cutout(corrupt, body, _passes(corrupt_binding))
    assert corrupt["picture_facts"]["cutout_absent"] == "provenance_inconsistent"

    wrong_source_binding = _binding(tmp_path / "wrong-source", _alpha_png(), source_digest="c" * 64)
    wrong_source = _record(body, content_hash="c" * 64)
    picture_passes._state_cutout(wrong_source, body, _passes(wrong_source_binding))
    assert wrong_source["picture_facts"]["cutout_absent"] == "provenance_inconsistent"

    misaligned_binding = _binding(
        tmp_path / "misaligned", _alpha_png(size=(60, 60)), source_digest=digest, frame=(60, 60)
    )
    misaligned = _record(body)
    picture_passes._state_cutout(misaligned, body, _passes(misaligned_binding))
    assert misaligned["picture_facts"]["cutout_absent"] == "alignment_mismatch"

    blank = Image.new("L", FRAME, 0)
    buffer = io.BytesIO()
    blank.save(buffer, format="PNG")
    invisible_binding = _binding(tmp_path / "blank", buffer.getvalue(), source_digest=digest)
    invisible = _record(body)
    picture_passes._state_cutout(invisible, body, _passes(invisible_binding))
    assert invisible["picture_facts"]["cutout_absent"] == "no_subject"


def test_the_clip_resolves_a_supplied_offer_and_states_its_refusal(
    tmp_path: Path,
) -> None:
    body = _source_png()
    binding = _binding(tmp_path, _alpha_png(soft=True), source_digest=_sha(body))
    record = _record(body)
    picture_passes._state_cutout(record, body, _passes(binding))
    facts = record["picture_facts"]
    offer = PictureCutout.model_validate(facts["cutout"])
    stored = PictureFacts.model_validate(facts)
    assert stored.cutout is not None and stored.cutout.origin == "supplied"
    from app.curated.facts.pictures import sized

    picture = sized(
        url=COVER,
        width=FRAME[0],
        height=FRAME[1],
        picture_facts=facts,
    )
    assert picture is not None
    style = load_style()
    clip, reason = clip_of(ClipRow(by="cutout"), picture, (offer.holds_px or 1) - 1, style)
    assert reason is None and clip is not None
    assert clip.cutout_src == offer.url
    assert clip.cutout_model == offer.model
    assert clip.holds_px == offer.holds_px

    refused_clip, refused = clip_of(ClipRow(by="cutout"), picture, (offer.holds_px or 0) + 1, style)
    assert refused_clip is None and refused is not None
    assert refused.code == "clip.mask_too_small"
    assert refused.params == {
        "holds_px": offer.holds_px,
        "need_px": (offer.holds_px or 0) + 1,
        "clip": "cutout",
    }


def test_a_refused_supplied_alpha_is_named_in_the_clip_refusal(tmp_path: Path) -> None:
    from app.curated.facts.pictures import sized

    facts = {
        "capacity": {"px_w": 80, "px_h": 60},
        "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
        "content_hash": _sha(_source_png()),
        "cutout_absent": "alignment_mismatch",
    }
    picture = sized(url=COVER, width=80, height=60, picture_facts=facts)
    assert picture is not None
    clip, reason = clip_of(ClipRow(by="cutout"), picture, 40, load_style())
    assert clip is None and reason is not None
    assert reason.code == "clip.unavailable"
    assert reason.params == {"by": "cutout", "cause": "alignment_mismatch", "need_px": 40}


def test_the_route_serves_a_supplied_plate_only_to_its_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = _source_png()
    binding = _binding(tmp_path, _alpha_png(), source_digest=_sha(body))
    record = _record(body)
    picture_passes._state_cutout(record, body, _passes(binding))
    offer = PictureCutout.model_validate(record["picture_facts"]["cutout"])
    key = matte.digest(offer.model, body)
    owner_item = uuid.uuid4()
    other_item = uuid.uuid4()
    owner = uuid.uuid4()
    someone = uuid.uuid4()
    payloads = {
        (owner, owner_item): [{"image": {"url": COVER}}],
        (owner, other_item): [{"image": {"url": OTHER}}],
    }

    class FakeRepo:
        def __init__(self, _session: object, *, user_id: uuid.UUID) -> None:
            self.user = user_id

        async def payloads(self, *, item_id: uuid.UUID) -> list[dict[str, Any]]:
            return payloads.get((self.user, item_id), [])

    monkeypatch.setattr("app.repositories.pictures.PictureScopeRepo", FakeRepo)
    name = f"/cutouts/{key}.webp"
    served = asyncio.run(cutouts.served_for(None, user_id=owner, item_id=owner_item, name=name))
    stored = CutoutStore.at().read(key)
    assert stored is not None
    assert served == stored[0]
    for user_id, item_id in ((owner, other_item), (someone, owner_item)):
        with pytest.raises(cutouts.CutoutUnavailable):
            asyncio.run(cutouts.served_for(None, user_id=user_id, item_id=item_id, name=name))


def test_a_pack_manifest_exposes_its_supplied_cutout_assets(tmp_path: Path) -> None:
    pack = tmp_path / "essays_alpha"
    shutil.copytree(PACKS / "essays", pack)
    manifest = json.loads((pack / "pack.json").read_text())
    alpha = _alpha_png()
    (pack / "cutouts").mkdir()
    (pack / "cutouts" / "alpha.png").write_bytes(alpha)
    manifest["assets"] = [
        {
            "path": "cutouts/alpha.png",
            "sha256": _sha(alpha),
            "licence": "CC-BY-4.0",
            "cutout": {"source_digest": "d" * 64, "frame_px": list(FRAME), "kind": "object"},
        }
    ]
    (pack / "pack.json").write_text(json.dumps(manifest, indent=2) + "\n")
    bindings = bindings_for_pack(pack)
    assert len(bindings) == 1
    assert bindings[0].pack_dir == pack
    assert bindings[0].asset.path == "cutouts/alpha.png"
    assert bindings[0].asset.cutout is not None
    assert bindings[0].asset.cutout.source_digest == "d" * 64
