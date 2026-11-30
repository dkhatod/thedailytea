"""Plan-level diff for the edition reel.

A page number is an address, not a story. Pages match by their item ids, so a pagination
change is not reported as an editorial change. Pictures match by id and url hash; reasons
stay ``{kind, code, params}``. Rendered pixels are a separate highlight, never the decision.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

SCHEMA = "tdt.edition-reel.signature.v1"


def _digest(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str
    )
    return hashlib.sha256(encoded.encode()).hexdigest()[:16]


def _url_hash(url: str | None) -> str | None:
    return hashlib.sha256(url.encode()).hexdigest()[:16] if url else None


def _reason(kind: str, code: str, params: dict[str, Any]) -> dict[str, Any]:
    return {"kind": kind, "code": code, "params": params}


def _editorial_reasons(bundle: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """One item's structured editorial reasons, across features and desk decisions."""
    editorial = bundle.get("editorial") or {}
    by_item: dict[str, list[dict[str, Any]]] = {}
    for feature in editorial.get("features", []):
        by_item.setdefault(feature["item_id"], []).extend(feature.get("reasons", []))
    for item_id, reason in (editorial.get("desk_reasons") or {}).items():
        by_item.setdefault(item_id, []).append(reason)
    for item_id, reason in (editorial.get("rundown_reasons") or {}).items():
        by_item.setdefault(item_id, []).append(reason)
    return by_item


def day_signature(
    bundle: dict[str, Any],
    frame_id: str,
    *,
    engine_sha: str,
    corpus_sha: str,
    overlay_sha: str | None = None,
    corpus_sha256: str | None = None,
) -> dict[str, Any]:
    """The engine's decisions for one day in one frame, without a browser."""
    frame = next((f for f in bundle.get("frames", []) if f["frame"]["frame_id"] == frame_id), None)
    if frame is None:
        raise ValueError(f"bundle has no frame {frame_id!r}")
    editorial_reasons = _editorial_reasons(bundle)
    plan_pages = (frame.get("plan") or {}).get("pages", [])
    # Findings pin to the items on a page, not to its number: a repagination is not a
    # new finding. Edition findings (page_n 0) stay at the day level.
    rids_by_number = {
        index: frozenset(page.get("rids", [])) for index, page in enumerate(plan_pages, 1)
    }
    page_findings: dict[frozenset[str], list[dict[str, Any]]] = {}
    edition_findings: list[dict[str, Any]] = []
    for finding in bundle.get("findings", []):
        if finding.get("frame_id") != frame_id:
            continue
        reason = _reason(
            finding.get("source", "critic"), finding["code"], dict(finding.get("params", {}))
        )
        number = int(finding.get("page_n", 0))
        if number == 0:
            edition_findings.append(reason)
        else:
            page_findings.setdefault(rids_by_number.get(number, frozenset()), []).append(reason)
    pages = []
    for page in plan_pages:
        rids = list(page.get("rids", []))
        reasons = [
            _reason(reason.get("kind", "finding"), reason["code"], dict(reason.get("params", {})))
            for reason in ([page.get("finding")] if page.get("finding") else [])
        ]
        reasons.extend(page_findings.get(frozenset(rids), []))
        for rid in rids:
            reasons.extend(
                _reason(
                    reason.get("kind", "signal"), reason["code"], dict(reason.get("params", {}))
                )
                for reason in editorial_reasons.get(rid, [])
            )
        pictures = [
            {
                "role": primitive.get("role"),
                "type": primitive.get("type"),
                "item_id": primitive.get("item_id"),
                "picture_item_id": primitive.get("picture_item_id"),
                "src_sha256": _url_hash(primitive.get("src")),
            }
            for primitive in page.get("primitives", [])
            if str(primitive.get("src") or "").startswith(("http://", "https://"))
        ]
        geometry = [
            {
                "role": primitive.get("role"),
                "type": primitive.get("type"),
                "box": [
                    primitive.get("x_px"),
                    primitive.get("y_px"),
                    primitive.get("w_px"),
                    primitive.get("h_px"),
                ],
            }
            for primitive in page.get("primitives", [])
        ]
        pages.append(
            {
                "page": int(page["n"]),
                "role": page.get("role"),
                "section": page.get("section"),
                "rids": rids,
                "pictures": pictures,
                "reasons": sorted(reasons, key=lambda r: json.dumps(r, sort_keys=True)),
                "geometry": geometry,
                "fit": page.get("fit"),
            }
        )
    return {
        "schema": SCHEMA,
        "day": bundle.get("edition_id"),
        "frame": frame_id,
        "engine_sha": engine_sha,
        "corpus_sha": corpus_sha,
        "corpus_sha256": corpus_sha256,
        "overlay_sha": overlay_sha,
        "refusal": frame.get("refusal"),
        "reasons": sorted(edition_findings, key=lambda r: json.dumps(r, sort_keys=True)),
        "pages": pages,
    }


def _page_index(pages: list[dict[str, Any]]) -> dict[tuple[frozenset[str], int], dict[str, Any]]:
    """Address pages by their items; a repeat rid set gets an occurrence number."""
    seen: dict[frozenset[str], int] = {}
    index = {}
    for page in pages:
        key = frozenset(page["rids"])
        occurrence = seen.get(key, 0)
        seen[key] = occurrence + 1
        index[(key, occurrence)] = page
    return index


def _row(
    code: str,
    *,
    day: str,
    frame: str,
    page: int,
    params: dict[str, Any],
    before: Any = None,
    after: Any = None,
) -> dict[str, Any]:
    return {
        "day": day,
        "frame": frame,
        "page": page,
        "reason": _reason("reel.diff", code, params),
        "before": before,
        "after": after,
    }


def diff_signatures(
    before: dict[str, Any] | None, after: dict[str, Any] | None
) -> list[dict[str, Any]]:
    """Explain what changed, or mark the first reel as having no baseline."""
    if before is None:
        if after is None:
            return []
        return [
            _row(
                "baseline_missing",
                day=after["day"],
                frame=after["frame"],
                page=0,
                params={"engine_sha": after["engine_sha"], "corpus_sha": after["corpus_sha"]},
            )
        ]
    if after is None:
        return [
            _row(
                "page_removed",
                day=before["day"],
                frame=before["frame"],
                page=0,
                params={"all_pages": len(before["pages"])},
            )
        ]
    if before.get("schema") != SCHEMA or after.get("schema") != SCHEMA:
        raise ValueError("a reel signature has the wrong schema")

    old = _page_index(before["pages"])
    new = _page_index(after["pages"])
    rows: list[dict[str, Any]] = []
    if before.get("reasons", []) != after.get("reasons", []):
        rows.append(
            _row(
                "reason_changed",
                day=after["day"],
                frame=after["frame"],
                page=0,
                params={"scope": "edition"},
                before=before.get("reasons", []),
                after=after.get("reasons", []),
            )
        )
    for key, page in old.items():
        if key not in new:
            rows.append(
                _row(
                    "page_removed",
                    day=after["day"],
                    frame=after["frame"],
                    page=page["page"],
                    params={"rids": page["rids"]},
                    before=page,
                    after=None,
                )
            )
    for key, page in new.items():
        if key in old:
            continue
        rows.append(
            _row(
                "page_added",
                day=after["day"],
                frame=after["frame"],
                page=page["page"],
                params={"rids": page["rids"]},
                before=None,
                after=page,
            )
        )
    for key, old_page in old.items():
        new_page = new.get(key)
        if new_page is None:
            continue
        day, frame = after["day"], after["frame"]
        address = {"page": new_page["page"], "was": old_page["page"]}
        if old_page["pictures"] != new_page["pictures"]:
            rows.append(
                _row(
                    "picture_changed",
                    day=day,
                    frame=frame,
                    page=new_page["page"],
                    params=address,
                    before=old_page["pictures"],
                    after=new_page["pictures"],
                )
            )
        if old_page["reasons"] != new_page["reasons"]:
            rows.append(
                _row(
                    "reason_changed",
                    day=day,
                    frame=frame,
                    page=new_page["page"],
                    params=address,
                    before=old_page["reasons"],
                    after=new_page["reasons"],
                )
            )
        if old_page["geometry"] != new_page["geometry"]:
            rows.append(
                _row(
                    "geometry_shift",
                    day=day,
                    frame=frame,
                    page=new_page["page"],
                    params=address,
                    before=old_page["geometry"],
                    after=new_page["geometry"],
                )
            )
    rows.sort(key=lambda row: (row["page"], row["reason"]["code"]))
    return rows


def pixel_highlight(
    before_sha256: str | None, after_sha256: str, *, day: str, frame: str, page: int = 0
) -> dict[str, Any] | None:
    """A repaint with no reason change is a highlight, not an editorial decision."""
    if before_sha256 is None or before_sha256 == after_sha256:
        return None
    return _row(
        "pixel_changed",
        day=day,
        frame=frame,
        page=page,
        params={"sha256_before": before_sha256, "sha256_after": after_sha256},
    )


def signature_digest(signature: dict[str, Any]) -> str:
    """A stable identity for one day signature."""
    return _digest(signature)
