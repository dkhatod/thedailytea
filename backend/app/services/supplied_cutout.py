"""Supplied authorised alpha offers: pack-pinned, measured, stored beside computed plates.

A pack asset declares the source picture digest it belongs to, its same-frame pixels, and its
licence. Applying it states the same `PictureCutout` offer with `origin="supplied"`, measures the
hold with the matte arithmetic, and writes the canonical plate into the existing digest-addressed
cut-out store with the existing sidecar provenance. A broken pin refuses the stated closed word and
never borrows a model, a stale plate or another picture's asset.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.curated.contracts.pack import PackAsset, PackCutout
from app.curated.contracts.picture_cutout import (
    CutoutAbsent,
    PictureCutoutAsset,
    supplied_model,
)


@dataclass(frozen=True)
class SuppliedCutout:
    """One pack's pinned supplied alpha asset, ready to bind to a source picture."""

    pack_dir: Path
    asset: PackAsset

    def __post_init__(self) -> None:
        if self.asset.cutout is None:
            raise ValueError("a supplied cut-out binding needs an asset that declares its cutout")


@dataclass(frozen=True)
class SuppliedOutcome:
    """One supplied path's answer: the measured fact, or the closed reason it was refused."""

    fact: dict[str, Any] | None = None
    absent: CutoutAbsent | None = None


def bindings_for_pack(pack_dir: Path) -> tuple[SuppliedCutout, ...]:
    """Every supplied cut-out asset a pack manifest declares, in manifest order."""
    from app.curated.style_packs import read_pack

    manifest, _row_bytes, _rows = read_pack(pack_dir)
    return tuple(
        SuppliedCutout(pack_dir=pack_dir, asset=asset)
        for asset in manifest.assets
        if asset.cutout is not None
    )


def apply_supplied_cutout(
    picture: dict[str, Any], body: bytes, bindings: tuple[SuppliedCutout, ...]
) -> SuppliedOutcome | None:
    """Apply a matching supplied asset, or return `None` when none is declared for this source."""
    from app.core import matte
    from app.core.supplied_alpha import measure_supplied
    from app.services.cutout_store import CutoutStore, Provenance, provenance

    facts = picture.get("picture_facts")
    if not isinstance(facts, dict) or not bindings:
        return None
    content = matte.content_digest(body)
    stated = facts.get("content_hash")
    matches: list[tuple[SuppliedCutout, PackCutout]] = []
    for binding in bindings:
        claim = binding.asset.cutout
        if claim is not None and claim.source_digest in (content, stated):
            matches.append((binding, claim))
    if not matches:
        return None
    claims = {
        (
            one.pack_dir,
            one.asset.path,
            one.asset.sha256,
            one.asset.licence,
            claim.source_digest,
            claim.frame_px,
            claim.kind,
            claim.alignment,
        )
        for one, claim in matches
    }
    if len(claims) != 1:
        return SuppliedOutcome(absent="provenance_inconsistent")
    binding, claim = matches[0]
    url = picture.get("url")
    if not isinstance(url, str) or not url or not isinstance(stated, str) or stated != content:
        return SuppliedOutcome(absent="provenance_inconsistent")
    if claim.source_digest != content:
        return SuppliedOutcome(absent="provenance_inconsistent")
    path = binding.pack_dir / binding.asset.path
    if not path.is_file():
        return SuppliedOutcome(absent="asset_missing")
    try:
        asset_bytes = path.read_bytes()
    except OSError:
        return SuppliedOutcome(absent="asset_missing")
    if hashlib.sha256(asset_bytes).hexdigest() != binding.asset.sha256:
        return SuppliedOutcome(absent="provenance_inconsistent")
    if not binding.asset.licence.strip() or claim.alignment != "same_frame":
        return SuppliedOutcome(absent="provenance_inconsistent")
    asset = PictureCutoutAsset(
        path=binding.asset.path,
        sha256=binding.asset.sha256,
        licence=binding.asset.licence,
    )
    model = supplied_model(asset)
    measured, why = measure_supplied(
        body,
        asset_bytes,
        model=model,
        kind=claim.kind,
        cut=claim.kind,
        frame_px=claim.frame_px,
    )
    if measured is None:
        absent: CutoutAbsent = "provenance_inconsistent"
        if why == "alignment_mismatch":
            absent = "alignment_mismatch"
        elif why == "no_subject":
            absent = "no_subject"
        return SuppliedOutcome(absent=absent)
    key = matte.expected_digest(model, content)
    fact = _supplied_fact(measured, model, key, asset, content, url)
    store = CutoutStore.at()
    stored = store.read(key)
    if stored is None:
        store.write(key, measured.plate, fact)
        return SuppliedOutcome(fact=fact)
    plate, existing = stored
    record = provenance(existing)
    if (
        plate != measured.plate
        or record is None
        or not record.states(key)
        or record.model != model
        or record.content_digest != content
    ):
        return SuppliedOutcome(absent="provenance_inconsistent")
    sources = tuple(dict.fromkeys((*record.sources, url)))
    fact["provenance"] = Provenance(
        model=model,
        facts_version=matte.FACTS_VERSION,
        content_digest=content,
        sources=sources,
    ).as_fact()
    store.write_sidecar(key, fact)
    return SuppliedOutcome(fact=fact)


def _supplied_fact(
    measured: Any,
    model: str,
    key: str,
    asset: PictureCutoutAsset,
    content: str,
    url: str,
) -> dict[str, Any]:
    from app.core import matte
    from app.services.cutout_store import Provenance

    return {
        "provenance": Provenance(
            model=model,
            facts_version=matte.FACTS_VERSION,
            content_digest=content,
            sources=(url,),
        ).as_fact(),
        "cutout": {
            "url": f"/cutouts/{key}.webp",
            "model": model,
            "kind": measured.cut,
            "px_w": measured.px_w,
            "px_h": measured.px_h,
            "holds_px": measured.holds_px,
            "origin": "supplied",
            "asset": {
                "path": asset.path,
                "sha256": asset.sha256,
                "licence": asset.licence,
            },
            "source_digest": content,
            "alignment": "same_frame",
        },
        "subject": {
            "box": list(measured.box),
            "coverage": measured.coverage,
            "mask": measured.mask,
            "figures": [
                {"box": list(figure.box), "coverage": figure.coverage}
                for figure in measured.figures
            ],
            "count": len(measured.figures),
            "source": "subject.mask.matte",
        },
        "ramp_px": measured.ramp_px,
        "holds_px": measured.holds_px,
        "px": [measured.px_w, measured.px_h],
    }


__all__ = ["SuppliedCutout", "SuppliedOutcome", "apply_supplied_cutout", "bindings_for_pack"]
