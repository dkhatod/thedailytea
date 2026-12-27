"""New-desk scaffold truth: an honest rename-only baseline and the route to a distinct desk."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402

ESSAYS = PACKS / "essays"
INDEX_DESK = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "index_desk"
EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_desk"
DOCS = REPO / "docs" / "composition-packs.md"
ROUTE_MARKERS = (
    "rename-only baseline",
    "essays",
    "claim",
    "length_min_minutes",
    "page_cap",
    "formats",
    "blocks.json",
    "looks.json",
    "look_id",
    "tokens.json",
    "index_desk",
    "docs/composition-packs.md",
)


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def _row(pack: Path) -> dict:
    return json.loads((pack / "desks.json").read_text())["desks"][0]


def _scaffold(tmp_path: Path, pack_id: str) -> Path:
    return compose_ext_core.scaffold(
        "desk",
        pack_id,
        directory=tmp_path,
        name=pack_id.replace("_", " ").title(),
        owner="Edition/Compiler",
    )


def test_new_desk_recipe_is_an_explicit_rename_only_essays_baseline(tmp_path: Path) -> None:
    target = _scaffold(tmp_path, "witness_baseline")
    row = _row(target)
    essays = _row(ESSAYS)
    assert {key: value for key, value in row.items() if key not in ("id", "name")} == {
        key: value for key, value in essays.items() if key not in ("id", "name")
    }
    manifest = json.loads((target / "pack.json").read_text())
    assert "rename-only baseline" in manifest["description"]
    readme = (target / "README.md").read_text()
    assert "rename-only baseline" in readme
    assert "essays" in readme
    for marker in ROUTE_MARKERS:
        assert marker in readme, marker
    assert "check <pack-folder>" in readme
    assert "preview <pack-folder>" in readme
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == []
    assert style is not None and style.pack is not None
    assert style.pack.schema_version == SCHEMA_VERSION


def test_committed_recipe_desk_example_declares_the_baseline_scope_and_route() -> None:
    manifest = json.loads((EXAMPLE / "pack.json").read_text())
    assert "rename-only baseline" in manifest["description"]
    readme = (EXAMPLE / "README.md").read_text()
    assert "rename-only baseline" in readme
    for marker in ROUTE_MARKERS:
        assert marker in readme, marker


def test_composition_packs_docs_state_the_baseline_scope_and_supported_route() -> None:
    text = DOCS.read_text()
    table_rows = [
        line for line in text.splitlines() if line.startswith("|") and "new desk <id>" in line
    ]
    assert len(table_rows) == 1
    assert "rename-only baseline" in table_rows[0]
    assert "essays" in table_rows[0]
    for marker in ROUTE_MARKERS:
        if marker != "docs/composition-packs.md":
            assert marker in text, marker
    for marker in ("Make it distinct", "row_block", "module_block"):
        assert marker in text, marker
    assert "backend/tests/fixtures/compose_packs/index_desk" in text


def test_documented_route_reaches_a_distinct_desk_from_the_baseline(tmp_path: Path) -> None:
    target = _scaffold(tmp_path, "witness_distinct")
    baseline = compose_ext.preview(target)
    index_format = json.loads((INDEX_DESK / "desks.json").read_text())["formats"]["index"]
    index_blocks = json.loads((INDEX_DESK / "blocks.json").read_text())["blocks"]
    _rewrite(
        target / "pack.json",
        lambda document: document.update(
            rows=["desks.json", "blocks.json", "looks.json", "words.json"]
        ),
    )

    def distinguish(document: dict) -> None:
        document.update(formats={"index": index_format})
        document["desks"][0].update(
            format="index",
            look="witness_look",
            length_min_minutes=20,
            page_cap=1,
        )

    _rewrite(target / "desks.json", distinguish)
    (target / "blocks.json").write_text(
        json.dumps({"schema_version": SCHEMA_VERSION, "blocks": index_blocks}, indent=2) + "\n",
        encoding="utf-8",
    )
    (target / "looks.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "looks": [
                    {
                        "look_id": "witness_look",
                        "group": "Page",
                        "name": "Witness",
                        "sentence": "A warm neutral desk",
                        "stock": "#efe6d2",
                        "ink": "#201d17",
                        "accent": "#9b3f24",
                        "accent_paper": "#9b3f24",
                        "second": "#58664c",
                        "paper": "#fbf7ee",
                        "lead": "type",
                        "weight": 500,
                    }
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    _rewrite(
        target / "words.json",
        lambda document: document["labels"].update(
            {
                "desk.detail.index": "{n} reads in this index",
                "desk.detail.index.one": "{n} read in this index",
            }
        ),
    )
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == []
    assert style is not None
    row = style.desk_row("witness_distinct")
    assert row is not None and row.format == "index" and row.look == "witness_look"
    assert style.look("witness_look") is not None
    changed = compose_ext.preview(target)
    for frame in ("a4", "phone"):
        assert changed["frames"][frame]["desks"].get("witness_distinct")
        assert changed["frames"][frame]["pages"] != baseline["frames"][frame]["pages"]
    assert changed["digest"] != baseline["digest"]
