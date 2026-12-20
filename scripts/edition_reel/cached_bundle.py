"""Validated reads of one cached day bundle."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.curated.contracts.page_plan import PagePlan

SCHEMA_VERSION = "review/1"


def read_valid_bundle(
    entry: Path, day: str, *, expected_frames: Sequence[str] | None = None
) -> dict[str, Any] | None:
    """Read and validate a cached bundle, returning None on any malformed or mismatched entry.

    Checks the schema, required bundle fields, unique expected frame ids, per-frame plan files
    that match the bundle and validate as `PagePlan` for the same edition, refusal shape and
    the date named by the day. A variant day stem carries no source edition id, so a valid
    bundle for the same date from another edition variant is accepted; frame box fields
    beyond `frame_id` are not schema-validated here.
    """
    bundle_path = entry / f"{day}.json"
    try:
        bundle = json.loads(bundle_path.read_text())
    except (OSError, ValueError, TypeError):
        return None
    try:
        if not isinstance(bundle, dict):
            return None
        if bundle.get("schema_version") != SCHEMA_VERSION:
            return None
        required = {"schema_version", "kind", "edition_id", "date", "frames"}
        if not required <= set(bundle):
            return None
        if not isinstance(bundle.get("edition_id"), str) or not bundle["edition_id"]:
            return None
        if not isinstance(bundle.get("date"), str):
            return None
        frames = bundle.get("frames")
        if not isinstance(frames, list) or not frames:
            return None
        frame_ids: list[str] = []
        for frame in frames:
            if not isinstance(frame, dict):
                return None
            box = frame.get("frame")
            if not isinstance(box, dict):
                return None
            frame_id = box.get("frame_id")
            if not isinstance(frame_id, str) or not frame_id:
                return None
            frame_ids.append(frame_id)
            plan = frame.get("plan")
            if plan is None:
                refusal = frame.get("refusal")
                if not isinstance(refusal, str) or not refusal.strip():
                    return None
                continue
            if not isinstance(plan, dict):
                return None
            plan_path = entry / f"{day}-{frame_id}.json"
            try:
                stored = json.loads(plan_path.read_text())
            except (OSError, ValueError, TypeError):
                return None
            if stored != plan:
                return None
            validated = PagePlan.model_validate(plan)
            if validated.frame_id != frame_id:
                return None
            if validated.edition_id != bundle["edition_id"]:
                return None
        if len(frame_ids) != len(set(frame_ids)):
            return None
        if expected_frames is not None and (
            len(frame_ids) != len(expected_frames) or set(frame_ids) != set(expected_frames)
        ):
            return None
        date_match = re.search(r"(\d{4}-\d{2}-\d{2})", day)
        if date_match and bundle.get("date") != date_match.group(1):
            return None
        if not date_match and bundle.get("edition_id") != day:
            return None
        return bundle
    except (OSError, ValueError, TypeError, KeyError):
        return None
