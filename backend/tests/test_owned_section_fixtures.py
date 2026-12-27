"""Owned synthetic Slice A fixtures: deterministic bytes, pinned facts and normal cache."""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

from scripts import owned_section_fixtures as fixtures

from app.curated.style_packs import PACKS, read_pack


def test_generator_reproduces_pins_and_packs_ship_facts_not_bytes() -> None:
    assert fixtures.check() == []
    expected = {
        "release_sleeve": "a3d391deb30dfd56f9e134c3b291a5739c27b5c0145b13d54c12ca79a3045a6a",
        "festival_poster": "7f69ecb5e1dd43977a01f3c939474629ab61781d89227a9cb561838d418d6c9b",
    }
    for name, digest in expected.items():
        body = fixtures.render_preset(name)
        assert hashlib.sha256(body).hexdigest() == digest
    for pid, url in (
        ("release_room", fixtures.URLS["release_sleeve"]),
        ("festival_programme", fixtures.URLS["festival_poster"]),
    ):
        pack_dir = PACKS / pid
        manifest, _row_bytes, _rows = read_pack(pack_dir)
        assert manifest.assets == () and manifest.fonts == () and manifest.licences == ()
        assert not list(pack_dir.glob("*.png"))
        preview = json.loads((pack_dir / "preview.json").read_text())
        picture = preview["input"]["sources"][0]["picture"]
        assert picture["url"] == url
        facts = picture["facts"]
        assert len(facts["palette"]["clusters"]) == 8
        assert any(cluster["C"] >= 0.02 for cluster in facts["palette"]["clusters"])
        assert facts["affordance"]["usable_work_art"] is True
        assert facts["cutout"] is None
        assert "no third-party artwork" in picture["credit"]
        assert "Owned synthetic" in picture["caption"]
        assert picture["caption"] != ""


def test_warm_cache_writes_the_normal_picture_cache_layout() -> None:
    with tempfile.TemporaryDirectory() as raw:
        cache = Path(raw)
        written = fixtures.warm_cache(cache)
        for name, pin in written.items():
            url = fixtures.URLS[name]
            key = hashlib.sha256(url.encode()).hexdigest()
            target = cache / f"{key}.png"
            assert target.is_file()
            assert hashlib.sha256(target.read_bytes()).hexdigest() == pin["sha256"]
