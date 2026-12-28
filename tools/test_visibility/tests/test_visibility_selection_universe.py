"""Fresh-lake selection uses a real collection manifest for its universe and valve."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE)]

import selector_fixture as sf  # noqa: E402

from tools.test_visibility import selector  # noqa: E402


def test_fresh_lake_manifest_universe_keeps_fraction_and_mode_honest(tmp_path: Path) -> None:
    root, base = sf._repo(tmp_path)
    conn = sf._conn()
    head = sf._head(
        root, lambda r: sf._rewrite_lines(r / "backend/app/composition/walk.py", 100, 120)
    )
    nodeids = [f"backend/tests/test_bulk.py::test_case_{index}" for index in range(200)]
    manifest = tmp_path / "collected.json"
    manifest.write_text(json.dumps({"nodeids": nodeids}), encoding="utf-8")
    sel = selector.select_tests(conn, base, head_sha=head, root=root, collection_manifest=manifest)
    assert sel.mode != "all"
    assert sel.stats["universe_source"] == "collection_manifest"
    assert sel.stats["universe_size"] >= len(nodeids) and sel.stats["valve_judged"] is True
    assert sel.stats["safety_valve"] is False
    assert 0.0 < sel.stats["selected_fraction"] < 0.6
    reasons = [r for values in sel.selected.values() for r in values]
    assert not any("safety-valve" in reason for reason in reasons)


def test_empty_fresh_lake_without_manifest_does_not_claim_all(tmp_path: Path) -> None:
    root, base = sf._repo(tmp_path)
    conn = sf._conn()
    head = sf._head(
        root, lambda r: sf._rewrite_lines(r / "backend/app/composition/walk.py", 100, 120)
    )
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    assert sel.mode != "all"
    assert sel.stats["universe_source"] == "none"
    assert sel.stats["universe_size"] == 0
    assert sel.stats["valve_judged"] is False
    assert sel.stats["safety_valve"] is False
