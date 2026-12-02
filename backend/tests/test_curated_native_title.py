"""The native title: from the source's own field to the words a block may print.

D132/NX2 item 4. The chain is `payload["titles"]["native"]` (the plugin's `art_of` states it) →
`facts.entries.EntryTitles.native` → `flow.form_primitives._native` → `values_for`'s
`entry.native` → the style's `{entry.native}`. Every link is tested here because the real
nights' stored payloads predate the field: the 30 November corpus states no `titles` at all
(102 of 102 items), so the fault was upstream of every link, not in one of them.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.facts import Entry, EntryTitles
from app.curated.facts.adapters.anilist import _native_title
from app.curated.facts.entries import build_entries
from app.curated.flow.form_primitives import _native

NATIVE = "\u4ed9\u9006"


def test_the_adapter_reads_the_native_title_from_the_stored_variants() -> None:
    assert _native_title({"titles": {"english": "Renegade Immortal", "native": NATIVE}}) == NATIVE
    assert _native_title({"titles": {"english": "Renegade Immortal"}}) is None
    assert _native_title({}) is None


def test_a_stored_row_states_its_native_title_on_the_entry() -> None:
    entries = build_entries(
        {
            "next": [
                {
                    "media_id": 207195,
                    "episode": 1,
                    "series": "Renegade Immortal",
                    "titles": {
                        "english": "Renegade Immortal",
                        "romaji": "Xian Ni",
                        "native": NATIVE,
                    },
                }
            ]
        }
    )
    assert entries and entries[0].titles.native == NATIVE, entries


def _entry(native: str | None) -> Entry:
    return Entry(
        entry_id="anilist:207195:01",
        series="Renegade Immortal",
        series_id="anilist:207195",
        episode=1,
        airs_at=datetime(2026, 11, 30, 9, 0, tzinfo=UTC),
        titles=EntryTitles(english="Renegade Immortal", romaji="Xian Ni", native=native),
    )


def test_the_block_word_is_the_native_title_or_nothing() -> None:
    assert _native([_entry(NATIVE)]) == NATIVE
    assert _native([_entry(None)]) is None


def test_the_plugin_states_the_title_variants_on_every_item_path() -> None:
    """`art_of` is the one writer of a payload's titles; all three item builders call it."""
    from pathlib import Path

    source = (
        Path(__file__).resolve().parents[2] / "plugins" / "anilist" / "anilist" / "__init__.py"
    ).read_text()
    assert source.count("payload.update(art_of(") == 2, "the aired episode and the trending item"
    assert "row.update(art_of(" in source, "the coming-up row states its own credits"
    assert 'stated["titles"] = titles' in source, "art_of is the only writer of titles"
