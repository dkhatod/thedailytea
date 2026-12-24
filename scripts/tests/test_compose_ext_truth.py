"""Truth gaps at the pack front door: check and preview refuse the same rows."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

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


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def _copy_essays_as(tmp_path: Path, pack_id: str) -> Path:
    target = tmp_path / pack_id
    shutil.copytree(ESSAYS, target)
    _rewrite(target / "pack.json", lambda document: document.update(id=pack_id))
    readme = target / "README.md"
    readme.write_text(readme.read_text().replace("essays", pack_id), encoding="utf-8")
    return target


def _base_format(name: str) -> dict[str, Any]:
    desks = json.loads((REPO / "backend/app/curated/styles/magazine/desks.json").read_text())
    return dict(desks["formats"][name])


def _scaffold(tmp_path: Path, pack_id: str) -> Path:
    return compose_ext_core.scaffold(
        "desk",
        pack_id,
        directory=tmp_path,
        name=pack_id.replace("_", " ").title(),
        owner="Edition/Compiler",
    )


def test_restated_or_duplicate_look_id_is_refused_at_check_and_preview(tmp_path: Path) -> None:
    restated = _copy_essays_as(tmp_path, "witness_looks")
    _rewrite(
        restated / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "looks.json"]),
    )
    (restated / "looks.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "looks": [{"look_id": "paper", "group": "Page", "name": "Restated"}],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(restated, root=REPO)
    assert style is None
    assert [one.code for one in findings] == ["row_restates_base"]
    assert "looks.json" in findings[0].message and "paper" in findings[0].message
    assert findings[0].fix
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(restated)
    assert raised.value.code == "row_restates_base"
    assert "paper" in raised.value.message

    twice = _copy_essays_as(tmp_path, "witness_looks_twice")
    _rewrite(
        twice / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "looks.json"]),
    )
    row = {"look_id": "witness_look", "group": "Page", "name": "Witness"}
    (twice / "looks.json").write_text(
        json.dumps({"schema_version": SCHEMA_VERSION, "looks": [row, row]}, indent=2) + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(twice, root=REPO)
    assert style is None
    assert [one.code for one in findings] == ["row_restates_base"]
    assert "witness_look" in findings[0].message
    assert findings[0].fix


def test_unknown_type_role_in_block_is_refused_at_check_and_preview(tmp_path: Path) -> None:
    pack = _scaffold(tmp_path, "witness_role")
    _rewrite(
        pack / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "blocks.json"]),
    )
    _rewrite(
        pack / "desks.json",
        lambda document: document.update(
            formats={"witness_list": {**_base_format("briefing"), "row_block": "witness-row"}},
        ),
    )
    _rewrite(
        pack / "desks.json",
        lambda document: document["desks"][0].update(format="witness_list"),
    )
    (pack / "blocks.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "blocks": {
                    "witness-row": {
                        "needs": ["title"],
                        "primitives": [
                            {"type": "text", "style": "no-such-role", "text": "{item.title}"}
                        ],
                    }
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert style is not None
    assert findings and all(one.fix for one in findings)
    rendered = " ".join(one.render() for one in findings)
    assert "witness-row" in rendered and "no-such-role" in rendered
    assert "type role" in rendered
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(pack)
    assert "no-such-role" in raised.value.message
    assert "witness-row" in raised.value.message


def test_listing_desk_claiming_upcoming_is_refused_at_check_and_preview(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = _scaffold(tmp_path, "witness_schedule")
    _rewrite(
        pack / "desks.json",
        lambda document: document.update(
            formats={"witness_listing": _base_format("agenda")},
        ),
    )

    def claim_upcoming(document: dict) -> None:
        row = document["desks"][0]
        row.pop("length_min_minutes", None)
        row["format"] = "witness_listing"
        row["claim"] = [{"path": "facts.kind", "op": "eq", "value": "upcoming"}]

    _rewrite(pack / "desks.json", claim_upcoming)
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert style is not None
    assert findings and all(one.fix for one in findings)
    rendered = " ".join(one.render() for one in findings)
    assert "upcoming" in rendered and "witness_schedule" in rendered
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(pack)
    assert "upcoming" in raised.value.message
    assert compose_ext.main(["preview", str(pack)]) == 1
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err and "ValidationError" not in captured.err
    assert "upcoming" in captured.err


def test_font_cut_without_a_metrics_table_is_refused_at_check_and_preview(
    tmp_path: Path,
) -> None:
    pack = _scaffold(tmp_path, "witness_font")
    _rewrite(
        pack / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "faces.json"]),
    )
    (pack / "faces.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "fonts": {
                    "witness-400": {
                        "file": "fraunces-400-opsz44.woff2",
                        "metrics_id": "witness-missing-metrics",
                        "family": "text",
                        "typeface": "Witness",
                        "licence": "OFL-1.1",
                        "bytes": 26824,
                        "weight": 400,
                        "opsz": 44,
                        "roles": ["body"],
                        "scope": "house",
                        "sha256": "0" * 64,
                    }
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert style is not None
    matching = [one for one in findings if one.code == "font_metrics_missing"]
    assert matching and matching[0].fix
    rendered = matching[0].render()
    assert "witness-400" in rendered and "witness-missing-metrics" in rendered
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(pack)
    assert raised.value.code == "font_metrics_missing"
    assert "witness-missing-metrics" in raised.value.message


def test_valid_additive_look_and_block_neighbors_stay_clean_and_preview(tmp_path: Path) -> None:
    pack = _scaffold(tmp_path, "witness_neighbor")
    _rewrite(
        pack / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "looks.json", "blocks.json"]),
    )
    _rewrite(
        pack / "desks.json",
        lambda document: document.update(
            formats={"witness_list": {**_base_format("briefing"), "row_block": "witness-row"}},
        ),
    )
    _rewrite(
        pack / "desks.json",
        lambda document: document["desks"][0].update(format="witness_list", look="witness_look"),
    )
    (pack / "looks.json").write_text(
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
    (pack / "blocks.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "blocks": {
                    "witness-row": {
                        "needs": ["title"],
                        "primitives": [{"type": "text", "style": "body", "text": "{item.title}"}],
                    }
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert findings == []
    assert style is not None
    result = compose_ext.preview(pack)
    for frame in ("a4", "phone"):
        assert result["frames"][frame]["desks"].get("witness_neighbor")
