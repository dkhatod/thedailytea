"""Installed and example pack listing through the composition front door."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402

ESSAYS = PACKS / "essays"
EVENING = PACKS / "evening_paper"
EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_desk"
STYLE_EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_style"
DOCS = REPO / "docs" / "composition-packs.md"


def test_list_names_pack_example_docs_owner_version_and_schema() -> None:
    lines = compose_ext.list_packs()
    essay = next(line for line in lines if line.startswith("essays "))
    assert "kind=desk" in essay
    assert "version=1.0.0" in essay
    assert f"schema={SCHEMA_VERSION}" in essay
    assert "owner=Edition/Compiler" in essay
    assert "provides=desk:essays" in essay
    assert str(ESSAYS / "README.md") in essay
    assert str(ESSAYS / "preview.json") in essay
    example = next(line for line in lines if line.startswith("example recipe_desk "))
    assert f"schema={SCHEMA_VERSION}" in example
    assert str(EXAMPLE / "README.md") in example
    style_example = next(line for line in lines if line.startswith("example recipe_style "))
    assert "kind=style" in style_example
    assert f"schema={SCHEMA_VERSION}" in style_example
    assert str(STYLE_EXAMPLE / "README.md") in style_example
    evening = next(line for line in lines if line.startswith("evening_paper "))
    assert "kind=style" in evening
    assert "provides=style:evening_paper" in evening
    assert str(EVENING / "README.md") in evening
    assert any(line == f"docs {DOCS}" for line in lines)
