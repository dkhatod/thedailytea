"""The preview fixture pool and the house page-end band rows (RC2/RC4 visual fixes)."""

from __future__ import annotations

import json

from app.curated.flow.pages.page_end_words import blurb_of
from app.curated.probes.fixture_inputs import (
    MATERIAL,
    fixture_facts,
    normalized_title,
    preview_facts,
)
from app.curated.styles import load_style


def test_preview_pool_collapses_duplicate_titles_and_keeps_each_unique_title() -> None:
    raw = fixture_facts()
    pool = preview_facts()
    assert len(raw) == 95
    raw_titles = {normalized_title(item.title) for item in raw.values()}
    pool_titles = [normalized_title(item.title) for item in pool.values()]
    assert len(pool_titles) == len(set(pool_titles))
    assert set(pool_titles) == raw_titles
    assert len(pool) == len(raw_titles) == 77
    assert "m-m2" in pool and "d-heavy-hm4" not in pool
    assert "d-watching-v3" in pool and "d-heavy-hv6" not in pool
    assert "d-heavy-hv5" in pool and "d-watching-v6" not in pool
    assert list(preview_facts()) == list(pool)


def test_preview_pool_gives_every_item_a_coherent_printable_deck() -> None:
    pool = preview_facts()
    for item in pool.values():
        assert blurb_of(item, 80), item.item_id
    decks = json.loads((MATERIAL / "preview_decks.json").read_text())["decks"]
    assert len(decks) == 58
    for item_id, deck in decks.items():
        assert item_id in pool
        assert len(deck) >= 80
        assert pool[item_id].deck == deck
    raw = fixture_facts()
    assert len(raw) == 95
    assert not raw["d-heavy-he1"].deck
    assert len(raw["d-heavy-h6"].deck or "") < 80
    assert pool["d-heavy-hm1"].brief and pool["d-heavy-hm1"].brief != pool["d-heavy-hm1"].deck


def test_house_band_shape_rows_fill_real_edition_holes() -> None:
    style = load_style()
    shape = style.pages.shape("long")
    assert shape.band_spread_gap == 0
    assert shape.band_max_per_edition >= 6
    assert shape.band_ration("phone", style.frames[0].frame_id) >= 13
    assert shape.band_min_share == 0.18
    for share in (0.10, 0.168, 0.218, 0.562, 0.636, 0.691, 0.71):
        assert any(form.min_share <= share <= form.max_share for form in shape.band_forms), share
    assert any(form.rows >= 6 and form.brief_lines >= 3 for form in shape.band_forms)
    assert all(form.min_share <= form.max_share for form in shape.band_forms)
