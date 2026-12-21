"""Reel identities and diffs, kept separate from the compose loop."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from plan_diff import day_signature, diff_signatures, pixel_highlight

FRAMES = ("a4", "phone")


def read_json(path: Path, fallback: Any) -> Any:
    """Read JSON from path, or return the fallback when the file is absent."""
    return json.loads(path.read_text()) if path.is_file() else fallback


def signatures_of(results: dict[str, dict[str, Any]], engine_sha: str) -> dict[str, Any]:
    """Per-day, per-frame signatures of composed bundles for diffing."""
    return {
        day: {
            frame: day_signature(
                result["bundle"],
                frame,
                engine_sha=engine_sha,
                corpus_sha=result["corpus_sha256"],
                overlay_sha=result["overlay_sha256"],
                corpus_sha256=result["corpus_sha256"],
            )
            for frame in FRAMES
        }
        for day, result in results.items()
    }


def diff_reels(
    *, days: list[str], signatures: dict[str, Any], previous: Path, out: Path
) -> list[dict[str, Any]]:
    """Plan and pixel differences from the previous reel to the new signatures."""
    old_signatures = read_json(previous / "signatures.json", {})
    old_shoot = {
        (entry["day"], entry["frame"]): entry
        for entry in read_json(previous / "shoot-manifest.json", [])
    }
    rows: list[dict[str, Any]] = []
    for day in days:
        for frame in FRAMES:
            before = old_signatures.get(day, {}).get(frame) if old_signatures else None
            rows.extend(diff_signatures(before, signatures[day][frame]))
    for entry in read_json(out / "shoot-manifest.json", []):
        old_entry = old_shoot.get((entry["day"], entry["frame"]), {})
        previous_sha = old_entry.get("pixel_sha256") or old_entry.get("png_sha256")
        highlight = pixel_highlight(
            previous_sha,
            entry.get("pixel_sha256") or entry.get("png_sha256", ""),
            day=entry["day"],
            frame=entry["frame"],
        )
        if highlight is not None:
            rows.append(highlight)
    return rows
