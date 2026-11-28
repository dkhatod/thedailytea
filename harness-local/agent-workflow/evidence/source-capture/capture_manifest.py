"""Frozen-day manifest: hashes, provenance and typed-shape counts. No item text."""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
CORPUS = REPO / "harness-local/corpus/real"
NEW = ("live-2026-11-28", "watching-2026-11-28")


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, check=True, capture_output=True, text=True).stdout.strip()


def counts(document: dict) -> dict:
    shapes: Counter[str] = Counter()
    by_plugin_shape: Counter[str] = Counter()
    keys: Counter[str] = Counter()
    for item in document.get("items", []):
        payload = item.get("payload") or {}
        shape = payload.get("shape")
        if isinstance(shape, str):
            shapes[shape] += 1
            by_plugin_shape[f"{item.get('plugin')}:{shape}"] += 1
        for key in ("airs_at", "aired_at", "episode", "image_extra_large", "banner_image", "color", "studio", "season_year", "steps", "ingredients", "yield", "total_time"):
            if key in payload:
                keys[key] += 1
        for row in payload.get("next") or []:
            if isinstance(row, dict):
                for key in ("airs_at", "image_extra_large", "color", "studio"):
                    if key in row:
                        keys[f"next.{key}"] += 1
    return {
        "items": len(document.get("items", [])),
        "shapes": dict(shapes),
        "plugin_shapes": dict(by_plugin_shape),
        "payload_keys": dict(keys),
    }


def main() -> int:
    files = {}
    for path in sorted(CORPUS.glob("*.json")):
        document = json.loads(path.read_text())
        files[path.stem] = {
            "path": str(path),
            "sha256": sha(path),
            "bytes": path.stat().st_size,
            "name_in_file": document.get("name"),
            "window": document.get("window"),
            "profile_id": document.get("profile_id"),
            "counts": counts(document),
        }
    manifest = {
        "schema": 1,
        "captured_at": datetime.now(UTC).isoformat(),
        "fetch_started_at": "2026-11-28T19:56:43.600048+00:00",
        "fetch_finished_at": "2026-11-28T19:56:45.642577+00:00",
        "standin_fetch_started_at": "2026-11-28T20:00:50.290854+00:00",
        "standin_fetch_finished_at": "2026-11-28T20:00:50.781834+00:00",
        "git_sha": git("rev-parse", "HEAD"),
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "plugin_files": {
            name: sha(REPO / path)
            for name, path in {
                "anilist": "plugins/anilist/anilist/__init__.py",
                "anilist_config_schema": "plugins/anilist/config.schema.json",
                "web_recipe": "plugins/web_recipe/web_recipe/__init__.py",
            }.items()
        },
        "fixture_sha256": sha(HERE / "anilist-recorded-2026-11-28.json"),
        "standin_config_sha256": sha(HERE / "web-recipe-standin-config.json"),
        "standin_page_sha256": sha(HERE / "bbcgoodfood-page-2026-11-28.html"),
        "derived_render_copy_sha256": (
            sha(REPO / "harness-local/corpus/measured/live-2026-11-28.json")
            if (REPO / "harness-local/corpus/measured/live-2026-11-28.json").is_file()
            else None
        ),
        "new_days": list(NEW),
        "files": files,
        "note": (
            "The six pre-existing days are symlinks read from the shared corpus; "
            "the two new days are files in this worktree. Counts read payload.shape "
            "and typed keys; no item content is stored here. The web_recipe item is a "
            "stand-in for a future food-recipe source, captured through the generic "
            "web_recipe scraper; no form or shape is owned by web_recipe."
        ),
    }
    out = HERE / "capture-manifest.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    for name in NEW:
        print(f"{name}: sha256={files[name]['sha256']} shapes={files[name]['counts']['shapes']}")
    old = [name for name in files if name not in NEW]
    print(f"old days with shapes: {[name for name in old if files[name]['counts']['shapes']]}")
    print(f"manifest: {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
