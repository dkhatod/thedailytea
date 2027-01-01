"""Offline reading-copy text keeps a drop cap's carved initial with its lines."""

from __future__ import annotations

from app.services.edition_bundle import _reading_copy_html

MANIFEST = {
    "edition": {
        "number": 7,
        "local_date": "2026-12-24",
        "composed_at": "2026-12-24T06:00:00Z",
    },
    "manifest_digest": "sha256:test",
}


def _html(primitive: dict) -> str:
    plan = {"frame_id": "a4", "pages": [{"n": 1, "primitives": [primitive]}]}
    return _reading_copy_html(MANIFEST, {"a4": plan}, {}).decode("utf-8")


def test_drop_cap_reading_copy_prepends_the_carved_initial() -> None:
    primitive = {
        "type": "text",
        "role": "body",
        "initial_text": "T",
        "lines": [
            {"text": "he harbour board met", "width_px": 80},
            {"text": "on Tuesday.", "width_px": 50},
        ],
    }
    expected = (
        '<p class="text" data-primitive="text" data-role="body">'
        "The harbour board met on Tuesday.</p>"
    )
    assert expected in _html(primitive)


def test_plain_text_reading_copy_without_an_initial_is_unchanged() -> None:
    primitive = {
        "type": "text",
        "role": "body",
        "lines": [{"text": "The harbour board met", "width_px": 80}],
    }
    expected = '<p class="text" data-primitive="text" data-role="body">The harbour board met</p>'
    assert expected in _html(primitive)
