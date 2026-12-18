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

from app.core.matte_image import (
    PLATE_FORMAT as PLATE_FORMAT,
)
from app.core.matte_image import (
    Matte as Matte,
)
from app.core.matte_image import (
    decontaminate as decontaminate,
)
from app.core.matte_image import (
    guided_filter as guided_filter,
)
from app.core.matte_image import (
    holds_px as holds_px,
)
from app.core.matte_image import (
    plate_bytes as _plate_bytes,
)
from app.core.matte_image import (
    ramp_px as ramp_px,
)
from app.core.subject_mask import boxed, compact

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

#: The fact's own shape, in the key: a vocabulary change (FD1's `kind` set is `portrait|object|
#: general`, not the material's `photo|anime`) must re-measure a plate instead of serving the old
#: words under the same digest. Bump when the stored fact's fields or their values move.
FACTS_VERSION = "2"

#: The plate's format, re-exported from `matte_image` beside the arithmetic that writes it.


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


@lru_cache(maxsize=1)
def _session(path: str) -> object:
    """One model, loaded for one picture at a time (a load is 1-2 s, 1 GB of weights alone).

    Not kept across pictures: a photograph's matte allocates ~11 GB of activations, and holding a
    session's arena while the next call allocates its own is how one process reached 15 GB with two
    pictures (measured, this machine). `release` after every call bounds the peak at one matte.
    """
    import onnxruntime

    options = onnxruntime.SessionOptions()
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


def measure_plate(row: MatteRow, body: bytes) -> Matte | None:
    """One picture cut by one model, in this process: the child half and the unit tests' seam.

    The pass is the model's own forward, then three measured steps: the alpha is refined to the
    source's resolution with the image as its guide (the row's `refine`), the plate's edge is
    measured (`ramp_px`), and the old ground is unmixed out of the band (`decontaminate`). The
    alpha it ships is the alpha it measured: `holds_px` is stated about the bytes in the plate.
    Workers never call this directly: `matte_of` runs it in a child process so 13.6 GB of
    activations are returned when the child exits, not held resident in the worker.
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


def matte_of(row: MatteRow, body: bytes, *, timeout_s: float | None = None) -> Matte | None:
    """One picture cut by one model, isolated in a child process (killable; memory released).

    The model's forward is 7-10 s and **13.6 GB resident RSS** for `birefnet-portrait` (measured
    2026-12-17): run in the worker process, that memory stays resident after the session is
    cleared, and two pictures in one process reached 15-18 GB. A child process returns every
    byte at exit, and a hung model is a killed child rather than a dead worker. A missing model
    answers `None` here without spawning anything (`available`).
    """
    if not available(row):
        return None
    from app.core import matte_process

    return matte_process.run(row, body, timeout_s=timeout_s)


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


__all__ = [
    "DEFAULT_MODEL_DIR",
    "FACTS_VERSION",
    "PLATE_FORMAT",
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
    "measure_plate",
    "model_dir",
    "ramp_px",
    "release",
    "tools",
]
