"""Plan-aware drawn renditions and the measured screen encoding policy.

The lister derives the exact `(src, width)` pairs a stored plan draws, with the reader's
retina request and the server's three-width ladder. The encoder measures every candidate
against an independent LANCZOS reference before choosing quality 70, 80, 85, 90 or a
lossless fallback; print masters are explicitly lossless and never the default.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Literal

from app.core.image_decode import decode_image
from app.core.picture_oracle import ImageMetrics, compare
from app.services.picture_store import snap_width

RenditionClass = Literal["photo", "text", "cutout"]
RETINA = 2


@dataclass(frozen=True)
class DrawnRendition:
    """One exact picture pair a plan draws, with the item that owns it when one is named."""

    src: str
    width: int
    item_id: str | None = None


@dataclass(frozen=True)
class QualityGate:
    ssim: float
    psnr: float
    edge: float


@dataclass(frozen=True)
class EncodePolicy:
    allow_q70: bool
    q70_gate: QualityGate | None
    floor: QualityGate
    bumps: tuple[int, ...]


@dataclass(frozen=True)
class EncodedRendition:
    body: bytes
    width: int
    height: int
    quality: int | None
    lossless: bool
    metrics: ImageMetrics | None
    choice: str


POLICIES: dict[str, EncodePolicy] = {
    "photo": EncodePolicy(
        allow_q70=True,
        q70_gate=QualityGate(ssim=0.97, psnr=38.0, edge=0.20),
        floor=QualityGate(ssim=0.96, psnr=0.0, edge=0.30),
        bumps=(85, 90),
    ),
    "text": EncodePolicy(
        allow_q70=False,
        q70_gate=None,
        floor=QualityGate(ssim=0.99, psnr=0.0, edge=0.15),
        bumps=(85, 90),
    ),
    "cutout": EncodePolicy(
        allow_q70=False,
        q70_gate=None,
        floor=QualityGate(ssim=0.0, psnr=0.0, edge=1.0),
        bumps=(85, 90),
    ),
}


def _picture_nodes(node: Any):
    if isinstance(node, Mapping):
        if (
            node.get("type") == "picture"
            and isinstance(node.get("src"), str)
            and node["src"].strip()
        ):
            yield node
        for value in node.values():
            yield from _picture_nodes(value)
    elif isinstance(node, list):
        for value in node:
            yield from _picture_nodes(value)


def drawn_renditions(*plans: Mapping[str, Any]) -> tuple[DrawnRendition, ...]:
    """Every unique `(src, width)` pair the plans draw, sorted by width then address."""
    found: dict[tuple[str, int], DrawnRendition] = {}
    for plan in plans:
        for node in _picture_nodes(plan):
            width_px = node.get("w_px")
            if isinstance(width_px, bool) or not isinstance(width_px, (int, float)):
                continue
            if width_px <= 0:
                continue
            src = node["src"].strip()
            width = snap_width(max(1, round(width_px * RETINA)))
            owner = node.get("picture_item_id") or node.get("item_id")
            item_id = owner if isinstance(owner, str) and owner else None
            key = (src, width)
            current = found.get(key)
            if current is None or (current.item_id is None and item_id is not None):
                found[key] = DrawnRendition(src=src, width=width, item_id=item_id)
    return tuple(sorted(found.values(), key=lambda one: (one.width, one.src)))


def edition_renditions(
    plans: Mapping[str, Mapping[str, Any]]
    | list[Mapping[str, Any]]
    | tuple[Mapping[str, Any], ...],
) -> tuple[DrawnRendition, ...]:
    """Every unique pair across a frame map or an explicit sequence of stored plans."""
    if isinstance(plans, Mapping):
        return drawn_renditions(*plans.values())
    return drawn_renditions(*plans)


def rendition_class_for(url: str | None) -> RenditionClass:
    """The measured class for one address; unmeasured addresses take the conservative text gate."""
    if not isinstance(url, str) or not url.strip():
        return "text"
    from app.services.picture_facts_store import PictureFactsStore

    try:
        stored = PictureFactsStore.at().read(url)
    except OSError:
        return "text"
    if stored is None:
        return "text"
    capacity = stored.facts.get("capacity")
    if isinstance(capacity, Mapping):
        baked = capacity.get("baked_text")
        if isinstance(baked, list) and baked:
            return "text"
    return "photo"


def _encode(image: Any, quality: int | None, *, lossless: bool = False) -> bytes:
    out = BytesIO()
    if lossless:
        image.save(out, format="WEBP", lossless=True, quality=100, method=4)
    else:
        image.save(out, format="WEBP", quality=quality, method=4)
    return out.getvalue()


def _decode(body: bytes) -> Any:
    with decode_image(body) as opened:
        opened.load()
        return opened.copy()


def _accepted(metrics: ImageMetrics, gate: QualityGate, alpha: bool) -> bool:
    if metrics.ssim < gate.ssim or metrics.psnr < gate.psnr or metrics.edge > gate.edge:
        return False
    return not alpha or metrics.alpha_mae == 0.0


def _resized_source(body: bytes, width: int) -> tuple[Any, bool]:
    from PIL import Image

    with decode_image(body) as opened:
        opened.load()
        source = opened.copy()
    alpha = "A" in source.getbands() or source.mode in ("LA", "PA")
    if source.mode not in ("RGB", "RGBA"):
        source = source.convert("RGBA" if "A" in source.getbands() else "RGB")
    if source.width > width:
        height = max(1, round(source.height * width / source.width))
        source = source.resize((width, height), Image.Resampling.LANCZOS)
    return source, alpha


def encode_rendition(
    body: bytes,
    width: int,
    *,
    rendition_class: RenditionClass = "photo",
    print_master: bool = False,
) -> EncodedRendition:
    """Encode one target width by the measured gate, or an explicit lossless master."""
    if width < 1:
        raise ValueError("a rendition width must be positive")
    reference, alpha = _resized_source(body, width)
    height = reference.height
    if print_master:
        packed = _encode(reference, None, lossless=True)
        return EncodedRendition(
            body=packed,
            width=reference.width,
            height=height,
            quality=None,
            lossless=True,
            metrics=None,
            choice="print_master",
        )
    chosen_class = "cutout" if alpha and rendition_class == "photo" else rendition_class
    policy = POLICIES[chosen_class]
    attempts: list[tuple[int | None, bool, str]] = []
    if policy.allow_q70 and policy.q70_gate is not None:
        attempts.append((70, False, "q70"))
    attempts.append((80, False, "q80"))
    for quality in policy.bumps:
        attempts.append((quality, False, f"q{quality}"))
    last: tuple[bytes, ImageMetrics, int, str] | None = None
    for quality, lossless, choice in attempts:
        gate = (
            policy.q70_gate
            if quality == 70 and choice == "q70" and policy.q70_gate is not None
            else policy.floor
        )
        packed = _encode(reference, quality, lossless=lossless)
        metrics = compare(reference, _decode(packed))
        if _accepted(metrics, gate, alpha):
            return EncodedRendition(
                body=packed,
                width=reference.width,
                height=height,
                quality=quality,
                lossless=lossless,
                metrics=metrics,
                choice=choice,
            )
        if quality is not None:
            last = (packed, metrics, quality, choice)
    if alpha or last is None:
        packed = _encode(reference, None, lossless=True)
        metrics = compare(reference, _decode(packed))
        return EncodedRendition(
            body=packed,
            width=reference.width,
            height=height,
            quality=None,
            lossless=True,
            metrics=metrics,
            choice="lossless_fallback",
        )
    packed, metrics, quality, choice = last
    return EncodedRendition(
        body=packed,
        width=reference.width,
        height=height,
        quality=quality,
        lossless=False,
        metrics=metrics,
        choice=f"{choice}_gate_miss",
    )


def screen_rendition(body: bytes, width: int, url: str | None = None) -> bytes:
    """The screen rendition the picture route caches, gated by measured class and alpha."""
    rendition_class = rendition_class_for(url)
    return encode_rendition(body, width, rendition_class=rendition_class).body


__all__ = [
    "POLICIES",
    "RETINA",
    "DrawnRendition",
    "EncodePolicy",
    "EncodedRendition",
    "QualityGate",
    "RenditionClass",
    "drawn_renditions",
    "edition_renditions",
    "encode_rendition",
    "rendition_class_for",
    "screen_rendition",
]
