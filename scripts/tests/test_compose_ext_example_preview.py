"""The recipe desk example previews its own desk pages in both frames."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]

EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_desk"


def test_recipe_example_previews_its_own_desk_pages() -> None:
    example = compose_ext.preview(EXAMPLE)
    for frame in ("a4", "phone"):
        assert len(example["frames"][frame]["desks"].get("recipe_desk", [])) >= 1
