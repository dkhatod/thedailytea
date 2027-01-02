"""The reader's page-plan wire: projected fields, per-page slices, precompressed bytes.

A stored plan is the whole artifact: the ledger, findings, the critic's score,
provenance and each page's fit records are read by the judge/critic and review
station (`app.curated.critic`, `app.curated.probes.review`) off the stored row. The
reader draws a much smaller document: the projected wire types `ReaderPagePlan`,
`ReaderPage` and `ReaderPrimitive` in `frontend/src/lib/curated/page-plan.ts`
(ADR-0197). This module is the one owner of that projection, the per-page split and
the canonical bytes:

- `reader_plan(stored)` keeps the reader's fields and drops every judge field; the
  field set is pinned to `page-plan.ts` by `backend/tests/test_reader_plan.py`.
- `slice_plan(projected, n)` returns one page's slice (metadata + that page's
  reading-order refs), so the first sheet travels alone (~1-2 kB gzip).
- `wire_artifacts(stored)` builds the canonical JSON, its gzip-9 bytes and a strong
  ETag per slice. `edition_publish` stores them at publish (`edition_plan_wire`);
  the API answers a cached read from the stored bytes and never compresses per
  request.

`page_count` is the one wire-only field: it states the full plan's page count on a
page slice, so the reader knows how many pages to ask for.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

READER_PLAN_FIELDS = (
    "schema_version",
    "edition_id",
    "frame_id",
    "frame_box",
    "style_id",
    "palette",
    "print_palette",
    "pages",
    "reading_order",
    "native_face",
    "page_count",
)

#: The judge/critic view's top-level fields, kept on the stored row and never sent.
DROPPED_PLAN_FIELDS = (
    "provenance",
    "badness",
    "scale_step",
    "ledger",
    "printed_bodies",
    "findings",
    "score",
)

#: Page fields the reader draws (`Page.svelte` and the reader state).
READER_PAGE_FIELDS = (
    "n",
    "role",
    "section",
    "stock",
    "palette",
    "primitives",
    "blocks",
    "refs",
)

#: Page fields the review station or the fit search reads and the reader never draws.
DROPPED_PAGE_FIELDS = (
    "desk",
    "shape",
    "slack_px",
    "fit",
    "feats",
    "rids",
    "air",
    "finding",
    "reasons",
    "continued_from",
    "continued_on",
)

READER_PRIMITIVE_FIELDS = (
    "type",
    "x_px",
    "y_px",
    "w_px",
    "h_px",
    "role",
    "cut",
    "size_px",
    "line_px",
    "caps",
    "tracking_px",
    "initial_lines",
    "initial_text",
    "initial_font_px",
    "end_mark",
    "lines",
    "item_id",
    "open_item_id",
    "page_ref",
    "franchise_id",
    "slot",
    "edges",
    "picture_focal",
    "picture_scale",
    "picture_rendition",
    "anchor",
    "picture_item_id",
    "group_id",
    "alt",
    "credit",
    "src",
    "picture_digest",
    "picture_placeholder",
    "play",
    "badge",
    "marks_filled",
    "marks_of",
    "tone",
    "align",
    "form",
    "shape",
    "transform",
    "clip",
    "z",
    "opacity",
    "blend",
    "filter",
    "writing_mode",
    "stroke_only",
    "stroke_px",
    "stroke_tone",
)

DROPPED_PRIMITIVE_FIELDS = (
    "block_index",
    "initial_w_px",
    "line_index",
    "note_n",
    "kind",
    "numbers",
)

_PAGE_FIELDS = frozenset(READER_PAGE_FIELDS)
_PRIMITIVE_FIELDS = frozenset(READER_PRIMITIVE_FIELDS)


@dataclass(frozen=True)
class PlanWire:
    """One slice's precompressed bytes and their strong ETag."""

    gzip: bytes
    etag: str


def reader_page(page: Mapping[str, Any]) -> dict[str, Any]:
    """One page's reader fields, in the wire's order."""
    out: dict[str, Any] = {}
    for key in READER_PAGE_FIELDS:
        if key == "primitives":
            raw = page.get("primitives", [])
            out[key] = [reader_primitive(p) for p in raw if isinstance(p, Mapping)]
        elif key in page:
            out[key] = page[key]
    return out


def reader_primitive(primitive: Mapping[str, Any]) -> dict[str, Any]:
    """One primitive's reader fields (nested drawing values stay whole).

    `picture_rendition` travels only when it states an edition-bound `stored` or
    `missing` identity. A plan stored before edition custody keeps the old w/h/box
    rendition, and unmeasured plans keep a null state; their frozen wire bytes
    predate the field and must project exactly as they did.
    """
    out = {key: value for key, value in primitive.items() if key in _PRIMITIVE_FIELDS}
    rendition = primitive.get("picture_rendition")
    if "picture_rendition" in out and (
        not isinstance(rendition, Mapping) or rendition.get("state") not in ("stored", "missing")
    ):
        del out["picture_rendition"]
    return out


def reader_plan(plan: Mapping[str, Any]) -> dict[str, Any]:
    """Project one stored plan to the fields the reader draws.

    The stored plan is never mutated. Nested values (palette, a primitive's lines or
    shape) are shared by reference because a stored plan is write-once: no caller may
    edit what it returns.
    """
    raw_pages = plan.get("pages", [])
    pages = [reader_page(page) for page in raw_pages if isinstance(page, Mapping)]
    out: dict[str, Any] = {}
    for key in READER_PLAN_FIELDS:
        if key == "pages":
            out[key] = pages
        elif key == "page_count":
            out[key] = len(pages)
        elif key in plan:
            out[key] = plan[key]
    return out


def slice_plan(projected: Mapping[str, Any], page_n: int | None) -> dict[str, Any] | None:
    """One page of a projected plan, or the whole plan for `None`.

    The slice carries the plan's metadata, only that page's primitives and only that
    page's reading-order refs: `orderedPrimitives` ranks a page's own refs, so the
    filtered order draws the same page. `None` when the plan has no such page.
    """
    if page_n is None:
        return dict(projected)
    pages = projected.get("pages", [])
    chosen = [page for page in pages if page.get("n") == page_n]
    if not chosen:
        return None
    out = {key: value for key, value in projected.items() if key not in ("pages", "reading_order")}
    if "reading_order" in projected:
        out["reading_order"] = [
            ref for ref in projected["reading_order"] if ref.get("page_n") == page_n
        ]
    out["pages"] = chosen
    return out


class PlanSlicer:
    def __init__(self, projected: Mapping[str, Any]) -> None:
        self._projected = projected
        self._pages = projected.get("pages", [])
        self._page_map: dict[object, list[Any]] | None = {}
        try:
            for page in self._pages:
                self._page_map.setdefault(page.get("n"), []).append(page)
        except (AttributeError, TypeError):
            self._page_map = None
        self._has_order = "reading_order" in projected
        self._order: Any = projected["reading_order"] if self._has_order else []
        self._ref_map: dict[object, list[Any]] | None = {}
        if self._has_order:
            try:
                for ref in self._order:
                    self._ref_map.setdefault(ref.get("page_n"), []).append(ref)
            except (AttributeError, TypeError):
                self._ref_map = None

    def slice(self, page_n: int | None) -> dict[str, Any] | None:
        if page_n is None:
            return dict(self._projected)
        chosen = self._chosen_pages(page_n)
        if not chosen:
            return None
        out = {
            key: value
            for key, value in self._projected.items()
            if key not in ("pages", "reading_order")
        }
        if self._has_order:
            out["reading_order"] = self._chosen_refs(page_n)
        out["pages"] = chosen
        return out

    def _chosen_pages(self, page_n: int | None) -> list[Any]:
        if self._page_map is not None:
            try:
                return list(self._page_map.get(page_n, []))
            except TypeError:
                pass
        return [page for page in self._pages if page.get("n") == page_n]

    def _chosen_refs(self, page_n: int | None) -> list[Any]:
        if self._ref_map is not None:
            try:
                return list(self._ref_map.get(page_n, []))
            except TypeError:
                pass
        return [ref for ref in self._order if ref.get("page_n") == page_n]


def plan_slicer(projected: Mapping[str, Any]) -> PlanSlicer:
    return PlanSlicer(projected)


def json_bytes(document: Mapping[str, Any]) -> bytes:
    """Canonical JSON bytes: sorted keys, compact separators, UTF-8.

    The same document always yields the same bytes, so the publish-time gzip and its
    ETag do not depend on dict insertion order.
    """
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def gzip_bytes(body: bytes) -> bytes:
    """Gzip-9 with a fixed mtime: deterministic bytes for a deterministic ETag."""
    return gzip.compress(body, compresslevel=9, mtime=0)


def etag_for(body: bytes) -> str:
    """A strong ETag naming these exact bytes."""
    return '"' + hashlib.sha256(body).hexdigest() + '"'


_SCHEMA_TAIL = re.compile(rb',"schema_version":"((?:[^"\\]|\\.)*)"\}$')


def plan_envelope_bytes(edition_id: str, frame_id: str, page_plan: bytes) -> bytes:
    """Canonical `/plan` envelope around already-canonical `page_plan` bytes."""
    schema_version: str | None = None
    if page_plan.startswith(b"{"):
        match = _SCHEMA_TAIL.search(page_plan[-512:])
        if match is not None and b"\\" not in match.group(1):
            try:
                schema_version = match.group(1).decode("utf-8")
            except UnicodeDecodeError:
                schema_version = None
    if schema_version is None:
        try:
            document = json.loads(page_plan)
        except (ValueError, TypeError) as error:
            raise ValueError("page_plan is not JSON") from error
        if not isinstance(document, Mapping):
            raise ValueError("page_plan is not a JSON object")
        schema_version = str(document.get("schema_version", ""))
    return (
        b'{"edition_id":'
        + _json_string_bytes(edition_id)
        + b',"frame_id":'
        + _json_string_bytes(frame_id)
        + b',"page_plan":'
        + page_plan
        + b',"schema_version":'
        + _json_string_bytes(schema_version)
        + b"}"
    )


def _json_string_bytes(value: str) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def wire_body(plan: Mapping[str, Any], page_n: int | None = None) -> bytes:
    """The canonical JSON one slice of a stored plan answers with."""
    sliced = slice_plan(reader_plan(plan), page_n)
    if sliced is None:
        raise ValueError(f"the plan has no page {page_n}")
    return json_bytes(sliced)


def wire_artifacts(plan: Mapping[str, Any]) -> dict[int, PlanWire]:
    """Every precompressed slice of one plan: `0` is the whole plan, `n` page `n`."""
    projected = reader_plan(plan)
    full = gzip_bytes(json_bytes(projected))
    out: dict[int, PlanWire] = {0: PlanWire(gzip=full, etag=etag_for(full))}
    for page in projected["pages"]:
        page_n = page["n"]
        sliced = slice_plan(projected, page_n)
        if sliced is None:
            continue
        packed = gzip_bytes(json_bytes(sliced))
        out[page_n] = PlanWire(gzip=packed, etag=etag_for(packed))
    return out


def _write_fixture() -> None:
    """Write the reader fixture the DOM equality test reads (`--write`)."""
    root = Path(__file__).resolve().parents[3]
    full_path = root / "frontend/src/lib/curated/fixtures/lead.json"
    out_path = root / "frontend/src/lib/curated/fixtures/lead-reader.json"
    stored = json.loads(full_path.read_text())
    projected = reader_plan(stored)
    document = {
        "full": projected,
        "pages": [slice_plan(projected, page["n"]) for page in projected["pages"]],
    }
    out_path.write_text(
        json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    if "--write" in sys.argv:
        _write_fixture()
    else:
        sys.stderr.write("usage: reader_plan.py --write   (writes lead-reader.json)\n")
