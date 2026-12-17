"""Where a picture's figure can be cut, and how big that cut-out prints cleanly.

Why a fact and not a layout decision: the atelier's break-out, the cover's figure in front of the
masthead and every contour wrap begin with one question — *where is the subject, with an edge
clean at the size it prints*. The saliency pass (`core/subject_mask`) answers where; it cannot cut.
This pass answers the second question with a matting model, and it states three things a page can
negotiate with (ADR-0094 amendment 07):

- **The plate** — the cut-out itself: the picture's own pixels, with the old ground unmixed out of
  the soft edge (`decontaminate`), so no fringe of the ground survives the cut. Stored as
  lossless WebP, keyed by digest of what made it (`digest`), never inlined in a plan.
- **`holds_px`** — the largest print width at which the edge stays clean, MEASURED from the plate
  itself (`ramp_px`, `holds_px`), never the file's own width. A soft matte holds less than its
  pixels, and a page that clips a figure above the hold would print a halo; the offer says so and
  the page falls back to the uncut picture.
- **The subject** — the box, the coverage and the 32-column shape the crop rules already read,
  measured from this alpha at full resolution, so `facts.picture_keeps` gets a better box through
  the contract it already has (`subject_mask.boxed`, `subject_mask.compact`).

Everything a designer or an operator tunes is in `models/tools.json`: which model cuts which
material, the hold tolerance, the plate ceiling, the refine step, and what a run may spend. This
module measures; `services/picture_passes.py` spends and states.

The models are NOT in the tree (1.4 GB). `models/README.md` names each file, its address, its
checksum and its licence; a machine without one states `model_absent` and the paper prints the
whole picture, which is what it does today.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

from app.core.subject_mask import Box, Figure, boxed, compact

DEFAULT_MODEL_DIR = "~/.cache/thedailytea/models"


def model_dir() -> Path:
    """Where the model files live: outside git, overridable, shared by every worktree on a machine.

    Read per call, not at import: a test (or a deployment with models on another volume) points
    `MATTE_MODEL_DIR` at its own directory and nothing else moves.
    """
    return Path(os.environ.get("MATTE_MODEL_DIR") or DEFAULT_MODEL_DIR).expanduser()


#: The rows themselves: models, tolerances and run costs, as data. A measurement run may state its
#: own file (`MATTE_TOOLS`), so a corpus pass can spend what a night's budget would not.
TOOLS = Path(
    os.environ.get("MATTE_TOOLS") or Path(__file__).resolve().parent / "models" / "tools.json"
)

#: The plate's format. Lossless: a lossy alpha would fray every hair the model found.
PLATE_FORMAT = "WEBP"

#: The fact's own shape, in the key: a vocabulary change (FD1's `kind` set is `portrait|object|
#: general`, not the material's `photo|anime`) must re-measure a plate instead of serving the old
#: words under the same digest. Bump when the stored fact's fields or their values move.
FACTS_VERSION = "2"


@dataclass(frozen=True)
class MatteRow:
    """One tool row: the model that cuts one kind of material, and what it costs to run.

    `md5` and `licence` are provenance, not policy: `scripts/fetch_models.py` verifies the first
    and the README states the second. `peak_mb` is the resident cost measured on this machine, so
    a machine that cannot spare it states a lighter row for the same kind and runs the same code.
    """

    kind: str
    cut: str
    model: str
    file: str
    md5: str
    bytes: int
    licence: str
    url: str
    input_px: int
    mean: tuple[float, float, float]
    std: tuple[float, float, float]
    sigmoid: bool
    hosts: tuple[str, ...]
    picture_kinds: tuple[str, ...]
    min_px: int
    lead_px: int
    peak_mb: int
    max_per_run: int

    @property
    def path(self) -> Path:
        """The model file on this machine, whether or not it is here."""
        return model_dir() / self.file


@dataclass(frozen=True)
class MatteTools:
    """The matte block of the tools file: the tolerances, the ceilings and the rows."""

    hold_tolerance_px: float
    min_coverage: float
    plate_max_px: int
    refine: str
    refine_radius: int
    refine_eps: float
    peak_mb: int
    max_seconds: float
    lead_only: bool
    default_kind: str
    rows: tuple[MatteRow, ...] = field(default_factory=tuple)


@lru_cache(maxsize=1)
def tools() -> MatteTools:
    """The rows, read once per process. A missing or malformed file is a refusal, not a crash."""
    raw = json.loads(TOOLS.read_text())
    block = raw["matte"]
    refine = block.get("refine") or {}
    night = block.get("night") or {}
    return MatteTools(
        hold_tolerance_px=float(block["hold_tolerance_px"]),
        min_coverage=float(block["min_coverage"]),
        plate_max_px=int(block["plate_max_px"]),
        refine=str(refine.get("method") or "none"),
        refine_radius=int(refine.get("radius") or 2),
        refine_eps=float(refine.get("eps") or 0.01),
        peak_mb=int(night.get("peak_mb") or 12000),
        max_seconds=float(night.get("max_seconds") or 240),
        lead_only=bool(block.get("lead_only", True)),
        default_kind=str(block.get("default_kind") or "photo"),
        rows=tuple(
            MatteRow(
                kind=str(row["kind"]),
                cut=str(row.get("cut") or "general"),
                model=str(row["model"]),
                file=str(row["file"]),
                md5=str(row["md5"]),
                bytes=int(row["bytes"]),
                licence=str(row["licence"]),
                url=str(row["url"]),
                input_px=int(row["input_px"]),
                mean=tuple(row["mean"]),
                std=tuple(row["std"]),
                sigmoid=bool(row["sigmoid"]),
                hosts=tuple(row.get("hosts") or ()),
                picture_kinds=tuple(row.get("picture_kinds") or ()),
                min_px=int(row.get("min_px") or 1),
                lead_px=int(row.get("lead_px") or 640),
                peak_mb=int(row.get("peak_mb") or 12000),
                max_per_run=int(row.get("max_per_run") or 4),
            )
            for row in block["rows"]
        ),
    )


def kind_of(url: str | None, picture_kind: str | None) -> str:
    """Which material this picture is, by the source's own name for it, else the default kind.

    A row states the hosts whose art it cuts (`s4.anilist.co` is a cover, and an anime cover is
    drawn art, not a photograph) and the picture kinds a source may state. Neither is a guess
    about the pixels: a host is a name the source wrote, and a kind is a word an adapter stated.
    """
    chosen = tools()
    host = (urlsplit(url).netloc if isinstance(url, str) and url else "").casefold()
    for row in chosen.rows:
        for pattern in row.hosts:
            name = pattern.casefold()
            if host == name or host.endswith(f".{name}"):
                return row.kind
    if picture_kind:
        for row in chosen.rows:
            if picture_kind in row.picture_kinds:
                return row.kind
    return chosen.default_kind


def choice(
    *,
    url: str | None,
    picture_kind: str | None,
    width: int,
    peak_mb: int | None = None,
    lead: bool = True,
) -> tuple[MatteRow | None, str | None]:
    """The row that may cut this picture, or why none may: a closed set of five reasons.

    `lead` is the payload's own answer to "is this the item's lead picture": a cover or a feature
    is a lead and a body picture rarely prints big enough to need a cut-out, so with
    `lead_only` a row spends its budget only where a page could use the result.
    """
    chosen = tools()
    ceiling = chosen.peak_mb if peak_mb is None else peak_mb
    kind = kind_of(url, picture_kind)
    rows = [row for row in chosen.rows if row.kind == kind]
    if not rows:
        return None, "not_eligible"
    if chosen.lead_only and not lead:
        return None, "not_eligible"
    if width < min(row.min_px for row in rows):
        return None, "small_size"
    for row in rows:
        if row.peak_mb > ceiling or not row.path.is_file():
            continue
        return row, None
    # `over_budget` means a model that is actually here does not fit; when every
    # within-budget row's file is missing the honest absence is `model_absent`,
    # however heavy the heavier rows are.
    present_over = any(row.peak_mb > ceiling and row.path.is_file() for row in rows)
    return None, "over_budget" if present_over else "model_absent"


def content_digest(body: bytes) -> str:
    """The sha256 of the bytes a plate was cut from, as hex: the record's own form.

    A cut-out's sidecar states the source it read (`provenance.content_digest`), so the key can be
    re-derived by a server that no longer holds the bytes. `digest` and the verifier therefore
    share ONE formula (`expected_digest`) and differ only in how they carry the content hash.
    """
    return hashlib.sha256(body).hexdigest()


def expected_digest(model: str, content: str) -> str:
    """The key a plate cut from `content` by `model` has: the one formula, two callers.

    `content` is `content_digest(body)` as hex. The raw 32 bytes are what the formula hashes, so a
    verifier can recompute a stored plate's name from its sidecar alone — and the route refuses a
    sidecar whose record does not recompute to the plate's own name.
    """
    return hashlib.sha256(
        model.encode() + b"\0" + FACTS_VERSION.encode() + b"\0" + bytes.fromhex(content)
    ).hexdigest()


def digest(model: str, body: bytes) -> str:
    """The plate's key: what made it (the model) and what it was made from (the bytes).

    A model change re-measures loudly (NR1c): a new row states a new model name, so the key moves
    and the next run re-cuts the picture instead of serving an offer that is no longer true.
    """
    return expected_digest(model, content_digest(body))


@dataclass(frozen=True)
class Matte:
    """One measured cut-out: the plate's bytes and every number a page may ask of it."""

    plate: bytes
    model: str
    kind: str
    cut: str
    px_w: int
    px_h: int
    holds_px: int
    ramp_px: float
    coverage: float
    box: Box
    figures: tuple[Figure, ...]
    mask: str
    seconds: float


@lru_cache(maxsize=1)
def _session(path: str) -> object:
    """One model, loaded for one picture at a time (a load is 1-2 s, 1 GB of weights alone).

    Not kept across pictures: a photograph's matte allocates ~11 GB of activations, and holding a
    session's arena while the next call allocates its own is how one process reached 15 GB with two
    pictures (measured, this machine). `release` after every call bounds the peak at one matte.
    """
    import onnxruntime

    options = onnxruntime.SessionOptions()
    # One matte runs at a time in a process (13.6 GB peak), so it may use more of the machine:
    # measured 5.55 s at 4 threads vs 4.3 s at 8 on the 18-core box, 4.7 s at 18.
    options.intra_op_num_threads = max(1, min(8, os.cpu_count() or 1))
    options.enable_cpu_mem_arena = False
    return onnxruntime.InferenceSession(
        path, sess_options=options, providers=["CPUExecutionProvider"]
    )


def release() -> None:
    """Drop the loaded model: the next picture loads it again rather than inherit its arena."""
    _session.cache_clear()


def available(row: MatteRow) -> bool:
    """Whether this row's model is on this machine and its runtime is installed."""
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return bool(row.md5) and row.path.is_file()


def matte_of(row: MatteRow, body: bytes) -> Matte | None:
    """One picture cut by one model, or `None` when the model cannot see a figure.

    The pass is the model's own forward, then three measured steps: the alpha is refined to the
    source's resolution with the image as its guide (the row's `refine`), the plate's edge is
    measured (`ramp_px`), and the old ground is unmixed out of the band (`decontaminate`). The
    alpha it ships is the alpha it measured: `holds_px` is stated about the bytes in the plate.
    """
    from PIL import Image

    chosen = tools()
    if not available(row):
        return None
    try:
        with Image.open(io.BytesIO(body)) as opened:
            picture = opened.convert("RGB")
    except (OSError, ValueError):
        return None
    width, height = picture.size
    if width <= 0 or height <= 0:
        return None
    plate_w = min(width, chosen.plate_max_px)
    plate_h = max(1, round(height * plate_w / width))
    import time

    started = time.perf_counter()
    try:
        alpha = _alpha(row, picture, (plate_w, plate_h), chosen)
    finally:
        release()
    if alpha is None:
        return None
    coverage = float((alpha >= 0.5).mean())
    if coverage < chosen.min_coverage:
        return None
    ramp = ramp_px(alpha)
    if ramp <= 0:
        return None
    region = boxed(alpha >= 0.5)
    if region is None:
        return None
    box, found = region
    small = picture.resize((plate_w, plate_h), Image.Resampling.LANCZOS)
    rgb = np.asarray(small, dtype=np.float32) / 255.0
    clean = decontaminate(rgb, alpha)
    return Matte(
        plate=_plate_bytes(clean, alpha),
        model=row.model,
        kind=row.kind,
        cut=row.cut,
        px_w=plate_w,
        px_h=plate_h,
        holds_px=holds_px(plate_w, ramp, chosen.hold_tolerance_px),
        ramp_px=round(ramp, 2),
        coverage=round(coverage, 3),
        box=box,
        figures=found,
        mask=compact(alpha >= 0.5, (plate_w, plate_h)),
        seconds=round(time.perf_counter() - started, 2),
    )


def _alpha(
    row: MatteRow, picture: object, size: tuple[int, int], chosen: MatteTools
) -> np.ndarray | None:
    """The model's alpha at the plate's size: one forward, min-max, then the image's own edge."""
    from PIL import Image

    session = _session(str(row.path))
    array = np.asarray(
        picture.resize((row.input_px, row.input_px), Image.Resampling.LANCZOS),  # type: ignore[attr-defined]
        dtype=np.float32,
    )
    array = array / max(float(array.max()), 1e-6)
    tensor = ((array - np.array(row.mean, np.float32)) / np.array(row.std, np.float32)).transpose(
        2, 0, 1
    )[None]
    try:
        prediction = session.run(  # type: ignore[attr-defined]
            None,
            {session.get_inputs()[0].name: tensor.astype(np.float32)},  # type: ignore[attr-defined]
        )[0][:, 0]
    except (ValueError, RuntimeError):  # pragma: no cover - a broken model file, not a picture
        return None
    if row.sigmoid:
        prediction = 1.0 / (1.0 + np.exp(-prediction))
    low, high = float(prediction.min()), float(prediction.max())
    if high - low < 1e-6:
        return None
    predicted = (np.squeeze(prediction) - low) / (high - low)
    tiny = Image.fromarray((predicted * 255).astype("uint8"), "L")
    alpha = np.asarray(tiny.resize(size, Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    if chosen.refine == "guided":
        return guided_filter(
            np.asarray(picture.resize(size, Image.Resampling.LANCZOS), np.float32) / 255.0,  # type: ignore[attr-defined]
            alpha,
            chosen.refine_radius,
            chosen.refine_eps,
        )
    return alpha


def ramp_px(alpha: np.ndarray, lo: float = 0.2, hi: float = 0.8) -> float:
    """The typical width of the alpha's outside-to-inside crossing, in px (the edge's own ramp).

    A run of partial alpha counts only when it leaves a real outside and reaches a real inside:
    one crossing of the silhouette, along a row and along a column. A 1 px anti-aliased edge reads
    1-2; a 32-column mask resampled to a cover reads 8-14; the median is the typical edge, so one
    soft corner cannot speak for the whole plate (measured, BRIEF-MK1: today's mask 17-56 px).
    """
    widths: list[int] = []
    for grid in (alpha, alpha.T):
        rows, columns = grid.shape
        for y in range(rows):
            row = grid[y]
            middle = (row > lo) & (row < hi)
            if not middle.any():
                continue
            edges = np.flatnonzero(np.diff(np.concatenate(([0], middle.astype(np.int8), [0]))))
            for start, end in zip(edges[0::2], edges[1::2], strict=True):
                before = row[start - 1] if start > 0 else 0.0
                after = row[end] if end < columns else 0.0
                if (before <= lo and after >= hi) or (before >= hi and after <= lo):
                    widths.append(int(end - start))
    if not widths:
        return 0.0
    return float(np.median(np.asarray(widths, dtype=np.float32)))


def holds_px(px_w: int, ramp: float, tolerance_px: float) -> int:
    """The print width this edge holds: a ramp wider than the tolerance holds a smaller size.

    Scale-invariant by construction: the ramp and the plate's width scale together, so upscaling a
    soft matte never raises its hold. Never above 1:1: a cut-out printed bigger than its pixels is
    interpolated, and FD1 states the same rule for every plate.
    """
    if ramp <= 0:
        return 0
    return int(min(px_w, round(px_w * tolerance_px / ramp)))


def decontaminate(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Unmix the old ground out of the soft edge: `F = C + ((1-a)/a)(C - B)`.

    A matte states *where* the figure is; the pixels in its band are still a blend of figure and
    the ground the photograph was taken against. Composited on another ground, that blend is the
    halo. `B` is estimated from the pixels the matte calls background (a normalised blur, so it
    follows a gradient instead of assuming one colour) and the blend is solved for the figure.
    """
    from PIL import Image, ImageFilter

    radius = 8.0
    mask = (alpha <= 0.05).astype(np.float32)
    weight = (
        np.asarray(
            Image.fromarray((mask * 255).astype("uint8"), "L").filter(
                ImageFilter.GaussianBlur(radius)
            ),
            np.float32,
        )
        / 255.0
    )
    ground = np.zeros_like(rgb)
    for channel in range(3):
        blurred = Image.fromarray((rgb[..., channel] * mask * 255).astype("uint8"), "L").filter(
            ImageFilter.GaussianBlur(radius)
        )
        ground[..., channel] = np.asarray(blurred, np.float32) / 255.0 / np.maximum(weight, 1e-3)
    share = alpha[..., None]
    lifted = rgb + ((1.0 - share) / np.maximum(share, 0.08)) * (rgb - ground)
    return np.clip(lifted, 0.0, 1.0)


def guided_filter(guide: np.ndarray, source: np.ndarray, radius: int, eps: float) -> np.ndarray:
    """He, Sun & Tang's guided filter: the source's edge snapped to the guide's own structure.

    Shipped as a row (`refine.method`), not as the default: measured on the 12 pictures at 2x
    (BRIEF-MK1), it softens more than it sharpens (Jensen's 5 px crossing became 6-8), because a
    1024-native alpha upscaled to 2040 carries no detail for a 2x guide to find. A 4x or 8x
    upscale is the case it wins; the row is how that case is chosen, with no code.
    """
    channels = guide[None] if guide.ndim == 2 else guide.transpose(2, 0, 1)
    mean_p = _box(source, radius)
    total = np.zeros_like(source)
    for channel in channels:
        mean_i = _box(channel, radius)
        variance_i = _box(channel * channel, radius) - mean_i * mean_i
        covariance = _box(channel * source, radius) - mean_i * mean_p
        a = covariance / (variance_i + eps)
        b = mean_p - a * mean_i
        total += _box(a, radius) * channel + _box(b, radius)
    refined = np.clip(total / len(channels), 0.0, 1.0)
    # The certain regions stay certain: a guide's texture inside a flat skin area must never
    # punch a hole in the figure (measured: 1e-6 eps speckled a face at r=1).
    refined = np.where(source >= 0.98, 1.0, np.where(source <= 0.02, 0.0, refined))
    return refined


def _box(values: np.ndarray, radius: int) -> np.ndarray:
    """Mean over a (2r+1) square window, from an integral image: O(n), any radius."""
    padded = np.pad(values, radius, mode="edge")
    cumulative = np.pad(padded.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    side = 2 * radius + 1
    rows, columns = values.shape
    total = (
        cumulative[side : side + rows, side : side + columns]
        - cumulative[0:rows, side : side + columns]
        - cumulative[side : side + rows, 0:columns]
        + cumulative[0:rows, 0:columns]
    )
    return total / (side * side)


def _plate_bytes(rgb: np.ndarray, alpha: np.ndarray) -> bytes:
    """The plate: the figure's own pixels with the matte's alpha, lossless."""
    from PIL import Image

    image = Image.fromarray(
        (np.dstack([np.clip(rgb, 0.0, 1.0), alpha]) * 255).astype("uint8"), "RGBA"
    )
    buffer = io.BytesIO()
    image.save(buffer, format=PLATE_FORMAT, lossless=True, quality=100, method=4)
    return buffer.getvalue()


__all__ = [
    "DEFAULT_MODEL_DIR",
    "Matte",
    "MatteRow",
    "MatteTools",
    "available",
    "choice",
    "decontaminate",
    "digest",
    "guided_filter",
    "holds_px",
    "kind_of",
    "matte_of",
    "model_dir",
    "ramp_px",
    "release",
    "tools",
]
